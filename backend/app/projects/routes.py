"""
Project management routes for CRUD operations on mining exploration projects.
"""
from flask import request, jsonify, current_app, g
from flask_jwt_extended import jwt_required, get_jwt_identity
from sqlalchemy import or_, and_, text, desc
from datetime import datetime, timezone

from . import projects_bp
from .. import db
from ..models import Project, ProjectStatus, User, UserRole, ComplianceResult, Report
from ..utils.decorators import (
    log_activity, require_project_access, validate_json, 
    require_compliance_officer_or_admin
)
from ..utils.validators import validate_project_code, validate_mineral_type


@projects_bp.route('', methods=['GET'])
@jwt_required()
def get_projects():
    """
    Get list of projects accessible to the current user.
    
    Query parameters:
    - page (int): Page number (default: 1)
    - per_page (int): Items per page (default: 20, max: 100)
    - status (str): Filter by project status
    - mineral_type (str): Filter by mineral type
    - search (str): Search in project name, code, or description
    - sort_by (str): Sort field (name, created_at, updated_at)
    - sort_order (str): Sort order (asc, desc)
    """
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_active:
            return jsonify({
                'error': 'User not found or inactive'
            }), 404
        
        # Get query parameters
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)
        status_filter = request.args.get('status')
        mineral_filter = request.args.get('mineral_type')
        search_query = request.args.get('search', '').strip()
        sort_by = request.args.get('sort_by', 'updated_at')
        sort_order = request.args.get('sort_order', 'desc')
        
        # Build base query based on user role
        if user.role == UserRole.ADMIN:
            # Admin sees all projects
            query = Project.query
        elif user.role in [UserRole.COMPLIANCE_OFFICER, UserRole.AUDITOR]:
            # Compliance officers and auditors see all projects
            query = Project.query
        else:
            # Other users see only their own projects
            query = Project.query.filter_by(owner_id=user.id)
        
        # Apply filters
        if status_filter:
            try:
                status_enum = ProjectStatus(status_filter)
                query = query.filter_by(status=status_enum)
            except ValueError:
                return jsonify({
                    'error': 'Invalid status filter',
                    'valid_statuses': [s.value for s in ProjectStatus]
                }), 400
        
        if mineral_filter:
            query = query.filter(Project.mineral_type.ilike(f'%{mineral_filter}%'))
        
        if search_query:
            query = query.filter(
                or_(
                    Project.name.ilike(f'%{search_query}%'),
                    Project.project_code.ilike(f'%{search_query}%'),
                    Project.description.ilike(f'%{search_query}%'),
                    Project.location.ilike(f'%{search_query}%')
                )
            )
        
        # Apply sorting
        sort_column = getattr(Project, sort_by, Project.updated_at)
        if sort_order.lower() == 'desc':
            query = query.order_by(sort_column.desc())
        else:
            query = query.order_by(sort_column.asc())
        
        # Execute pagination
        pagination = query.paginate(
            page=page, 
            per_page=per_page, 
            error_out=False
        )
        
        projects = [project.to_dict() for project in pagination.items]
        
        return jsonify({
            'projects': projects,
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': pagination.total,
                'pages': pagination.pages,
                'has_next': pagination.has_next,
                'has_prev': pagination.has_prev
            },
            'filters': {
                'status': status_filter,
                'mineral_type': mineral_filter,
                'search': search_query
            }
        })
        
    except Exception as e:
        current_app.logger.error(f"Get projects error: {str(e)}")
        return jsonify({
            'error': 'Failed to fetch projects'
        }), 500


@projects_bp.route('/<project_id>', methods=['GET'])
@jwt_required()
@require_project_access
def get_project(project_id):
    """Get detailed information about a specific project."""
    try:
        project = g.current_project
        
        # Get additional statistics
        project_data = project.to_dict()
        
        # Add more detailed information
        project_data.update({
            'reports': [report.to_dict() for report in project.reports.all()],
            'compliance_history': [
                result.to_dict() for result in 
                project.compliance_results.order_by(desc(ComplianceResult.created_at)).limit(10).all()
            ]
        })
        
        return jsonify({
            'project': project_data
        })
        
    except Exception as e:
        current_app.logger.error(f"Get project error: {str(e)}")
        return jsonify({
            'error': 'Failed to fetch project details'
        }), 500


@projects_bp.route('', methods=['POST'])
@jwt_required()
@validate_json('name', 'project_code')
@log_activity('create_project', 'project')
def create_project():
    """
    Create a new mining exploration project.
    
    Expected JSON payload:
    {
        "name": "Project Name",
        "project_code": "PROJ-001",
        "description": "Project description",
        "mineral_type": "gold",
        "location": "Country/Region"
    }
    """
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_active:
            return jsonify({
                'error': 'User not found or inactive'
            }), 404
        
        # Check permissions - VIEWER role cannot create projects
        if user.role == UserRole.VIEWER:
            return jsonify({
                'error': 'Insufficient permissions to create projects'
            }), 403
        
        data = request.get_json()
        
        # Validate project code format
        project_code = data['project_code'].strip().upper()
        if not validate_project_code(project_code):
            return jsonify({
                'error': 'Invalid project code format',
                'requirements': 'Project code must be 3-50 characters, alphanumeric with hyphens/underscores'
            }), 400
        
        # Check if project code already exists
        existing_project = Project.query.filter_by(project_code=project_code).first()
        if existing_project:
            return jsonify({
                'error': 'Project code already exists'
            }), 409
        
        # Validate mineral type if provided
        mineral_type = data.get('mineral_type', '').strip()
        if mineral_type and not validate_mineral_type(mineral_type):
            return jsonify({
                'error': 'Invalid mineral type',
                'suggestion': 'Use standard mineral names like gold, copper, diamond, etc.'
            }), 400
        
        # Create new project
        project = Project(
            name=data['name'].strip(),
            project_code=project_code,
            description=data.get('description', '').strip(),
            mineral_type=mineral_type.lower() if mineral_type else None,
            location=data.get('location', '').strip(),
            owner_id=user.id,
            status=ProjectStatus.DRAFT
        )
        
        db.session.add(project)
        db.session.commit()
        
        current_app.logger.info(f"Project created: {project.project_code} by {user.username}")
        
        return jsonify({
            'message': 'Project created successfully',
            'project': project.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Create project error: {str(e)}")
        return jsonify({
            'error': 'Project creation failed'
        }), 500


@projects_bp.route('/<project_id>', methods=['PUT'])
@jwt_required()
@require_project_access
@log_activity('update_project', 'project')
def update_project(project_id):
    """
    Update project information.
    
    Expected JSON payload:
    {
        "name": "Updated Project Name",
        "description": "Updated description",
        "mineral_type": "copper",
        "location": "Updated location",
        "status": "active"
    }
    """
    try:
        project = g.current_project
        user = g.current_user
        data = request.get_json()
        
        # Only project owner or admin can update project details
        if project.owner_id != user.id and user.role != UserRole.ADMIN:
            return jsonify({
                'error': 'Only project owner or admin can update project details'
            }), 403
        
        # Update allowed fields
        if 'name' in data:
            project.name = data['name'].strip()
        
        if 'description' in data:
            project.description = data['description'].strip()
        
        if 'mineral_type' in data:
            mineral_type = data['mineral_type'].strip()
            if mineral_type:
                if not validate_mineral_type(mineral_type):
                    return jsonify({
                        'error': 'Invalid mineral type'
                    }), 400
                project.mineral_type = mineral_type.lower()
            else:
                project.mineral_type = None
        
        if 'location' in data:
            project.location = data['location'].strip()
        
        if 'status' in data:
            try:
                new_status = ProjectStatus(data['status'])
                project.status = new_status
            except ValueError:
                return jsonify({
                    'error': 'Invalid project status',
                    'valid_statuses': [s.value for s in ProjectStatus]
                }), 400
        
        project.updated_at = datetime.now(timezone.utc)
        db.session.commit()
        
        current_app.logger.info(f"Project updated: {project.project_code} by {user.username}")
        
        return jsonify({
            'message': 'Project updated successfully',
            'project': project.to_dict()
        })
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Update project error: {str(e)}")
        return jsonify({
            'error': 'Project update failed'
        }), 500


@projects_bp.route('/<project_id>', methods=['DELETE'])
@jwt_required()
@require_project_access
@log_activity('delete_project', 'project')
def delete_project(project_id):
    """Delete a project and all associated data."""
    try:
        project = g.current_project
        user = g.current_user
        
        # VIEWER role cannot delete projects
        if user.role == UserRole.VIEWER:
            return jsonify({
                'error': 'Insufficient permissions to delete projects'
            }), 403
        
        # Only project owner or admin can delete projects
        if project.owner_id != user.id and user.role != UserRole.ADMIN:
            return jsonify({
                'error': 'Only project owner or admin can delete projects'
            }), 403
        
        # Check if project has reports - might want to prevent deletion
        if project.reports.count() > 0:
            return jsonify({
                'error': 'Cannot delete project with existing reports',
                'suggestion': 'Archive the project instead or delete all reports first'
            }), 409
        
        project_code = project.project_code
        db.session.delete(project)
        db.session.commit()
        
        current_app.logger.info(f"Project deleted: {project_code} by {user.username}")
        
        return jsonify({
            'message': 'Project deleted successfully'
        })
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Delete project error: {str(e)}")
        return jsonify({
            'error': 'Project deletion failed'
        }), 500


@projects_bp.route('/<project_id>/archive', methods=['POST'])
@jwt_required()
@require_project_access
@log_activity('archive_project', 'project')
def archive_project(project_id):
    """Archive a project (soft delete)."""
    try:
        project = g.current_project
        user = g.current_user
        
        # Only project owner or admin can archive projects
        if project.owner_id != user.id and user.role != UserRole.ADMIN:
            return jsonify({
                'error': 'Only project owner or admin can archive projects'
            }), 403
        
        project.status = ProjectStatus.ARCHIVED
        project.updated_at = datetime.now(timezone.utc)
        db.session.commit()
        
        current_app.logger.info(f"Project archived: {project.project_code} by {user.username}")
        
        return jsonify({
            'message': 'Project archived successfully',
            'project': project.to_dict()
        })
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Archive project error: {str(e)}")
        return jsonify({
            'error': 'Project archival failed'
        }), 500


@projects_bp.route('/stats', methods=['GET'])
@jwt_required()
def get_project_stats():
    """Get project statistics for the current user."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_active:
            return jsonify({
                'error': 'User not found or inactive'
            }), 404
        
        # Build base query based on user role
        if user.role == UserRole.ADMIN:
            base_query = Project.query
        elif user.role in [UserRole.COMPLIANCE_OFFICER, UserRole.AUDITOR]:
            base_query = Project.query
        else:
            base_query = Project.query.filter_by(owner_id=user.id)
        
        # Calculate statistics
        stats = {
            'total_projects': base_query.count(),
            'by_status': {},
            'by_mineral_type': {},
            'recent_activity': []
        }
        
        # Projects by status
        for status in ProjectStatus:
            count = base_query.filter_by(status=status).count()
            stats['by_status'][status.value] = count
        
        # Projects by mineral type
        mineral_stats = db.session.query(
            Project.mineral_type, 
            db.func.count(Project.id).label('count')
        ).filter(
            Project.id.in_([p.id for p in base_query.all()])
        ).group_by(Project.mineral_type).all()
        
        for mineral, count in mineral_stats:
            stats['by_mineral_type'][mineral or 'unspecified'] = count
        
        # Recent projects (last 10)
        recent_projects = base_query.order_by(
            Project.updated_at.desc()
        ).limit(10).all()
        
        stats['recent_activity'] = [
            {
                'id': p.id,
                'name': p.name,
                'project_code': p.project_code,
                'status': p.status.value,
                'updated_at': p.updated_at.isoformat()
            }
            for p in recent_projects
        ]
        
        return jsonify(stats)
        
    except Exception as e:
        current_app.logger.error(f"Project stats error: {str(e)}")
        return jsonify({
            'error': 'Failed to fetch project statistics'
        }), 500


@projects_bp.route('/<project_id>/reports', methods=['GET'])
@jwt_required()
@require_project_access
def get_project_reports(project_id):
    """Get all reports for a specific project."""
    try:
        project = g.current_project
        
        # Get all reports for the project
        reports = project.reports.all()
        
        return jsonify({
            'reports': [report.to_dict() for report in reports],
            'total': len(reports)
        })
        
    except Exception as e:
        current_app.logger.error(f"Get project reports error: {str(e)}")
        return jsonify({
            'error': 'Failed to fetch project reports'
        }), 500


@projects_bp.route('/<project_id>/compliance-history', methods=['GET'])
@jwt_required()
@require_project_access
def get_project_compliance_history(project_id):
    """Get compliance analysis history for a specific project."""
    try:
        project = g.current_project
        
        # Get all compliance results for reports in this project
        compliance_results = ComplianceResult.query.join(Report).filter(
            Report.project_id == project.id
        ).order_by(desc(ComplianceResult.created_at)).all()
        
        return jsonify({
            'compliance_history': [result.to_dict() for result in compliance_results],
            'total': len(compliance_results)
        })
        
    except Exception as e:
        current_app.logger.error(f"Get project compliance history error: {str(e)}")
        return jsonify({
            'error': 'Failed to fetch compliance history'
        }), 500
        
    except Exception as e:
        current_app.logger.error(f"Get project stats error: {str(e)}")
        return jsonify({
            'error': 'Failed to fetch project statistics'
        }), 500