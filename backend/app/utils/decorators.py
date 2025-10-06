"""
Decorators for common functionality like logging, auth, validation.
"""
from functools import wraps
from flask import request, current_app, g
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request, get_jwt
from datetime import datetime, timezone
import uuid

from ..models import User, AuditLog, UserRole
from .. import db


def log_activity(action: str, resource_type: str = None):
    """
    Decorator to log user activities for audit trail.
    
    Args:
        action (str): Action being performed (e.g., 'user_login', 'upload_report')
        resource_type (str): Type of resource being acted upon (optional)
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Execute the original function first
            result = f(*args, **kwargs)
            
            # Determine status code from result
            status_code = None
            if hasattr(result, 'status_code'):
                status_code = result.status_code
            elif isinstance(result, tuple) and len(result) >= 2:
                # Handle tuple responses like ({'data': ...}, 200)
                status_code = result[1] if isinstance(result[1], int) else None
            
            # Log the activity (only log successful actions)
            if status_code and 200 <= status_code < 300:
                try:
                    user_id = None
                    try:
                        # Try to get user from JWT token
                        verify_jwt_in_request(optional=True)
                        user_id = get_jwt_identity()
                    except:
                        pass  # No JWT token or invalid token
                    
                    # Create audit log entry
                    audit_log = AuditLog(
                        user_id=user_id,
                        action=action,
                        resource_type=resource_type,
                        resource_id=kwargs.get('id') or (request.view_args.get('id') if request.view_args else None),
                        details={
                            'endpoint': request.endpoint if request.endpoint else f.__name__,
                            'method': request.method if hasattr(request, 'method') else 'UNKNOWN',
                            'url': request.url if hasattr(request, 'url') else None,
                            'data_keys': list(request.get_json().keys()) if request.is_json and hasattr(request, 'is_json') else None
                        },
                        ip_address=request.remote_addr if hasattr(request, 'remote_addr') else None,
                        user_agent=request.headers.get('User-Agent') if hasattr(request, 'headers') else None
                    )
                    
                    db.session.add(audit_log)
                    db.session.commit()
                    
                except Exception as e:
                    current_app.logger.warning(f"Failed to log activity {action}: {str(e)}")
                    db.session.rollback()
                    # Don't fail the original request due to logging issues
            
            return result
        return decorated_function
    return decorator


def require_role(*allowed_roles):
    """
    Decorator to require specific user roles for access.
    
    Args:
        *allowed_roles: UserRole enum values that are allowed access
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            verify_jwt_in_request()
            
            user_id = get_jwt_identity()
            user = User.query.get(user_id)
            
            if not user or not user.is_active:
                return {
                    'error': 'User not found or inactive'
                }, 404
            
            if user.role not in allowed_roles:
                return {
                    'error': 'Insufficient permissions',
                    'required_roles': [role.value for role in allowed_roles],
                    'user_role': user.role.value
                }, 403
            
            # Store user in g for use in the view function
            g.current_user = user
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def require_admin(f):
    """Decorator to require admin role."""
    return require_role(UserRole.ADMIN)(f)


def require_compliance_officer_or_admin(f):
    """Decorator to require compliance officer or admin role."""
    return require_role(UserRole.COMPLIANCE_OFFICER, UserRole.ADMIN)(f)


def require_project_access(f):
    """
    Decorator to ensure user has access to the specified project.
    Expects 'project_id' in the URL parameters or request data.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        verify_jwt_in_request()
        
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_active:
            return {
                'error': 'User not found or inactive'
            }, 404
        
        # Get project_id from URL params or request data
        project_id = kwargs.get('project_id') or request.view_args.get('project_id')
        if not project_id and request.is_json:
            project_id = request.get_json().get('project_id')
        
        if not project_id:
            return {
                'error': 'Project ID is required'
            }, 400
        
        # Check if user owns the project or has appropriate role
        from ..models import Project
        project = Project.query.get(project_id)
        
        if not project:
            return {
                'error': 'Project not found'
            }, 404
        
        # Admin users have access to all projects
        # Users can access their own projects
        # Compliance officers and auditors can access all projects
        if (user.role == UserRole.ADMIN or
            project.owner_id == user.id or 
            user.role in [UserRole.COMPLIANCE_OFFICER, UserRole.AUDITOR]):
            g.current_user = user
            g.current_project = project
            return f(*args, **kwargs)
        
        return {
            'error': 'Access denied to this project'
        }, 403
    
    return decorated_function


def validate_json(*required_fields):
    """
    Decorator to validate JSON request data and ensure required fields are present.
    
    Args:
        *required_fields: Field names that must be present in JSON data
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not request.is_json:
                return {
                    'error': 'Content-Type must be application/json'
                }, 400
            
            data = request.get_json()
            if not data:
                return {
                    'error': 'Invalid JSON data'
                }, 400
            
            # Check for required fields
            missing_fields = [field for field in required_fields if not data.get(field)]
            if missing_fields:
                return {
                    'error': 'Missing required fields',
                    'missing_fields': missing_fields
                }, 400
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def rate_limit(max_requests: int, per_seconds: int):
    """
    Simple rate limiting decorator (in-memory, for demo purposes).
    For production, use Redis or a proper rate limiting service.
    
    Args:
        max_requests (int): Maximum number of requests
        per_seconds (int): Time window in seconds
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # This is a simplified rate limiter
            # In production, use Redis with sliding window or token bucket
            
            client_ip = request.remote_addr
            current_time = datetime.now(timezone.utc)
            
            # For now, just log the request (implement proper rate limiting as needed)
            current_app.logger.debug(f"Rate limit check for {client_ip}: {request.endpoint}")
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator