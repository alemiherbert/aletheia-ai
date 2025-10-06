"""
Standardized error response utilities for Aletheia AI.
Provides consistent error formatting across all API endpoints.
"""
from flask import jsonify, g
from datetime import datetime, timezone
import uuid


def create_error_response(error_code, message, status_code, details=None, correlation_id=None):
    """
    Create a standardized error response.
    
    Args:
        error_code: Machine-readable error code (e.g., 'VALIDATION_ERROR', 'NOT_FOUND')
        message: Human-readable error message
        status_code: HTTP status code
        details: Optional additional details (dict)
        correlation_id: Optional correlation ID for tracing
        
    Returns:
        tuple: (Flask response, status code)
        
    Example:
        return create_error_response(
            'VALIDATION_ERROR',
            'Invalid email format',
            400,
            details={'field': 'email', 'value': 'invalid-email'}
        )
    """
    # Get or generate correlation ID
    if correlation_id is None:
        correlation_id = g.get('correlation_id', str(uuid.uuid4()))
    
    # Build standardized error response
    response = {
        'error': {
            'code': error_code,
            'message': message,
            'status': status_code,
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'correlation_id': correlation_id
        }
    }
    
    # Add optional details
    if details:
        response['error']['details'] = details
    
    return jsonify(response), status_code


def validation_error(message, field=None, value=None):
    """
    Create a validation error response (400).
    
    Args:
        message: Error message
        field: Field name that failed validation
        value: Invalid value (optional, be careful with sensitive data)
        
    Returns:
        tuple: (Flask response, 400)
    """
    details = {}
    if field:
        details['field'] = field
    if value is not None:
        details['value'] = value
    
    return create_error_response(
        'VALIDATION_ERROR',
        message,
        400,
        details=details if details else None
    )


def not_found_error(resource_type, resource_id=None):
    """
    Create a not found error response (404).
    
    Args:
        resource_type: Type of resource (e.g., 'project', 'report', 'user')
        resource_id: Optional resource ID
        
    Returns:
        tuple: (Flask response, 404)
    """
    message = f"{resource_type.capitalize()} not found"
    details = {'resource_type': resource_type}
    if resource_id:
        details['resource_id'] = resource_id
    
    return create_error_response(
        'NOT_FOUND',
        message,
        404,
        details=details
    )


def unauthorized_error(message="Authentication required"):
    """
    Create an unauthorized error response (401).
    
    Args:
        message: Error message
        
    Returns:
        tuple: (Flask response, 401)
    """
    return create_error_response(
        'UNAUTHORIZED',
        message,
        401
    )


def forbidden_error(message="Insufficient permissions"):
    """
    Create a forbidden error response (403).
    
    Args:
        message: Error message
        
    Returns:
        tuple: (Flask response, 403)
    """
    return create_error_response(
        'FORBIDDEN',
        message,
        403
    )


def conflict_error(message, resource_type=None):
    """
    Create a conflict error response (409).
    
    Args:
        message: Error message
        resource_type: Type of resource in conflict
        
    Returns:
        tuple: (Flask response, 409)
    """
    details = {}
    if resource_type:
        details['resource_type'] = resource_type
    
    return create_error_response(
        'CONFLICT',
        message,
        409,
        details=details if details else None
    )


def rate_limit_error(retry_after=None):
    """
    Create a rate limit error response (429).
    
    Args:
        retry_after: Seconds until retry is allowed
        
    Returns:
        tuple: (Flask response, 429)
    """
    details = {}
    if retry_after:
        details['retry_after_seconds'] = retry_after
    
    return create_error_response(
        'RATE_LIMIT_EXCEEDED',
        'Too many requests. Please try again later.',
        429,
        details=details if details else None
    )


def internal_error(message="An unexpected error occurred"):
    """
    Create an internal server error response (500).
    
    Args:
        message: Error message (keep generic for security)
        
    Returns:
        tuple: (Flask response, 500)
    """
    return create_error_response(
        'INTERNAL_SERVER_ERROR',
        message,
        500
    )


def service_unavailable_error(service_name=None):
    """
    Create a service unavailable error response (503).
    
    Args:
        service_name: Name of the unavailable service
        
    Returns:
        tuple: (Flask response, 503)
    """
    message = "Service temporarily unavailable"
    details = {}
    if service_name:
        message = f"{service_name} is temporarily unavailable"
        details['service'] = service_name
    
    return create_error_response(
        'SERVICE_UNAVAILABLE',
        message,
        503,
        details=details if details else None
    )


def bad_request_error(message, field=None):
    """
    Create a bad request error response (400).
    
    Args:
        message: Error message
        field: Optional field name
        
    Returns:
        tuple: (Flask response, 400)
    """
    details = {}
    if field:
        details['field'] = field
    
    return create_error_response(
        'BAD_REQUEST',
        message,
        400,
        details=details if details else None
    )


# Error code constants for consistency
class ErrorCode:
    """Standard error codes."""
    VALIDATION_ERROR = 'VALIDATION_ERROR'
    NOT_FOUND = 'NOT_FOUND'
    UNAUTHORIZED = 'UNAUTHORIZED'
    FORBIDDEN = 'FORBIDDEN'
    CONFLICT = 'CONFLICT'
    RATE_LIMIT_EXCEEDED = 'RATE_LIMIT_EXCEEDED'
    INTERNAL_SERVER_ERROR = 'INTERNAL_SERVER_ERROR'
    SERVICE_UNAVAILABLE = 'SERVICE_UNAVAILABLE'
    BAD_REQUEST = 'BAD_REQUEST'
    PAYLOAD_TOO_LARGE = 'PAYLOAD_TOO_LARGE'
    INVALID_JSON = 'INVALID_JSON'
    JSON_TOO_DEEP = 'JSON_TOO_DEEP'
    DATABASE_ERROR = 'DATABASE_ERROR'
    FILE_UPLOAD_ERROR = 'FILE_UPLOAD_ERROR'
    PROCESSING_ERROR = 'PROCESSING_ERROR'
