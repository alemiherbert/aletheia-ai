"""
Compliance checking routes for PARC standard analysis and scoring.
"""
import os
import json
from flask import request, jsonify, current_app, g
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime, timezone
from typing import Dict, List, Any

from . import compliance_bp
from .. import db
from ..models import (
    ComplianceResult, RuleResult, Report, Project, User, UserRole,
    ComplianceLevel, ReportStatus
)
from ..utils.decorators import log_activity, require_project_access
from .analyzer import ParcComplianceAnalyzer


@compliance_bp.route('/check/<report_id>', methods=['POST'])
@jwt_required()
@log_activity('run_compliance_check', 'compliance')
def run_compliance_check(report_id):
    """
    Run PARC compliance analysis on a specific report.
    
    Expected JSON payload (optional):
    {
        "parc_version": "2023",  # Default to latest
        "rules_subset": ["PARC-COMP-001", "PARC-COMP-002"],  # Optional: check specific rules only
        "force_reanalyze": false  # Force re-analysis even if recent results exist
    }
    """
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_active:
            return jsonify({
                'error': 'User not found or inactive'
            }), 404
        
        # Get the report
        report = Report.query.get(report_id)
        if not report:
            return jsonify({
                'error': 'Report not found'
            }), 404
        
        # Check access permissions
        project = report.project
        if (user.role not in [UserRole.ADMIN, UserRole.COMPLIANCE_OFFICER, UserRole.AUDITOR] and 
            project.owner_id != user.id):
            return jsonify({
                'error': 'Access denied to analyze this report'
            }), 403
        
        # Check if report is ready for analysis
        if report.status not in [ReportStatus.UPLOADED, ReportStatus.ANALYZED]:
            if report.status == ReportStatus.PROCESSING:
                return jsonify({
                    'error': 'Report is already being processed'
                }), 400
            return jsonify({
                'error': f'Report status must be uploaded or analyzed, current status: {report.status.value}'
            }), 400
        
        # Parse request data (handle both JSON and non-JSON requests)
        data = {}
        if request.is_json:
            data = request.get_json() or {}
        parc_version = data.get('parc_version', '2023')
        rules_subset = data.get('rules_subset')
        force_reanalyze = data.get('force_reanalyze', False)
        
        # Check for existing recent analysis (unless force reanalyze)
        if not force_reanalyze:
            existing_result = ComplianceResult.query.filter_by(
                report_id=report_id,
                parc_version=parc_version
            ).order_by(ComplianceResult.created_at.desc()).first()
            
            if existing_result:
                # If analysis was done within last hour, return existing result
                time_diff = datetime.now(timezone.utc) - existing_result.created_at
                if time_diff.total_seconds() < 3600:  # 1 hour
                    return jsonify({
                        'message': 'Recent compliance analysis found',
                        'compliance_result': existing_result.to_dict(),
                        'is_cached': True
                    })
        
        # Initialize the PARC analyzer with AI support
        analyzer = ParcComplianceAnalyzer(parc_version, config=current_app.config, use_ai=True)
        
        # Update report status to processing
        report.status = ReportStatus.PROCESSING
        db.session.commit()
        
        try:
            # Run the compliance analysis
            analysis_start_time = datetime.now(timezone.utc)
            
            analysis_result = analyzer.analyze_report(
                report.file_path,
                rules_subset=rules_subset
            )
            
            analysis_end_time = datetime.now(timezone.utc)
            analysis_duration = (analysis_end_time - analysis_start_time).total_seconds()
            
            # Create compliance result record
            compliance_result = ComplianceResult(
                project_id=project.id,
                report_id=report.id,
                parc_version=parc_version,
                overall_score=analysis_result['overall_score'],
                compliance_level=ComplianceLevel(analysis_result['compliance_level']),
                total_rules_checked=analysis_result['total_rules_checked'],
                rules_passed=analysis_result['rules_passed'],
                rules_failed=analysis_result['rules_failed'],
                critical_failures=analysis_result['critical_failures'],
                analysis_duration=analysis_duration,
                ai_model_version=analysis_result.get('ai_model_version', '1.0'),
                analyzed_by=user.id,
                detailed_results=analysis_result.get('detailed_results'),
                recommendations=analysis_result.get('recommendations')
            )
            
            db.session.add(compliance_result)
            db.session.flush()  # Get the ID
            
            # Create individual rule results
            for rule_result_data in analysis_result['rule_results']:
                rule_result = RuleResult(
                    compliance_result_id=compliance_result.id,
                    rule_id=rule_result_data['rule_id'],
                    rule_description=rule_result_data['rule_description'],
                    passed=rule_result_data['passed'],
                    score=rule_result_data['score'],
                    weight=rule_result_data['weight'],
                    criticality=rule_result_data['criticality'],
                    evidence_found=rule_result_data.get('evidence_found'),
                    evidence_location=rule_result_data.get('evidence_location'),
                    ai_confidence=rule_result_data.get('ai_confidence'),
                    failure_reason=rule_result_data.get('failure_reason'),
                    recommendations=rule_result_data.get('recommendations')
                )
                db.session.add(rule_result)
            
            # Update report status and processing info
            report.status = ReportStatus.ANALYZED
            report.processed_at = analysis_end_time
            report.processing_notes = f"PARC {parc_version} compliance analysis completed"
            
            db.session.commit()
            
            current_app.logger.info(
                f"Compliance analysis completed for report {report.filename}: "
                f"{analysis_result['overall_score']:.1f}% ({analysis_result['compliance_level']})"
            )
            
            return jsonify({
                'message': 'Compliance analysis completed successfully',
                'compliance_result': compliance_result.to_dict(),
                'analysis_duration_seconds': analysis_duration,
                'is_cached': False
            })
            
        except Exception as analysis_error:
            # Mark report as failed and rollback
            report.status = ReportStatus.FAILED
            report.processing_notes = f"Analysis failed: {str(analysis_error)}"
            db.session.commit()
            
            current_app.logger.error(f"Compliance analysis failed for report {report.filename}: {str(analysis_error)}")
            
            return jsonify({
                'error': 'Compliance analysis failed',
                'message': str(analysis_error)
            }), 500
            
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Compliance check error: {str(e)}")
        return jsonify({
            'error': 'Compliance check failed',
            'message': 'An unexpected error occurred during analysis'
        }), 500


@compliance_bp.route('/results/<result_id>', methods=['GET'])
@jwt_required()
def get_compliance_result(result_id):
    """Get detailed compliance analysis results."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_active:
            return jsonify({
                'error': 'User not found or inactive'
            }), 404
        
        compliance_result = ComplianceResult.query.get(result_id)
        if not compliance_result:
            return jsonify({
                'error': 'Compliance result not found'
            }), 404
        
        # Check access permissions
        project = compliance_result.project
        if (user.role not in [UserRole.ADMIN, UserRole.COMPLIANCE_OFFICER, UserRole.AUDITOR] and 
            project.owner_id != user.id):
            return jsonify({
                'error': 'Access denied to this compliance result'
            }), 403
        
        # Get detailed result with rule-by-rule breakdown
        result_data = compliance_result.to_dict()
        
        # Add rule-by-rule results
        rule_results = [
            rule.to_dict() for rule in 
            compliance_result.rule_results.order_by(RuleResult.criticality.desc(), RuleResult.rule_id).all()
        ]
        result_data['rule_results'] = rule_results
        
        return jsonify({
            'compliance_result': result_data
        })
        
    except Exception as e:
        current_app.logger.error(f"Get compliance result error: {str(e)}")
        return jsonify({
            'error': 'Failed to fetch compliance result'
        }), 500


@compliance_bp.route('/results', methods=['GET'])
@jwt_required()
def get_compliance_results():
    """
    Get list of compliance results accessible to the current user.
    
    Query parameters:
    - project_id (str): Filter by project ID
    - report_id (str): Filter by report ID
    - compliance_level (str): Filter by compliance level
    - parc_version (str): Filter by PARC version
    - page (int): Page number (default: 1)
    - per_page (int): Items per page (default: 20)
    """
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_active:
            return jsonify({
                'error': 'User not found or inactive'
            }), 404
        
        # Get query parameters
        project_id = request.args.get('project_id')
        report_id = request.args.get('report_id')
        compliance_level_filter = request.args.get('compliance_level')
        parc_version_filter = request.args.get('parc_version')
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)
        
        # Build base query based on user role
        if user.role == UserRole.ADMIN:
            query = ComplianceResult.query
        elif user.role in [UserRole.COMPLIANCE_OFFICER, UserRole.AUDITOR]:
            query = ComplianceResult.query
        else:
            # Filter by user's projects
            user_projects = Project.query.filter_by(owner_id=user.id).all()
            project_ids = [p.id for p in user_projects]
            query = ComplianceResult.query.filter(ComplianceResult.project_id.in_(project_ids))
        
        # Apply filters
        if project_id:
            query = query.filter_by(project_id=project_id)
        
        if report_id:
            query = query.filter_by(report_id=report_id)
        
        if compliance_level_filter:
            try:
                compliance_level_enum = ComplianceLevel(compliance_level_filter)
                query = query.filter_by(compliance_level=compliance_level_enum)
            except ValueError:
                return jsonify({
                    'error': 'Invalid compliance level filter',
                    'valid_levels': [l.value for l in ComplianceLevel]
                }), 400
        
        if parc_version_filter:
            query = query.filter_by(parc_version=parc_version_filter)
        
        # Execute pagination
        query = query.order_by(ComplianceResult.created_at.desc())
        pagination = query.paginate(
            page=page, 
            per_page=per_page, 
            error_out=False
        )
        
        results = [result.to_dict() for result in pagination.items]
        
        return jsonify({
            'compliance_results': results,
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': pagination.total,
                'pages': pagination.pages,
                'has_next': pagination.has_next,
                'has_prev': pagination.has_prev
            },
            'filters': {
                'project_id': project_id,
                'report_id': report_id,
                'compliance_level': compliance_level_filter,
                'parc_version': parc_version_filter
            }
        })
        
    except Exception as e:
        current_app.logger.error(f"Get compliance results error: {str(e)}")
        return jsonify({
            'error': 'Failed to fetch compliance results'
        }), 500


@compliance_bp.route('/standards', methods=['GET'])
@jwt_required()
def get_compliance_standards():
    """Get available PARC compliance standards and their rule counts."""
    try:
        analyzer = ParcComplianceAnalyzer(config=current_app.config, use_ai=False)  # AI not needed for standards info
        standards_info = analyzer.get_available_standards()
        
        return jsonify({
            'standards': standards_info
        })
        
    except Exception as e:
        current_app.logger.error(f"Get compliance standards error: {str(e)}")
        return jsonify({
            'error': 'Failed to fetch compliance standards'
        }), 500


@compliance_bp.route('/rules/<parc_version>', methods=['GET'])
@jwt_required()
def get_parc_rules(parc_version):
    """
    Get PARC rules for a specific version.
    
    Query parameters:
    - category (str): Filter by rule category/tag
    - criticality (str): Filter by rule criticality
    """
    try:
        category = request.args.get('category')
        criticality = request.args.get('criticality')
        
        analyzer = ParcComplianceAnalyzer(parc_version, config=current_app.config, use_ai=False)  # AI not needed for rules listing
        rules = analyzer.get_rules(category=category, criticality=criticality)
        
        return jsonify({
            'parc_version': parc_version,
            'rules': rules,
            'total_rules': len(rules),
            'filters': {
                'category': category,
                'criticality': criticality
            }
        })
        
    except Exception as e:
        current_app.logger.error(f"Get PARC rules error: {str(e)}")
        return jsonify({
            'error': 'Failed to fetch PARC rules',
            'message': str(e)
        }), 500


@compliance_bp.route('/stats', methods=['GET'])
@jwt_required()
def get_compliance_stats():
    """Get compliance statistics for the current user."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_active:
            return jsonify({
                'error': 'User not found or inactive'
            }), 404
        
        # Build base query based on user role
        if user.role == UserRole.ADMIN:
            base_query = ComplianceResult.query
        elif user.role in [UserRole.COMPLIANCE_OFFICER, UserRole.AUDITOR]:
            base_query = ComplianceResult.query
        else:
            user_projects = Project.query.filter_by(owner_id=user.id).all()
            project_ids = [p.id for p in user_projects]
            base_query = ComplianceResult.query.filter(ComplianceResult.project_id.in_(project_ids))
        
        # Calculate statistics
        stats = {
            'total_analyses': base_query.count(),
            'by_compliance_level': {},
            'average_score': 0,
            'recent_analyses': []
        }
        
        # Analyses by compliance level
        for level in ComplianceLevel:
            count = base_query.filter_by(compliance_level=level).count()
            stats['by_compliance_level'][level.value] = count
        
        # Average score
        score_result = db.session.query(
            db.func.avg(ComplianceResult.overall_score).label('avg_score')
        ).filter(
            ComplianceResult.id.in_([r.id for r in base_query.all()])
        ).first()
        
        if score_result.avg_score:
            stats['average_score'] = round(score_result.avg_score, 2)
        
        # Recent analyses (last 10)
        recent_results = base_query.order_by(
            ComplianceResult.created_at.desc()
        ).limit(10).all()
        
        stats['recent_analyses'] = [
            {
                'id': r.id,
                'report_title': r.report.title,
                'project_name': r.project.name,
                'overall_score': r.overall_score,
                'compliance_level': r.compliance_level.value,
                'created_at': r.created_at.isoformat()
            }
            for r in recent_results
        ]
        
        return jsonify(stats)
        
    except Exception as e:
        current_app.logger.error(f"Get compliance stats error: {str(e)}")
        return jsonify({
            'error': 'Failed to fetch compliance statistics'
        }), 500


# Alias routes for backward compatibility and test expectations
@compliance_bp.route('/analyze/<report_id>', methods=['POST'])
@jwt_required()
@log_activity('analyze_compliance', 'compliance')
def analyze_report(report_id):
    """Alias for run_compliance_check - analyzes a report for compliance."""
    return run_compliance_check(report_id)


@compliance_bp.route('/results/<project_id>', methods=['GET'])
@jwt_required()
def get_project_compliance_results(project_id):
    """Get all compliance results for a specific project."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_active:
            return jsonify({
                'error': 'User not found or inactive'
            }), 404
        
        # Verify project exists and user has access
        project = Project.query.get(project_id)
        if not project:
            return jsonify({
                'error': 'Project not found'
            }), 404
        
        # Check access permissions
        if (user.role not in [UserRole.ADMIN, UserRole.COMPLIANCE_OFFICER, UserRole.AUDITOR] and
            project.owner_id != user.id):
            return jsonify({
                'error': 'Access denied to this project'
            }), 403
        
        # Get all compliance results for reports in this project
        results = ComplianceResult.query.join(Report).filter(
            Report.project_id == project_id
        ).order_by(ComplianceResult.created_at.desc()).all()
        
        return jsonify({
            'results': [r.to_dict() for r in results],
            'total': len(results)
        })
        
    except Exception as e:
        current_app.logger.error(f"Get project compliance results error: {str(e)}")
        return jsonify({
            'error': 'Failed to fetch compliance results'
        }), 500


@compliance_bp.route('/results/detail/<result_id>', methods=['GET'])
@jwt_required()
def get_compliance_result_detail(result_id):
    """Get detailed compliance result by ID."""
    return get_compliance_result(result_id)


@compliance_bp.route('/statistics', methods=['GET'])
@jwt_required()
def get_compliance_statistics_alias():
    """Alias for get_compliance_stats."""
    return get_compliance_stats()


@compliance_bp.route('/reanalyze/<report_id>', methods=['POST'])
@jwt_required()
@log_activity('reanalyze_report', 'compliance')
def reanalyze_report(report_id):
    """Reanalyze a report with optional new parameters."""
    # Force reanalysis by adding force_reanalyze flag
    if request.is_json:
        data = request.get_json()
    else:
        data = {}
    
    data['force_reanalyze'] = True
    
    # Temporarily modify request to include force_reanalyze
    from flask import Request
    original_get_json = request.get_json
    request.get_json = lambda: data
    
    result = run_compliance_check(report_id)
    
    # Restore original get_json
    request.get_json = original_get_json
    
    return result


@compliance_bp.route('/export/<result_id>', methods=['GET'])
@jwt_required()
def export_compliance_report(result_id):
    """Export compliance result in various formats (PDF, Excel, JSON)."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_active:
            return jsonify({
                'error': 'User not found or inactive'
            }), 404
        
        export_format = request.args.get('format', 'json').lower()
        
        compliance_result = ComplianceResult.query.get(result_id)
        if not compliance_result:
            return jsonify({
                'error': 'Compliance result not found'
            }), 404
        
        # Check access permissions
        report = compliance_result.report
        project = report.project
        
        if (user.role not in [UserRole.ADMIN, UserRole.COMPLIANCE_OFFICER, UserRole.AUDITOR] and
            project.owner_id != user.id):
            return jsonify({
                'error': 'Access denied to this compliance result'
            }), 403
        
        # For now, return JSON format (PDF and Excel export can be implemented later)
        if export_format in ['pdf', 'excel']:
            return jsonify({
                'message': f'{export_format.upper()} export not yet implemented',
                'data': compliance_result.to_dict()
            }), 200
        else:
            return jsonify({
                'compliance_result': compliance_result.to_dict(),
                'export_format': 'json'
            })
        
    except Exception as e:
        current_app.logger.error(f"Export compliance report error: {str(e)}")
        return jsonify({
            'error': 'Failed to export compliance report'
        }), 500