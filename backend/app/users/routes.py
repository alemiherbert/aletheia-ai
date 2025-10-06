"""
User management routes for admin functions.
"""
from flask import request, jsonify, current_app, g
from flask_jwt_extended import jwt_required, get_jwt_identity
from sqlalchemy import or_
from datetime import datetime, timezone

from . import users_bp
from .. import db
from ..models import User, UserRole, Project, Report, ComplianceResult, AuditLog
from ..utils.decorators import (
    require_admin, require_compliance_officer_or_admin,
    log_activity, validate_json
)
from ..utils.validators import validate_email, validate_password


@users_bp.route('', methods=['GET'])
@jwt_required()
@require_compliance_officer_or_admin
def get_users():
    """
    Get list of users (Admin and Compliance Officer access).
    
    Query parameters:
    - page (int): Page number (default: 1)
    - per_page (int): Items per page (default: 20, max: 100)
    - role (str): Filter by user role
    - active (bool): Filter by active status
    - search (str): Search in name, email, or username
    - sort_by (str): Sort field (created_at, last_login, username)
    - sort_order (str): Sort order (asc, desc)
    """
    try:
        # Get query parameters
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)
        role_filter = request.args.get('role')
        active_filter = request.args.get('active')
        search_query = request.args.get('search', '').strip()
        sort_by = request.args.get('sort_by', 'created_at')
        sort_order = request.args.get('sort_order', 'desc')
        
        # Build query
        query = User.query
        
        # Apply filters
        if role_filter:
            try:
                role_enum = UserRole(role_filter)
                query = query.filter_by(role=role_enum)
            except ValueError:
                return jsonify({
                    'error': 'Invalid role filter',
                    'valid_roles': [r.value for r in UserRole]
                }), 400
        
        if active_filter is not None:
            is_active = active_filter.lower() == 'true'
            query = query.filter_by(is_active=is_active)
        
        if search_query:
            query = query.filter(
                or_(
                    User.first_name.ilike(f'%{search_query}%'),
                    User.last_name.ilike(f'%{search_query}%'),
                    User.email.ilike(f'%{search_query}%'),
                    User.username.ilike(f'%{search_query}%')
                )
            )
        
        # Apply sorting
        sort_column = getattr(User, sort_by, User.created_at)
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
        
        users = [user.to_dict() for user in pagination.items]
        
        return jsonify({
            'users': users,
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': pagination.total,
                'pages': pagination.pages,
                'has_next': pagination.has_next,
                'has_prev': pagination.has_prev
            },
            'filters': {
                'role': role_filter,
                'active': active_filter,
                'search': search_query
            }
        })
        
    except Exception as e:
        current_app.logger.error(f"Get users error: {str(e)}")
        return jsonify({
            'error': 'Failed to fetch users'
        }), 500


@users_bp.route('/<user_id>', methods=['GET'])
@jwt_required()
@require_compliance_officer_or_admin
def get_user_detail(user_id):
    """Get detailed information about a specific user."""
    try:
        user = User.query.get(user_id)
        if not user:
            return jsonify({
                'error': 'User not found'
            }), 404
        
        # Get user statistics
        user_data = user.to_dict()
        
        # Add additional information
        user_data.update({
            'project_count': user.projects.count(),
            'recent_projects': [
                {
                    'id': p.id,
                    'name': p.name,
                    'project_code': p.project_code,
                    'status': p.status.value,
                    'updated_at': p.updated_at.isoformat()
                }
                for p in user.projects.order_by(Project.updated_at.desc()).limit(5).all()
            ],
            'upload_count': Report.query.filter_by(uploaded_by=user.id).count(),
            'recent_activity': [
                {
                    'action': log.action,
                    'resource_type': log.resource_type,
                    'created_at': log.created_at.isoformat()
                }
                for log in user.audit_logs.order_by(AuditLog.created_at.desc()).limit(10).all()
            ]
        })
        
        return jsonify({
            'user': user_data
        })
        
    except Exception as e:
        current_app.logger.error(f"Get user detail error: {str(e)}")
        return jsonify({
            'error': 'Failed to fetch user details'
        }), 500


@users_bp.route('', methods=['POST'])
@jwt_required()
@require_admin
@validate_json('email', 'username', 'password', 'first_name', 'last_name', 'role')
@log_activity('create_user', 'user')
def create_user():
    """
    Create a new user account (Admin only).
    
    Expected JSON payload:
    {
        "email": "user@example.com",
        "username": "username",
        "password": "password",
        "first_name": "John",
        "last_name": "Doe",
        "role": "compliance_officer",
        "is_active": true
    }
    """
    try:
        data = request.get_json()
        
        # Validate email format
        if not validate_email(data['email']):
            return jsonify({
                'error': 'Invalid email format'
            }), 400
        
        # Validate password strength
        password_validation = validate_password(data['password'])
        if not password_validation['valid']:
            return jsonify({
                'error': 'Password does not meet requirements',
                'requirements': password_validation['errors']
            }), 400
        
        # Check if user already exists
        if User.query.filter_by(email=data['email']).first():
            return jsonify({
                'error': 'User with this email already exists'
            }), 409
        
        if User.query.filter_by(username=data['username']).first():
            return jsonify({
                'error': 'Username already taken'
            }), 409
        
        # Validate role
        try:
            role = UserRole(data['role'])
        except ValueError:
            return jsonify({
                'error': 'Invalid role',
                'valid_roles': [r.value for r in UserRole]
            }), 400
        
        # Create new user
        user = User(
            email=data['email'].lower().strip(),
            username=data['username'].strip(),
            first_name=data['first_name'].strip(),
            last_name=data['last_name'].strip(),
            role=role,
            is_active=data.get('is_active', True)
        )
        user.set_password(data['password'])
        
        db.session.add(user)
        db.session.commit()
        
        current_app.logger.info(f"User created by admin: {user.username} ({user.email})")
        
        return jsonify({
            'message': 'User created successfully',
            'user': user.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Create user error: {str(e)}")
        return jsonify({
            'error': 'User creation failed'
        }), 500


@users_bp.route('/<user_id>', methods=['PUT'])
@jwt_required()
@require_admin
@log_activity('update_user', 'user')
def update_user(user_id):
    """
    Update user information (Admin only).
    
    Expected JSON payload:
    {
        "first_name": "John",
        "last_name": "Doe",
        "email": "newemail@example.com",
        "role": "auditor",
        "is_active": false
    }
    """
    try:
        user = User.query.get(user_id)
        if not user:
            return jsonify({
                'error': 'User not found'
            }), 404
        
        data = request.get_json()
        
        # Update allowed fields
        if 'first_name' in data:
            user.first_name = data['first_name'].strip()
        
        if 'last_name' in data:
            user.last_name = data['last_name'].strip()
        
        if 'email' in data:
            new_email = data['email'].lower().strip()
            if new_email != user.email:
                # Validate new email
                if not validate_email(new_email):
                    return jsonify({
                        'error': 'Invalid email format'
                    }), 400
                
                # Check if email is already taken
                existing_user = User.query.filter_by(email=new_email).first()
                if existing_user and existing_user.id != user.id:
                    return jsonify({
                        'error': 'Email already taken'
                    }), 409
                
                user.email = new_email
        
        if 'role' in data:
            try:
                new_role = UserRole(data['role'])
                user.role = new_role
            except ValueError:
                return jsonify({
                    'error': 'Invalid role',
                    'valid_roles': [r.value for r in UserRole]
                }), 400
        
        if 'is_active' in data:
            user.is_active = bool(data['is_active'])
        
        user.updated_at = datetime.now(timezone.utc)
        db.session.commit()
        
        current_app.logger.info(f"User updated by admin: {user.username}")
        
        return jsonify({
            'message': 'User updated successfully',
            'user': user.to_dict()
        })
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Update user error: {str(e)}")
        return jsonify({
            'error': 'User update failed'
        }), 500


@users_bp.route('/<user_id>/deactivate', methods=['POST'])
@jwt_required()
@require_admin
@log_activity('deactivate_user', 'user')
def deactivate_user(user_id):
    """Deactivate a user account (Admin only)."""
    try:
        current_user_id = get_jwt_identity()
        
        # Prevent admin from deactivating themselves
        if user_id == current_user_id:
            return jsonify({
                'error': 'Cannot deactivate your own account'
            }), 400
        
        user = User.query.get(user_id)
        if not user:
            return jsonify({
                'error': 'User not found'
            }), 404
        
        user.is_active = False
        user.updated_at = datetime.now(timezone.utc)
        db.session.commit()
        
        current_app.logger.info(f"User deactivated by admin: {user.username}")
        
        return jsonify({
            'message': 'User deactivated successfully',
            'user': user.to_dict()
        })
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Deactivate user error: {str(e)}")
        return jsonify({
            'error': 'User deactivation failed'
        }), 500


@users_bp.route('/<user_id>/activate', methods=['POST'])
@jwt_required()
@require_admin
@log_activity('activate_user', 'user')
def activate_user(user_id):
    """Activate a user account (Admin only)."""
    try:
        user = User.query.get(user_id)
        if not user:
            return jsonify({
                'error': 'User not found'
            }), 404
        
        user.is_active = True
        user.updated_at = datetime.now(timezone.utc)
        db.session.commit()
        
        current_app.logger.info(f"User activated by admin: {user.username}")
        
        return jsonify({
            'message': 'User activated successfully',
            'user': user.to_dict()
        })
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Activate user error: {str(e)}")
        return jsonify({
            'error': 'User activation failed'
        }), 500


@users_bp.route('/<user_id>/reset-password', methods=['POST'])
@jwt_required()
@require_admin
@validate_json('new_password')
@log_activity('reset_user_password', 'user')
def reset_user_password(user_id):
    """
    Reset a user's password (Admin only).
    
    Expected JSON payload:
    {
        "new_password": "newpassword"
    }
    """
    try:
        user = User.query.get(user_id)
        if not user:
            return jsonify({
                'error': 'User not found'
            }), 404
        
        data = request.get_json()
        
        # Validate new password
        password_validation = validate_password(data['new_password'])
        if not password_validation['valid']:
            return jsonify({
                'error': 'New password does not meet requirements',
                'requirements': password_validation['errors']
            }), 400
        
        # Update password
        user.set_password(data['new_password'])
        user.updated_at = datetime.now(timezone.utc)
        db.session.commit()
        
        current_app.logger.info(f"Password reset by admin for user: {user.username}")
        
        return jsonify({
            'message': 'Password reset successfully'
        })
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Reset password error: {str(e)}")
        return jsonify({
            'error': 'Password reset failed'
        }), 500


@users_bp.route('/stats', methods=['GET'])
@jwt_required()
@require_compliance_officer_or_admin
def get_user_stats():
    """Get user statistics."""
    try:
        stats = {
            'total_users': User.query.count(),
            'active_users': User.query.filter_by(is_active=True).count(),
            'by_role': {},
            'recent_registrations': [],
            'recent_logins': []
        }
        
        # Users by role
        for role in UserRole:
            count = User.query.filter_by(role=role).count()
            stats['by_role'][role.value] = count
        
        # Recent registrations (last 10)
        recent_registrations = User.query.order_by(
            User.created_at.desc()
        ).limit(10).all()
        
        stats['recent_registrations'] = [
            {
                'id': u.id,
                'username': u.username,
                'full_name': u.full_name,
                'role': u.role.value,
                'created_at': u.created_at.isoformat()
            }
            for u in recent_registrations
        ]
        
        # Recent logins (last 10)
        recent_logins = User.query.filter(
            User.last_login.isnot(None)
        ).order_by(User.last_login.desc()).limit(10).all()
        
        stats['recent_logins'] = [
            {
                'id': u.id,
                'username': u.username,
                'full_name': u.full_name,
                'last_login': u.last_login.isoformat() if u.last_login else None
            }
            for u in recent_logins
        ]
        
        return jsonify(stats)
        
    except Exception as e:
        current_app.logger.error(f"Get user stats error: {str(e)}")
        return jsonify({
            'error': 'Failed to fetch user statistics'
        }), 500


@users_bp.route('/<user_id>/audit-log', methods=['GET'])
@jwt_required()
@require_admin
def get_user_audit_log(user_id):
    """
    Get audit log for a specific user (Admin only).
    
    Query parameters:
    - page (int): Page number (default: 1)
    - per_page (int): Items per page (default: 50)
    - action (str): Filter by action type
    """
    try:
        user = User.query.get(user_id)
        if not user:
            return jsonify({
                'error': 'User not found'
            }), 404
        
        # Get query parameters
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 50, type=int), 100)
        action_filter = request.args.get('action')
        
        # Build query
        query = user.audit_logs
        
        if action_filter:
            query = query.filter(AuditLog.action.ilike(f'%{action_filter}%'))
        
        # Execute pagination
        pagination = query.order_by(AuditLog.created_at.desc()).paginate(
            page=page, 
            per_page=per_page, 
            error_out=False
        )
        
        audit_logs = [log.to_dict() for log in pagination.items]
        
        return jsonify({
            'user_id': user_id,
            'username': user.username,
            'audit_logs': audit_logs,
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': pagination.total,
                'pages': pagination.pages,
                'has_next': pagination.has_next,
                'has_prev': pagination.has_prev
            }
        })
        
    except Exception as e:
        current_app.logger.error(f"Get user audit log error: {str(e)}")
        return jsonify({
            'error': 'Failed to fetch user audit log'
        }), 500