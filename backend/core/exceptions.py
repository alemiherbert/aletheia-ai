"""
Custom exception classes for Aletheia AI.
"""

from rest_framework.views import exception_handler
from rest_framework.exceptions import APIException
from rest_framework import status


class AletheiaError(APIException):
    """Base exception for Aletheia AI."""
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = 'An error occurred in the Aletheia AI system.'
    default_code = 'aletheia_error'


class ValidationError(AletheiaError):
    """Raised when data validation fails."""
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = 'Validation error.'
    default_code = 'validation_error'


class AuthenticationError(AletheiaError):
    """Raised when authentication fails."""
    status_code = status.HTTP_401_UNAUTHORIZED
    default_detail = 'Authentication failed.'
    default_code = 'authentication_error'


class PermissionError(AletheiaError):
    """Raised when user doesn't have permission."""
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = 'Permission denied.'
    default_code = 'permission_error'


class ResourceNotFoundError(AletheiaError):
    """Raised when a resource is not found."""
    status_code = status.HTTP_404_NOT_FOUND
    default_detail = 'Resource not found.'
    default_code = 'not_found'


class FileProcessingError(AletheiaError):
    """Raised when file processing fails."""
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    default_detail = 'File processing failed.'
    default_code = 'file_processing_error'


class AIServiceError(AletheiaError):
    """Raised when AI service encounters an error."""
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = 'AI service is temporarily unavailable.'
    default_code = 'ai_service_error'


class RateLimitError(AletheiaError):
    """Raised when rate limit is exceeded."""
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    default_detail = 'Rate limit exceeded.'
    default_code = 'rate_limit_error'


class DatabaseError(AletheiaError):
    """Raised when database operation fails."""
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = 'Database operation failed.'
    default_code = 'database_error'


class ConfigurationError(AletheiaError):
    """Raised when there's a configuration issue."""
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = 'System configuration error.'
    default_code = 'configuration_error'


def custom_exception_handler(exc, context):
    """
    Custom exception handler that formats all exceptions consistently.
    """
    # Call REST framework's default exception handler first
    response = exception_handler(exc, context)
    
    if response is not None:
        # Standardize error response format
        custom_response_data = {
            'error': {
                'code': getattr(exc, 'default_code', 'error'),
                'message': str(exc),
                'details': response.data if isinstance(response.data, dict) else {'detail': response.data}
            }
        }
        response.data = custom_response_data
    
    return response
