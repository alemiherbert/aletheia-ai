"""
Rate limiting middleware for Aletheia AI API.
Prevents abuse and ensures fair resource allocation.
"""
import os
from functools import wraps
from flask import request, jsonify, g
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from ..exceptions import RateLimitExceeded


def get_user_identifier():
    """
    Get unique identifier for rate limiting.
    Uses user ID from g.current_user if available, otherwise IP address.
    
    Returns:
        Unique identifier string
    """
    # Check if user is authenticated (stored in Flask's g object)
    if hasattr(g, 'current_user') and g.current_user is not None:
        user_id = getattr(g.current_user, 'id', None)
        if user_id:
            return str(user_id)
    
    # Fallback to IP address
    return get_remote_address()


def rate_limit_exceeded_handler(e):
    """
    Custom handler for rate limit exceeded errors.
    
    Args:
        e: Rate limit exception
        
    Returns:
        JSON error response
    """
    return jsonify({
        'error': 'RateLimitExceeded',
        'message': 'API rate limit exceeded. Please try again later.',
        'retry_after': e.description if hasattr(e, 'description') else None
    }), 429


# Create limiter instance
limiter = Limiter(
    key_func=get_user_identifier,
    storage_uri=os.environ.get('REDIS_URL', 'redis://localhost:6379/0'),
    storage_options={"socket_connect_timeout": 30},
    strategy="fixed-window",
    default_limits=["200 per day", "50 per hour"],
    headers_enabled=True,
    swallow_errors=True,  # Don't crash if Redis is unavailable
)


# Custom rate limit decorators for different endpoint types
def rate_limit_api(limit: str = "20 per minute"):
    """
    Rate limiter for general API endpoints.
    
    Args:
        limit: Rate limit string (e.g., "20 per minute")
        
    Returns:
        Decorator function
    """
    def decorator(f):
        return limiter.limit(limit)(f)
    return decorator


def rate_limit_auth(limit: str = "10 per minute"):
    """
    Stricter rate limiter for authentication endpoints.
    
    Args:
        limit: Rate limit string
        
    Returns:
        Decorator function
    """
    def decorator(f):
        return limiter.limit(limit)(f)
    return decorator


def rate_limit_upload(limit: str = "5 per minute"):
    """
    Rate limiter for file upload endpoints.
    
    Args:
        limit: Rate limit string
        
    Returns:
        Decorator function
    """
    def decorator(f):
        return limiter.limit(limit)(f)
    return decorator


def rate_limit_analysis(limit: str = "10 per hour"):
    """
    Rate limiter for compute-intensive analysis endpoints.
    
    Args:
        limit: Rate limit string
        
    Returns:
        Decorator function
    """
    def decorator(f):
        return limiter.limit(limit)(f)
    return decorator


def init_rate_limiter(app):
    """
    Initialize rate limiter with Flask app.
    
    Args:
        app: Flask application instance
    """
    # Always init the limiter
    limiter.init_app(app)
    
    # Disable rate limiting in testing mode unless explicitly enabled
    if app.config.get('TESTING') and not app.config.get('RATE_LIMIT_ENABLED'):
        limiter.enabled = False
        app.logger.info("Rate limiter disabled for testing")
    else:
        # Register custom error handler
        @app.errorhandler(429)
        def handle_rate_limit_error(e):
            return rate_limit_exceeded_handler(e)
        
        app.logger.info("Rate limiter initialized successfully")
