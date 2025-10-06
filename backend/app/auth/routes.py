"""
Authentication routes for login, registration, and JWT token management.
"""
from flask import request, jsonify, current_app
from flask_jwt_extended import (
    create_access_token, create_refresh_token, jwt_required, 
    get_jwt_identity, get_jwt
)
from datetime import datetime, timezone
import re

from . import auth_bp
from .. import db
from ..models import User, UserRole, AuditLog
from ..utils.validators import validate_email, validate_password
from ..utils.decorators import log_activity
from ..utils.rate_limiter import limiter


@auth_bp.route('/register', methods=['POST'])
@limiter.limit("5 per minute")  # Strict limit to prevent spam
@limiter.limit("20 per hour")
@log_activity('user_registration')
def register():
    """
    Register a new user account.
    
    Expected JSON payload:
    {
        "email": "user@example.com",
        "username": "username",
        "password": "password",
        "first_name": "John",
        "last_name": "Doe",
        "role": "compliance_officer"  # Optional, defaults to viewer
    }
    """
    try:
        data = request.get_json()
        
        # Validate required fields
        required_fields = ['email', 'username', 'password', 'first_name', 'last_name']
        missing_fields = [field for field in required_fields if not data.get(field)]
        
        if missing_fields:
            return jsonify({
                'error': 'Missing required fields',
                'missing_fields': missing_fields
            }), 400
        
        # Validate email format
        if not validate_email(data['email']):
            return jsonify({
                'error': 'Invalid email format'
            }), 400
        
        # Validate password strength
        password_validation = validate_password(data['password'])
        if not password_validation['valid']:
            return jsonify({
                'error': 'Password validation failed',
                'requirements': password_validation['errors']
            }), 400
        
        # Check if user already exists
        if User.query.filter_by(email=data['email']).first():
            return jsonify({
                'error': 'User with this email already exists'
            }), 400
        
        if User.query.filter_by(username=data['username']).first():
            return jsonify({
                'error': 'Username already taken'
            }), 400
        
        # Validate role if provided
        role = UserRole.VIEWER  # Default role
        if 'role' in data:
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
            role=role
        )
        user.set_password(data['password'])
        
        db.session.add(user)
        db.session.commit()
        
        current_app.logger.info(f"New user registered: {user.username} ({user.email})")
        
        return jsonify({
            'message': 'User registered successfully',
            'user': user.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Registration error: {str(e)}")
        return jsonify({
            'error': 'Registration failed',
            'message': 'An unexpected error occurred'
        }), 500


@auth_bp.route('/login', methods=['POST'])
@limiter.limit("5 per minute")  # Prevent brute force attacks
@limiter.limit("20 per hour")
@log_activity('user_login')
def login():
    """
    Authenticate user and return JWT tokens.
    
    Expected JSON payload:
    {
        "email": "user@example.com",  # or "username": "username"
        "password": "password"
    }
    """
    try:
        data = request.get_json()
        
        if not data.get('password'):
            return jsonify({
                'error': 'Password is required'
            }), 400
        
        # Allow login with either email or username
        user = None
        if data.get('email'):
            user = User.query.filter_by(email=data['email'].lower()).first()
        elif data.get('username'):
            user = User.query.filter_by(username=data['username']).first()
        else:
            return jsonify({
                'error': 'Email or username is required'
            }), 400
        
        # Validate credentials
        if not user or not user.check_password(data['password']):
            return jsonify({
                'error': 'Invalid credentials'
            }), 401
        
        if not user.is_active:
            return jsonify({
                'error': 'Account is deactivated'
            }), 401
        
        # Update last login
        user.last_login = datetime.now(timezone.utc)
        db.session.commit()
        
        # Create JWT tokens
        access_token = create_access_token(
            identity=user.id,
            additional_claims={
                'role': user.role.value,
                'username': user.username
            }
        )
        refresh_token = create_refresh_token(identity=user.id)
        
        current_app.logger.info(f"User logged in: {user.username}")
        
        return jsonify({
            'message': 'Login successful',
            'access_token': access_token,
            'refresh_token': refresh_token,
            'user': user.to_dict(),
            'expires_in': current_app.config['JWT_ACCESS_TOKEN_EXPIRES'].total_seconds()
        })
        
    except Exception as e:
        current_app.logger.error(f"Login error: {str(e)}")
        return jsonify({
            'error': 'Login failed',
            'message': 'An unexpected error occurred'
        }), 500


@auth_bp.route('/refresh', methods=['POST'])
@limiter.limit("10 per minute")
@jwt_required(refresh=True)
def refresh():
    """
    Refresh JWT access token using refresh token.
    """
    try:
        current_user_id = get_jwt_identity()
        user = User.query.get(current_user_id)
        
        if not user or not user.is_active:
            return jsonify({
                'error': 'User not found or inactive'
            }), 404
        
        # Create new access token
        access_token = create_access_token(
            identity=user.id,
            additional_claims={
                'role': user.role.value,
                'username': user.username
            }
        )
        
        return jsonify({
            'access_token': access_token,
            'expires_in': current_app.config['JWT_ACCESS_TOKEN_EXPIRES'].total_seconds()
        })
        
    except Exception as e:
        current_app.logger.error(f"Token refresh error: {str(e)}")
        return jsonify({
            'error': 'Token refresh failed'
        }), 500


@auth_bp.route('/profile', methods=['GET'])
@jwt_required()
def get_profile():
    """
    Get current user's profile information.
    """
    try:
        current_user_id = get_jwt_identity()
        user = User.query.get(current_user_id)
        
        if not user:
            return jsonify({
                'error': 'User not found'
            }), 404
        
        return jsonify({
            'user': user.to_dict()
        })
        
    except Exception as e:
        current_app.logger.error(f"Profile fetch error: {str(e)}")
        return jsonify({
            'error': 'Failed to fetch profile'
        }), 500


@auth_bp.route('/profile', methods=['PUT'])
@jwt_required()
@log_activity('profile_update')
def update_profile():
    """
    Update current user's profile information.
    
    Expected JSON payload:
    {
        "first_name": "John",
        "last_name": "Doe",
        "email": "newemail@example.com"  # Optional
    }
    """
    try:
        current_user_id = get_jwt_identity()
        user = User.query.get(current_user_id)
        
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
        
        user.updated_at = datetime.now(timezone.utc)
        db.session.commit()
        
        current_app.logger.info(f"Profile updated: {user.username}")
        
        return jsonify({
            'message': 'Profile updated successfully',
            'user': user.to_dict()
        })
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Profile update error: {str(e)}")
        return jsonify({
            'error': 'Profile update failed'
        }), 500


@auth_bp.route('/change-password', methods=['POST'])
@limiter.limit("3 per minute")  # Very strict - password change is sensitive
@limiter.limit("10 per hour")
@jwt_required()
@log_activity('password_change')
def change_password():
    """
    Change user's password.
    
    Expected JSON payload:
    {
        "current_password": "oldpassword",
        "new_password": "newpassword"
    }
    """
    try:
        current_user_id = get_jwt_identity()
        user = User.query.get(current_user_id)
        
        if not user:
            return jsonify({
                'error': 'User not found'
            }), 404
        
        data = request.get_json()
        
        if not data.get('current_password') or not data.get('new_password'):
            return jsonify({
                'error': 'Both current and new passwords are required'
            }), 400
        
        # Verify current password
        if not user.check_password(data['current_password']):
            return jsonify({
                'error': 'Current password is incorrect'
            }), 401
        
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
        
        current_app.logger.info(f"Password changed: {user.username}")
        
        return jsonify({
            'message': 'Password changed successfully'
        })
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Password change error: {str(e)}")
        return jsonify({
            'error': 'Password change failed'
        }), 500


@auth_bp.route('/logout', methods=['POST'])
@jwt_required()
@log_activity('user_logout')
def logout():
    """
    Logout user by blacklisting the JWT token.
    Token will be revoked and cannot be used again until it expires naturally.
    """
    try:
        from flask_jwt_extended import get_jwt
        
        current_user_id = get_jwt_identity()
        user = User.query.get(current_user_id)
        
        # Get JWT token identifier (jti) and add to blacklist
        jwt_data = get_jwt()
        jti = jwt_data['jti']
        token_expires = current_app.config['JWT_ACCESS_TOKEN_EXPIRES']
        
        # Add token to Redis blacklist with expiration
        current_app.jwt_redis_blocklist.setex(
            f"jwt_blacklist:{jti}",
            int(token_expires.total_seconds()),
            'true'
        )
        
        if user:
            current_app.logger.info(f"User logged out and token blacklisted: {user.username}")
        
        return jsonify({
            'message': 'Successfully logged out'
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Logout error: {str(e)}")
        return jsonify({
            'error': 'Logout failed',
            'message': str(e)
        }), 500


# JWT error handlers
@auth_bp.app_errorhandler(401)
def handle_jwt_exceptions(error):
    """Handle JWT-related authentication errors."""
    return jsonify({
        'error': 'Authentication required',
        'message': 'Please provide a valid access token'
    }), 401