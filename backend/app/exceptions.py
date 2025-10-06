"""
Custom exception hierarchy for Aletheia AI application.
Provides structured error handling across all modules.
"""


class AletheiaError(Exception):
    """Base exception class for all Aletheia AI errors."""
    
    def __init__(self, message: str, status_code: int = 500, payload: dict = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.payload = payload or {}
    
    def to_dict(self):
        """Convert exception to dictionary for JSON response."""
        rv = dict(self.payload or {})
        rv['error'] = self.__class__.__name__
        rv['message'] = self.message
        return rv


# Validation Errors
class ValidationError(AletheiaError):
    """Raised when input validation fails."""
    
    def __init__(self, message: str, field: str = None, payload: dict = None):
        super().__init__(message, status_code=400, payload=payload)
        self.field = field
        if field:
            self.payload['field'] = field


class FileValidationError(ValidationError):
    """Raised when file validation fails."""
    
    def __init__(self, message: str, filename: str = None):
        super().__init__(message, field='file')
        self.filename = filename
        if filename:
            self.payload['filename'] = filename


class SchemaValidationError(ValidationError):
    """Raised when schema validation fails."""
    pass


# Authentication & Authorization Errors
class AuthenticationError(AletheiaError):
    """Raised when authentication fails."""
    
    def __init__(self, message: str = "Authentication required"):
        super().__init__(message, status_code=401)


class AuthorizationError(AletheiaError):
    """Raised when authorization fails."""
    
    def __init__(self, message: str = "Insufficient permissions"):
        super().__init__(message, status_code=403)


class TokenError(AuthenticationError):
    """Raised when JWT token is invalid or expired."""
    
    def __init__(self, message: str = "Invalid or expired token"):
        super().__init__(message)


# Resource Errors
class ResourceNotFoundError(AletheiaError):
    """Raised when a requested resource is not found."""
    
    def __init__(self, resource_type: str, resource_id: str = None):
        message = f"{resource_type} not found"
        if resource_id:
            message += f": {resource_id}"
        super().__init__(message, status_code=404)
        self.resource_type = resource_type
        self.resource_id = resource_id


class ResourceConflictError(AletheiaError):
    """Raised when a resource conflict occurs (e.g., duplicate)."""
    
    def __init__(self, message: str, resource_type: str = None):
        super().__init__(message, status_code=409)
        self.resource_type = resource_type


# Service Errors
class ServiceError(AletheiaError):
    """Base class for service-related errors."""
    
    def __init__(self, message: str, service_name: str = None):
        super().__init__(message, status_code=500)
        self.service_name = service_name
        if service_name:
            self.payload['service'] = service_name


class ExternalServiceError(ServiceError):
    """Raised when an external service call fails."""
    
    def __init__(self, message: str, service_name: str, status_code: int = 503):
        super().__init__(message, service_name)
        self.status_code = status_code


class AIServiceError(ExternalServiceError):
    """Raised when AI service (Gemini) encounters an error."""
    
    def __init__(self, message: str, error_details: dict = None):
        super().__init__(message, service_name='Gemini API', status_code=503)
        if error_details:
            self.payload['details'] = error_details


class DatabaseError(ServiceError):
    """Raised when database operations fail."""
    
    def __init__(self, message: str, operation: str = None):
        super().__init__(message, service_name='Database')
        self.operation = operation
        if operation:
            self.payload['operation'] = operation


# Processing Errors
class ProcessingError(AletheiaError):
    """Raised when document processing fails."""
    
    def __init__(self, message: str, document_id: str = None):
        super().__init__(message, status_code=422)
        self.document_id = document_id
        if document_id:
            self.payload['document_id'] = document_id


class AnalysisError(ProcessingError):
    """Raised when compliance analysis fails."""
    pass


class PDFProcessingError(ProcessingError):
    """Raised when PDF extraction/processing fails."""
    pass


# Rate Limiting & Throttling
class RateLimitExceeded(AletheiaError):
    """Raised when API rate limit is exceeded."""
    
    def __init__(self, message: str = "Rate limit exceeded", retry_after: int = None):
        super().__init__(message, status_code=429)
        self.retry_after = retry_after
        if retry_after:
            self.payload['retry_after'] = retry_after


class QuotaExceeded(AletheiaError):
    """Raised when API quota is exceeded."""
    
    def __init__(self, message: str = "API quota exceeded"):
        super().__init__(message, status_code=429)


# Circuit Breaker Errors
class CircuitBreakerOpen(ExternalServiceError):
    """Raised when circuit breaker is open for a service."""
    
    def __init__(self, service_name: str):
        message = f"Service temporarily unavailable: {service_name}"
        super().__init__(message, service_name, status_code=503)


# Configuration Errors
class ConfigurationError(AletheiaError):
    """Raised when application configuration is invalid."""
    
    def __init__(self, message: str, config_key: str = None):
        super().__init__(message, status_code=500)
        self.config_key = config_key
        if config_key:
            self.payload['config_key'] = config_key


# Task Errors
class TaskError(AletheiaError):
    """Raised when async task processing fails."""
    
    def __init__(self, message: str, task_id: str = None):
        super().__init__(message, status_code=500)
        self.task_id = task_id
        if task_id:
            self.payload['task_id'] = task_id


class TaskNotFoundError(TaskError):
    """Raised when a task is not found."""
    
    def __init__(self, task_id: str):
        super().__init__(f"Task not found: {task_id}", task_id=task_id)
        self.status_code = 404
