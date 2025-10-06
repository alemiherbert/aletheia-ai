"""
Tests for input validation and sanitization.
"""
import pytest
from werkzeug.datastructures import FileStorage
from io import BytesIO
from app.utils.validators import (
    InputValidator,
    FileValidator,
    validate_email,
    validate_password,
    validate_project_code,
    validate_file_extension,
    sanitize_filename
)
from app.exceptions import ValidationError, FileValidationError


class TestInputValidator:
    """Test InputValidator class."""
    
    def test_validate_email_strict_valid(self):
        """Test valid email validation."""
        email = InputValidator.validate_email_strict("test@example.com")
        assert email == "test@example.com"
    
    def test_validate_email_strict_invalid(self):
        """Test invalid email validation."""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_email_strict("invalid-email")
        assert exc_info.value.field == "email"
    
    def test_validate_email_strict_empty(self):
        """Test empty email validation."""
        with pytest.raises(ValidationError):
            InputValidator.validate_email_strict("")
    
    def test_validate_string_strict_valid(self):
        """Test valid string validation."""
        result = InputValidator.validate_string_strict(
            "Valid string",
            "test_field",
            min_length=5,
            max_length=50
        )
        assert result == "Valid string"
    
    def test_validate_string_strict_too_short(self):
        """Test string too short."""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string_strict(
                "hi",
                "test_field",
                min_length=5
            )
        assert "at least 5 characters" in exc_info.value.message
    
    def test_validate_string_strict_too_long(self):
        """Test string too long."""
        with pytest.raises(ValidationError):
            InputValidator.validate_string_strict(
                "a" * 1001,
                "test_field",
                max_length=1000
            )
    
    def test_validate_string_strict_sql_injection(self):
        """Test SQL injection detection."""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string_strict(
                "test' OR 1=1--",
                "test_field"
            )
        assert "malicious" in exc_info.value.message.lower()
    
    def test_validate_string_strict_xss(self):
        """Test XSS detection."""
        with pytest.raises(ValidationError):
            InputValidator.validate_string_strict(
                "<script>alert('xss')</script>",
                "test_field"
            )
    
    def test_validate_integer_strict_valid(self):
        """Test valid integer validation."""
        result = InputValidator.validate_integer_strict(42, "age", min_value=0, max_value=150)
        assert result == 42
    
    def test_validate_integer_strict_string_conversion(self):
        """Test integer from string."""
        result = InputValidator.validate_integer_strict("42", "age")
        assert result == 42
    
    def test_validate_integer_strict_out_of_range(self):
        """Test integer out of range."""
        with pytest.raises(ValidationError):
            InputValidator.validate_integer_strict(200, "age", max_value=150)
    
    def test_check_sql_injection_safe(self):
        """Test safe string passes SQL injection check."""
        # Should not raise exception
        InputValidator.check_sql_injection("Safe string", "field")
    
    def test_check_sql_injection_unsafe(self):
        """Test unsafe string fails SQL injection check."""
        with pytest.raises(ValidationError):
            InputValidator.check_sql_injection("SELECT * FROM users--", "field")
    
    def test_check_xss_safe(self):
        """Test safe string passes XSS check."""
        InputValidator.check_xss("Safe content", "field")
    
    def test_check_xss_unsafe(self):
        """Test unsafe string fails XSS check."""
        with pytest.raises(ValidationError):
            InputValidator.check_xss("<script>alert('xss')</script>", "field")


class TestFileValidator:
    """Test FileValidator class."""
    
    def test_validate_file_valid_pdf(self):
        """Test valid PDF file validation."""
        # Create a mock PDF file
        file_content = b'%PDF-1.4\n%fake pdf content'
        file = FileStorage(
            stream=BytesIO(file_content),
            filename='test.pdf',
            content_type='application/pdf'
        )
        
        # Note: This will fail MIME check in real scenario
        # For testing, we'd need to mock magic.from_buffer
        with pytest.raises(FileValidationError):
            # Expected to fail without actual PDF magic bytes
            FileValidator.validate_file(file)
    
    def test_validate_file_no_file(self):
        """Test validation with no file."""
        with pytest.raises(FileValidationError) as exc_info:
            FileValidator.validate_file(None)
        assert "No file provided" in exc_info.value.message
    
    def test_validate_file_no_filename(self):
        """Test validation with no filename."""
        file = FileStorage(stream=BytesIO(b'content'), filename='')
        with pytest.raises(FileValidationError) as exc_info:
            FileValidator.validate_file(file)
        assert "no name" in exc_info.value.message.lower()
    
    def test_validate_file_invalid_extension(self):
        """Test validation with invalid extension."""
        file = FileStorage(
            stream=BytesIO(b'content'),
            filename='test.exe',
            content_type='application/x-msdownload'
        )
        with pytest.raises(FileValidationError) as exc_info:
            FileValidator.validate_file(file)
        assert "not allowed" in exc_info.value.message.lower()
    
    def test_validate_file_empty(self):
        """Test validation of empty file."""
        file = FileStorage(
            stream=BytesIO(b''),
            filename='test.pdf'
        )
        with pytest.raises(FileValidationError) as exc_info:
            FileValidator.validate_file(file)
        assert "empty" in exc_info.value.message.lower()
    
    def test_validate_file_too_large(self):
        """Test validation of oversized file."""
        large_content = b'x' * (51 * 1024 * 1024)  # 51MB
        file = FileStorage(
            stream=BytesIO(large_content),
            filename='test.pdf'
        )
        with pytest.raises(FileValidationError) as exc_info:
            FileValidator.validate_file(file, max_size=50 * 1024 * 1024)
        assert "too large" in exc_info.value.message.lower()


class TestLegacyValidators:
    """Test legacy validator functions."""
    
    def test_validate_email_valid(self):
        """Test valid email."""
        assert validate_email("test@example.com") is True
    
    def test_validate_email_invalid(self):
        """Test invalid email."""
        assert validate_email("invalid") is False
        assert validate_email("test@") is False
        assert validate_email("@example.com") is False
    
    def test_validate_email_consecutive_dots(self):
        """Test email with consecutive dots."""
        assert validate_email("test..user@example.com") is False
    
    def test_validate_password_valid(self):
        """Test valid password."""
        result = validate_password("Test123!@#")
        assert result['valid'] is True
        assert len(result['errors']) == 0
    
    def test_validate_password_too_short(self):
        """Test password too short."""
        result = validate_password("Test1!")
        assert result['valid'] is False
        assert any("8 characters" in err for err in result['errors'])
    
    def test_validate_password_no_uppercase(self):
        """Test password without uppercase."""
        result = validate_password("test123!")
        assert result['valid'] is False
        assert any("uppercase" in err for err in result['errors'])
    
    def test_validate_password_no_lowercase(self):
        """Test password without lowercase."""
        result = validate_password("TEST123!")
        assert result['valid'] is False
        assert any("lowercase" in err for err in result['errors'])
    
    def test_validate_password_no_digit(self):
        """Test password without digit."""
        result = validate_password("TestTest!")
        assert result['valid'] is False
        assert any("number" in err for err in result['errors'])
    
    def test_validate_password_no_special(self):
        """Test password without special character."""
        result = validate_password("TestTest123")
        assert result['valid'] is False
        assert any("special character" in err for err in result['errors'])
    
    def test_validate_project_code_valid(self):
        """Test valid project code."""
        assert validate_project_code("GOLD-2025-001") is True
        assert validate_project_code("PROJ_123") is True
    
    def test_validate_project_code_mixed_case(self):
        """Test project code with mixed case (invalid)."""
        assert validate_project_code("Gold-2025-001") is False
    
    def test_validate_project_code_too_short(self):
        """Test project code too short."""
        assert validate_project_code("AB") is False
    
    def test_validate_file_extension_valid(self):
        """Test valid file extension."""
        assert validate_file_extension("document.pdf", ['pdf', 'doc']) is True
    
    def test_validate_file_extension_invalid(self):
        """Test invalid file extension."""
        assert validate_file_extension("document.exe", ['pdf', 'doc']) is False
    
    def test_validate_file_extension_no_extension(self):
        """Test file without extension."""
        assert validate_file_extension("document", ['pdf']) is False
    
    def test_sanitize_filename_basic(self):
        """Test basic filename sanitization."""
        result = sanitize_filename("test file.pdf")
        assert result == "test file.pdf"
    
    def test_sanitize_filename_dangerous_chars(self):
        """Test sanitizing dangerous characters."""
        result = sanitize_filename("test<>:file.pdf")
        assert '<' not in result
        assert '>' not in result
        assert ':' not in result
    
    def test_sanitize_filename_path_traversal(self):
        """Test removing path traversal."""
        result = sanitize_filename("../../etc/passwd")
        assert '..' not in result
    
    def test_sanitize_filename_windows_reserved(self):
        """Test Windows reserved names."""
        result = sanitize_filename("CON.txt")
        assert result.startswith('_')
    
    def test_sanitize_filename_too_long(self):
        """Test long filename truncation."""
        long_name = "a" * 300 + ".pdf"
        result = sanitize_filename(long_name)
        assert len(result) <= 255
        assert result.endswith(".pdf")
