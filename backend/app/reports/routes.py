"""
Report management routes for uploading, processing, and managing mining exploration reports.
"""
import os
from flask import request, jsonify, current_app, send_file, g
from flask_jwt_extended import jwt_required, get_jwt_identity
from werkzeug.utils import secure_filename
from datetime import datetime, timezone
import mimetypes
from sqlalchemy import or_, desc

from . import reports_bp
from .. import db
from ..models import Report, ReportStatus, Project, User, UserRole, ComplianceResult
from ..utils.decorators import (
    log_activity, require_project_access, validate_json
)
from ..utils.validators import validate_file_extension, sanitize_filename
from ..utils.file_validation import validate_file_upload, FileValidationError


@reports_bp.route('', methods=['GET'])
@jwt_required()
def get_reports():
    """
    Get list of reports accessible to the current user.
    
    Query parameters:
    - project_id (str): Filter by project ID
    - status (str): Filter by report status
    - page (int): Page number (default: 1)
    - per_page (int): Items per page (default: 20, max: 100)
    - search (str): Search in report title or filename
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
        status_filter = request.args.get('status')
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)
        search_query = request.args.get('search', '').strip()
        
        # Build base query based on user role and project access
        if user.role == UserRole.ADMIN:
            # Admin sees all reports
            query = Report.query
        elif user.role in [UserRole.COMPLIANCE_OFFICER, UserRole.AUDITOR]:
            # Compliance officers and auditors see all reports
            query = Report.query
        else:
            # Other users see only reports from their projects
            user_projects = Project.query.filter_by(owner_id=user.id).all()
            project_ids = [p.id for p in user_projects]
            query = Report.query.filter(Report.project_id.in_(project_ids))
        
        # Apply filters
        if project_id:
            # Additional project access check
            project = Project.query.get(project_id)
            if not project:
                return jsonify({
                    'error': 'Project not found'
                }), 404
            
            # Check if user has access to this specific project
            if (user.role not in [UserRole.ADMIN, UserRole.COMPLIANCE_OFFICER, UserRole.AUDITOR] and 
                project.owner_id != user.id):
                return jsonify({
                    'error': 'Access denied to this project'
                }), 403
            
            query = query.filter_by(project_id=project_id)
        
        if status_filter:
            try:
                status_enum = ReportStatus(status_filter)
                query = query.filter_by(status=status_enum)
            except ValueError:
                return jsonify({
                    'error': 'Invalid status filter',
                    'valid_statuses': [s.value for s in ReportStatus]
                }), 400
        
        if search_query:
            query = query.filter(
                or_(
                    Report.title.ilike(f'%{search_query}%'),
                    Report.filename.ilike(f'%{search_query}%')
                )
            )
        
        # Execute pagination
        query = query.order_by(Report.created_at.desc())
        pagination = query.paginate(
            page=page, 
            per_page=per_page, 
            error_out=False
        )
        
        reports = [report.to_dict() for report in pagination.items]
        
        return jsonify({
            'reports': reports,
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
                'status': status_filter,
                'search': search_query
            }
        })
        
    except Exception as e:
        current_app.logger.error(f"Get reports error: {str(e)}")
        return jsonify({
            'error': 'Failed to fetch reports'
        }), 500


@reports_bp.route('/<report_id>', methods=['GET'])
@jwt_required()
def get_report(report_id):
    """Get detailed information about a specific report."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_active:
            return jsonify({
                'error': 'User not found or inactive'
            }), 404
        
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
                'error': 'Access denied to this report'
            }), 403
        
        # Get additional report data
        report_data = report.to_dict()
        
        # Add compliance results if any
        compliance_results = [
            result.to_dict() for result in 
            report.compliance_results.order_by(desc(ComplianceResult.created_at)).all()
        ]
        report_data['compliance_results'] = compliance_results
        
        return jsonify({
            'report': report_data
        })
        
    except Exception as e:
        current_app.logger.error(f"Get report error: {str(e)}")
        return jsonify({
            'error': 'Failed to fetch report details'
        }), 500


@reports_bp.route('', methods=['POST'])
@jwt_required()
@log_activity('upload_report', 'report')
def upload_report():
    """
    Upload a new mining exploration report.
    
    Expected form data:
    - file: PDF file (required)
    - project_id: Project ID (required)
    - title: Report title (optional, defaults to filename)
    """
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_active:
            return jsonify({
                'error': 'User not found or inactive'
            }), 404
        
        # Check if file is present
        if 'file' not in request.files:
            return jsonify({
                'error': 'No file provided'
            }), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({
                'error': 'No file selected'
            }), 400
        
        # Get project_id
        project_id = request.form.get('project_id')
        if not project_id:
            return jsonify({
                'error': 'Project ID is required'
            }), 400
        
        # Verify project exists and user has access
        project = Project.query.get(project_id)
        if not project:
            return jsonify({
                'error': 'Project not found'
            }), 404
        
        # Check project access
        if (user.role not in [UserRole.ADMIN, UserRole.COMPLIANCE_OFFICER] and 
            project.owner_id != user.id):
            return jsonify({
                'error': 'Access denied to this project'
            }), 403
        
        # Comprehensive file validation (magic bytes, size, type)
        max_size = current_app.config.get('MAX_CONTENT_LENGTH', 50 * 1024 * 1024)
        allowed_extensions = {'.pdf', '.doc', '.docx'}
        
        try:
            is_valid, error, file_info = validate_file_upload(
                file, 
                max_size=max_size,
                allowed_extensions=allowed_extensions
            )
        except FileValidationError as e:
            return jsonify({
                'error': 'File validation failed',
                'details': str(e)
            }), 400
        
        # Generate unique filename to avoid conflicts
        timestamp = datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
        original_filename = file_info['filename']
        secure_filename_result = secure_filename(sanitize_filename(original_filename))
        unique_filename = f"{timestamp}_{secure_filename_result}"
        
        # Create upload directory if it doesn't exist
        upload_folder = current_app.config.get('UPLOAD_FOLDER', 'uploads')
        project_folder = os.path.join(upload_folder, project_id)
        os.makedirs(project_folder, exist_ok=True)
        
        # Save file
        file_path = os.path.join(project_folder, unique_filename)
        file.save(file_path)
        
        # Get file info from validation
        file_size = file_info['size']
        mime_type = file_info['mime_type']
        
        # Get report title
        title = request.form.get('title', '').strip()
        if not title:
            title = os.path.splitext(original_filename)[0]
        
        # Create report record
        report = Report(
            title=title,
            filename=original_filename,
            file_path=file_path,
            file_size=file_size,
            mime_type=mime_type,
            status=ReportStatus.UPLOADED,
            project_id=project_id,
            uploaded_by=user.id
        )
        
        db.session.add(report)
        db.session.commit()
        
        current_app.logger.info(
            f"Report uploaded: {original_filename} to project {project.project_code} by {user.username}"
        )
        
        return jsonify({
            'message': 'Report uploaded successfully',
            'report': report.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Upload report error: {str(e)}")
        return jsonify({
            'error': 'Report upload failed',
            'message': str(e)
        }), 500


@reports_bp.route('/<report_id>/download', methods=['GET'])
@jwt_required()
@log_activity('download_report', 'report')
def download_report(report_id):
    """Download a report file."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_active:
            return jsonify({
                'error': 'User not found or inactive'
            }), 404
        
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
                'error': 'Access denied to this report'
            }), 403
        
        # Check if file exists
        if not os.path.exists(report.file_path):
            return jsonify({
                'error': 'Report file not found on disk'
            }), 404
        
        return send_file(
            report.file_path,
            as_attachment=True,
            download_name=report.filename,
            mimetype=report.mime_type
        )
        
    except Exception as e:
        current_app.logger.error(f"Download report error: {str(e)}")
        return jsonify({
            'error': 'Failed to download report'
        }), 500


@reports_bp.route('/<report_id>', methods=['PUT'])
@jwt_required()
@log_activity('update_report', 'report')
def update_report(report_id):
    """
    Update report metadata.
    
    Expected JSON payload:
    {
        "title": "Updated Report Title"
    }
    """
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_active:
            return jsonify({
                'error': 'User not found or inactive'
            }), 404
        
        report = Report.query.get(report_id)
        if not report:
            return jsonify({
                'error': 'Report not found'
            }), 404
        
        # Check access permissions (only uploader, project owner, or admin can update)
        project = report.project
        if (user.role != UserRole.ADMIN and 
            project.owner_id != user.id and 
            report.uploaded_by != user.id):
            return jsonify({
                'error': 'Access denied to modify this report'
            }), 403
        
        data = request.get_json()
        
        # Update allowed fields
        if 'title' in data:
            report.title = data['title'].strip()
        
        report.updated_at = datetime.now(timezone.utc)
        db.session.commit()
        
        current_app.logger.info(f"Report updated: {report.filename} by {user.username}")
        
        return jsonify({
            'message': 'Report updated successfully',
            'report': report.to_dict()
        })
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Update report error: {str(e)}")
        return jsonify({
            'error': 'Report update failed'
        }), 500


@reports_bp.route('/<report_id>', methods=['DELETE'])
@jwt_required()
@log_activity('delete_report', 'report')
def delete_report(report_id):
    """Delete a report and its associated file."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_active:
            return jsonify({
                'error': 'User not found or inactive'
            }), 404
        
        report = Report.query.get(report_id)
        if not report:
            return jsonify({
                'error': 'Report not found'
            }), 404
        
        # Check access permissions (only uploader, project owner, or admin can delete)
        project = report.project
        if (user.role != UserRole.ADMIN and 
            project.owner_id != user.id and 
            report.uploaded_by != user.id):
            return jsonify({
                'error': 'Access denied to delete this report'
            }), 403
        
        # Check if report has compliance results
        if report.compliance_results.count() > 0:
            return jsonify({
                'error': 'Cannot delete report with compliance analysis results',
                'suggestion': 'Delete compliance results first or contact administrator'
            }), 409
        
        # Delete physical file
        file_path = report.file_path
        filename = report.filename
        
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except OSError as e:
            current_app.logger.warning(f"Failed to delete file {file_path}: {str(e)}")
        
        # Delete database record
        db.session.delete(report)
        db.session.commit()
        
        current_app.logger.info(f"Report deleted: {filename} by {user.username}")
        
        return jsonify({
            'message': 'Report deleted successfully'
        })
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Delete report error: {str(e)}")
        return jsonify({
            'error': 'Report deletion failed'
        }), 500


@reports_bp.route('/stats', methods=['GET'])
@jwt_required()
def get_report_stats():
    """Get report statistics for the current user."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_active:
            return jsonify({
                'error': 'User not found or inactive'
            }), 404
        
        # Build base query based on user role
        if user.role == UserRole.ADMIN:
            base_query = Report.query
        elif user.role in [UserRole.COMPLIANCE_OFFICER, UserRole.AUDITOR]:
            base_query = Report.query
        else:
            user_projects = Project.query.filter_by(owner_id=user.id).all()
            project_ids = [p.id for p in user_projects]
            base_query = Report.query.filter(Report.project_id.in_(project_ids))
        
        # Calculate statistics
        stats = {
            'total_reports': base_query.count(),
            'by_status': {},
            'total_size_mb': 0,
            'recent_uploads': []
        }
        
        # Reports by status
        for status in ReportStatus:
            count = base_query.filter_by(status=status).count()
            stats['by_status'][status.value] = count
        
        # Calculate total file size
        size_result = db.session.query(
            db.func.sum(Report.file_size).label('total_size')
        ).filter(
            Report.id.in_([r.id for r in base_query.all()])
        ).first()
        
        if size_result.total_size:
            stats['total_size_mb'] = round(size_result.total_size / (1024 * 1024), 2)
        
        # Recent uploads (last 10)
        recent_reports = base_query.order_by(
            Report.created_at.desc()
        ).limit(10).all()
        
        stats['recent_uploads'] = [
            {
                'id': r.id,
                'title': r.title,
                'filename': r.filename,
                'project_name': r.project.name,
                'status': r.status.value,
                'created_at': r.created_at.isoformat()
            }
            for r in recent_reports
        ]
        
        return jsonify(stats)
        
    except Exception as e:
        current_app.logger.error(f"Get report stats error: {str(e)}")
        return jsonify({
            'error': 'Failed to fetch report statistics'
        }), 500


# Alias route for backward compatibility
@reports_bp.route('/upload', methods=['POST'])
@jwt_required()
@log_activity('upload_report', 'report')
def upload_report_alias():
    """Alias for upload_report - uploads a new report."""
    return upload_report()