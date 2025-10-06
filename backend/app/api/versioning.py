"""
API version middleware.
Handles API versioning and deprecation warnings.
"""
from flask import request, g, jsonify
from functools import wraps
import logging

logger = logging.getLogger(__name__)

# Supported API versions
SUPPORTED_VERSIONS = ['v1']
DEFAULT_VERSION = 'v1'
DEPRECATED_VERSIONS = []

def get_api_version():
    """
    Extract API version from request.
    Checks in order:
    1. URL path (/api/v1/...)
    2. Accept header (application/vnd.aletheia.v1+json)
    3. Custom header (X-API-Version: v1)
    4. Query parameter (?version=v1)
    5. Default to v1
    """
    # Check URL path
    if request.path.startswith('/api/v'):
        parts = request.path.split('/')
        if len(parts) >= 3 and parts[2].startswith('v'):
            version = parts[2]
            if version in SUPPORTED_VERSIONS:
                return version
    
    # Check Accept header
    accept_header = request.headers.get('Accept', '')
    if 'application/vnd.aletheia.' in accept_header:
        # Parse version from: application/vnd.aletheia.v1+json
        try:
            version_part = accept_header.split('vnd.aletheia.')[1].split('+')[0]
            if version_part in SUPPORTED_VERSIONS:
                return version_part
        except (IndexError, AttributeError):
            pass
    
    # Check custom header
    api_version_header = request.headers.get('X-API-Version', '')
    if api_version_header in SUPPORTED_VERSIONS:
        return api_version_header
    
    # Check query parameter
    version_param = request.args.get('version', '')
    if version_param in SUPPORTED_VERSIONS:
        return version_param
    
    # Default version
    return DEFAULT_VERSION

def version_middleware(app):
    """
    Add API version to request context.
    """
    @app.before_request
    def add_api_version():
        g.api_version = get_api_version()
        
        # Log deprecation warning if using deprecated version
        if g.api_version in DEPRECATED_VERSIONS:
            logger.warning(
                f"Deprecated API version {g.api_version} used",
                extra={
                    'api_version': g.api_version,
                    'path': request.path,
                    'method': request.method
                }
            )
    
    @app.after_request
    def add_version_headers(response):
        """Add API version info to response headers."""
        if hasattr(g, 'api_version'):
            response.headers['X-API-Version'] = g.api_version
            
            # Add deprecation warning header if needed
            if g.api_version in DEPRECATED_VERSIONS:
                response.headers['X-API-Deprecated'] = 'true'
                response.headers['X-API-Sunset'] = 'Check documentation for sunset date'
        
        return response

def require_version(min_version=None, max_version=None):
    """
    Decorator to enforce API version requirements.
    
    Args:
        min_version: Minimum required API version
        max_version: Maximum allowed API version
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            current_version = getattr(g, 'api_version', DEFAULT_VERSION)
            
            # Extract version number for comparison
            current_num = int(current_version.replace('v', ''))
            
            if min_version:
                min_num = int(min_version.replace('v', ''))
                if current_num < min_num:
                    return jsonify({
                        'error': 'API version too old',
                        'message': f'This endpoint requires API version {min_version} or higher',
                        'current_version': current_version,
                        'min_version': min_version
                    }), 400
            
            if max_version:
                max_num = int(max_version.replace('v', ''))
                if current_num > max_num:
                    return jsonify({
                        'error': 'API version too new',
                        'message': f'This endpoint is not available in API version {current_version}',
                        'current_version': current_version,
                        'max_version': max_version
                    }), 400
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def deprecated_endpoint(sunset_date=None, alternative=None):
    """
    Decorator to mark an endpoint as deprecated.
    
    Args:
        sunset_date: Date when endpoint will be removed (ISO format)
        alternative: Alternative endpoint to use
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            logger.warning(
                f"Deprecated endpoint accessed: {request.path}",
                extra={
                    'path': request.path,
                    'method': request.method,
                    'sunset_date': sunset_date,
                    'alternative': alternative
                }
            )
            
            # Execute the function
            response = f(*args, **kwargs)
            
            # Add deprecation headers if response is a Flask response
            if hasattr(response, 'headers'):
                response.headers['X-Endpoint-Deprecated'] = 'true'
                if sunset_date:
                    response.headers['X-Endpoint-Sunset'] = sunset_date
                if alternative:
                    response.headers['X-Endpoint-Alternative'] = alternative
            
            return response
        return decorated_function
    return decorator
