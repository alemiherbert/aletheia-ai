"""
Tests for custom exception hierarchy.
"""
import pytest
from app.exceptions import (
    AletheiaError,
    ValidationError,
    FileValidationError,
    SchemaValidationError,
    AuthenticationError,
    AuthorizationError,
    TokenError,
    ResourceNotFoundError,
    ResourceConflictError,
    ServiceError,
    ExternalServiceError,
    AIServiceError,
    DatabaseError,
    ProcessingError,
    AnalysisError,
    PDFProcessingError,
    RateLimitExceeded,
    QuotaExceeded,
    CircuitBreakerOpen,
    ConfigurationError,
    TaskError,
    TaskNotFoundError
)


class TestBaseException:
    """Test base AletheiaError."""
    
    def test_base_error_creation(self):
        """Test creating base error."""
        error = AletheiaError("Test error", status_code=500)
        assert error.message == "Test error"
        assert error.status_code == 500
        assert error.payload == {}
    
    def test_base_error_with_payload(self):
        """Test error with additional payload."""
        payload = {'detail': 'Extra info'}
        error = AletheiaError("Test error", payload=payload)
        assert error.payload['detail'] == 'Extra info'
    
    def test_to_dict(self):
        """Test error serialization to dict."""
        error = AletheiaError("Test error", status_code=500)
        result = error.to_dict()
        assert result['error'] == 'AletheiaError'
        assert result['message'] == "Test error"


class TestValidationErrors:
    """Test validation error classes."""
    
    def test_validation_error(self):
        """Test ValidationError."""
        error = ValidationError("Invalid input", field="email")
        assert error.message == "Invalid input"
        assert error.status_code == 400
        assert error.field == "email"
        assert error.payload['field'] == "email"
    
    def test_file_validation_error(self):
        """Test FileValidationError."""
        error = FileValidationError("Invalid file", filename="test.txt")
        assert error.status_code == 400
        assert error.filename == "test.txt"
        assert error.payload['filename'] == "test.txt"
    
    def test_schema_validation_error(self):
        """Test SchemaValidationError."""
        error = SchemaValidationError("Schema mismatch")
        assert error.status_code == 400


class TestAuthErrors:
    """Test authentication and authorization errors."""
    
    def test_authentication_error(self):
        """Test AuthenticationError."""
        error = AuthenticationError()
        assert error.status_code == 401
        assert "Authentication required" in error.message
    
    def test_authorization_error(self):
        """Test AuthorizationError."""
        error = AuthorizationError()
        assert error.status_code == 403
        assert "Insufficient permissions" in error.message
    
    def test_token_error(self):
        """Test TokenError."""
        error = TokenError("Invalid token")
        assert error.status_code == 401
        assert "Invalid token" in error.message


class TestResourceErrors:
    """Test resource error classes."""
    
    def test_resource_not_found(self):
        """Test ResourceNotFoundError."""
        error = ResourceNotFoundError("User", "123")
        assert error.status_code == 404
        assert "User not found: 123" in error.message
        assert error.resource_type == "User"
        assert error.resource_id == "123"
    
    def test_resource_conflict(self):
        """Test ResourceConflictError."""
        error = ResourceConflictError("Email already exists", resource_type="User")
        assert error.status_code == 409
        assert error.resource_type == "User"


class TestServiceErrors:
    """Test service error classes."""
    
    def test_service_error(self):
        """Test ServiceError."""
        error = ServiceError("Service failed", service_name="TestService")
        assert error.status_code == 500
        assert error.service_name == "TestService"
        assert error.payload['service'] == "TestService"
    
    def test_external_service_error(self):
        """Test ExternalServiceError."""
        error = ExternalServiceError("API failed", service_name="GeminiAPI", status_code=503)
        assert error.status_code == 503
        assert error.service_name == "GeminiAPI"
    
    def test_ai_service_error(self):
        """Test AIServiceError."""
        details = {'error_code': 'RATE_LIMIT'}
        error = AIServiceError("Rate limit exceeded", error_details=details)
        assert error.status_code == 503
        assert error.service_name == "Gemini API"
        assert error.payload['details']['error_code'] == 'RATE_LIMIT'
    
    def test_database_error(self):
        """Test DatabaseError."""
        error = DatabaseError("Connection failed", operation="query")
        assert error.status_code == 500
        assert error.operation == "query"
        assert error.payload['operation'] == "query"


class TestProcessingErrors:
    """Test processing error classes."""
    
    def test_processing_error(self):
        """Test ProcessingError."""
        error = ProcessingError("Failed to process", document_id="123")
        assert error.status_code == 422
        assert error.document_id == "123"
        assert error.payload['document_id'] == "123"
    
    def test_analysis_error(self):
        """Test AnalysisError."""
        error = AnalysisError("Analysis failed")
        assert error.status_code == 422
    
    def test_pdf_processing_error(self):
        """Test PDFProcessingError."""
        error = PDFProcessingError("Cannot extract PDF")
        assert error.status_code == 422


class TestRateLimitErrors:
    """Test rate limit error classes."""
    
    def test_rate_limit_exceeded(self):
        """Test RateLimitExceeded."""
        error = RateLimitExceeded(retry_after=60)
        assert error.status_code == 429
        assert error.retry_after == 60
        assert error.payload['retry_after'] == 60
    
    def test_quota_exceeded(self):
        """Test QuotaExceeded."""
        error = QuotaExceeded()
        assert error.status_code == 429


class TestCircuitBreakerErrors:
    """Test circuit breaker errors."""
    
    def test_circuit_breaker_open(self):
        """Test CircuitBreakerOpen."""
        error = CircuitBreakerOpen("TestService")
        assert error.status_code == 503
        assert "TestService" in error.message
        assert error.service_name == "TestService"


class TestOtherErrors:
    """Test other error classes."""
    
    def test_configuration_error(self):
        """Test ConfigurationError."""
        error = ConfigurationError("Invalid config", config_key="DATABASE_URL")
        assert error.status_code == 500
        assert error.config_key == "DATABASE_URL"
        assert error.payload['config_key'] == "DATABASE_URL"
    
    def test_task_error(self):
        """Test TaskError."""
        error = TaskError("Task failed", task_id="abc123")
        assert error.status_code == 500
        assert error.task_id == "abc123"
        assert error.payload['task_id'] == "abc123"
    
    def test_task_not_found(self):
        """Test TaskNotFoundError."""
        error = TaskNotFoundError("task123")
        assert error.status_code == 404
        assert "task123" in error.message
        assert error.task_id == "task123"
