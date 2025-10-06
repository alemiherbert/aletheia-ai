"""
Input validation and sanitization utilities for Aletheia AI.
Provides comprehensive validation for API inputs, file uploads, and data integrity.
"""
import re
import os
from typing import Any, Dict, List, Optional, Union
from datetime import datetime
import mimetypes

from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename
import magic

from ..exceptions import (
    ValidationError,
    FileValidationError,
    SchemaValidationError
)


def validate_email(email: str) -> bool:
    """
    Validate email address format.
    
    Args:
        email (str): Email address to validate
        
    Returns:
        bool: True if email format is valid
    """
    if not email or not isinstance(email, str):
        return False
    
    email = email.strip()
    
    # Reject emails with consecutive dots
    if '..' in email:
        return False
    
    # Basic email regex pattern
    # Local part: alphanumeric, dots, underscores, percent, plus, hyphen (not starting/ending with dot)
    # Domain part: alphanumeric and hyphens (not starting/ending with hyphen), followed by TLD (2-63 chars per DNS spec)
    pattern = r'^[a-zA-Z0-9_%+-]([a-zA-Z0-9._%+-]*[a-zA-Z0-9_%+-])?@[a-zA-Z0-9]([a-zA-Z0-9-]*[a-zA-Z0-9])?(\.[a-zA-Z0-9]([a-zA-Z0-9-]*[a-zA-Z0-9])?)*\.[a-zA-Z]{2,63}$'
    return re.match(pattern, email) is not None


def validate_password(password: str) -> Dict[str, any]:
    """
    Validate password strength.
    Provides comprehensive validation feedback for all requirements.
    
    Args:
        password (str): Password to validate
        
    Returns:
        dict: Validation result with 'valid' boolean and 'errors' list
    """
    errors = []
    
    # Check if password is not a string or None
    if not isinstance(password, str):
        errors.append("Password is required")
        return {'valid': False, 'errors': errors}
    
    # For empty strings, add "required" message first, then check all requirements
    if len(password) == 0:
        errors.append("Password is required")
    
    # Password requirements (check each one, including for empty strings to provide full feedback)
    if len(password) < 8:
        errors.append("Password must be at least 8 characters")
    
    if not re.search(r'[A-Z]', password):
        errors.append("Password must contain at least one uppercase letter")
    
    if not re.search(r'[a-z]', password):
        errors.append("Password must contain at least one lowercase letter")
    
    if not re.search(r'\d', password):
        errors.append("Password must contain at least one number")
    
    if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        errors.append("Password must contain at least one special character")
    
    return {
        'valid': len(errors) == 0,
        'errors': errors
    }


def validate_project_code(project_code: str) -> bool:
    """
    Validate project code format.
    Project codes accept all-lowercase (auto-converted) or all-uppercase formats.
    Mixed case is rejected to avoid ambiguity.
    Accepts alphanumeric characters with hyphens/underscores, 3-50 chars.
    
    Args:
        project_code (str): Project code to validate
        
    Returns:
        bool: True if project code format is valid
    """
    if not project_code or not isinstance(project_code, str):
        return False
    
    project_code = project_code.strip()
    
    # Check for mixed case (both upper and lower) - this is invalid
    has_upper = any(c.isupper() for c in project_code)
    has_lower = any(c.islower() for c in project_code)
    if has_upper and has_lower:
        return False
    
    # Convert to uppercase for validation
    project_code = project_code.upper()
    
    # Project code must be alphanumeric with hyphens/underscores, 3-50 chars
    pattern = r'^[A-Z0-9_-]{3,50}$'
    return re.match(pattern, project_code) is not None


def validate_file_extension(filename: str, allowed_extensions: List[str]) -> bool:
    """
    Validate file extension against allowed extensions.
    
    Args:
        filename (str): Name of the file
        allowed_extensions (list): List of allowed file extensions
        
    Returns:
        bool: True if file extension is allowed
    """
    if not filename or '.' not in filename:
        return False
    
    extension = filename.rsplit('.', 1)[1].lower()
    return extension in [ext.lower() for ext in allowed_extensions]


def sanitize_filename(filename: str) -> str:
    """
    Sanitize filename by removing/replacing unsafe characters.
    Handles Windows reserved names and path traversal attacks.
    
    Args:
        filename (str): Original filename
        
    Returns:
        str: Sanitized filename
    """
    if not filename:
        return "unnamed_file"
    
    # Remove directory traversal patterns
    filename = re.sub(r'\.\./', '', filename)
    filename = re.sub(r'\.\.\\\\', '', filename)
    filename = re.sub(r'\.\.', '', filename)
    
    # Remove path separators and other unsafe characters
    filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
    filename = re.sub(r'[^\w\s.-]', '', filename)
    filename = filename.strip()
    
    # Ensure filename is not empty after sanitization
    if not filename:
        return "unnamed_file"
    
    # Check for Windows reserved names and prepend underscore if found
    # Reserved names: CON, PRN, AUX, NUL, COM1-9, LPT1-9
    windows_reserved = ['CON', 'PRN', 'AUX', 'NUL'] + \
                      [f'COM{i}' for i in range(1, 10)] + \
                      [f'LPT{i}' for i in range(1, 10)]
    
    # Split filename and extension
    name_parts = filename.rsplit('.', 1)
    base_name = name_parts[0].upper()
    
    # Check if base name (without extension) is a reserved word
    if base_name in windows_reserved:
        filename = '_' + filename
    
    # Limit filename length (255 is typical max, but leave room for directory paths)
    if len(filename) > 255:
        # Preserve extension if present
        if '.' in filename:
            name, ext = filename.rsplit('.', 1)
            filename = name[:250 - len(ext)] + '.' + ext
        else:
            filename = filename[:255]
    
    return filename


def validate_mineral_type(mineral_type: str) -> bool:
    """
    Validate mineral type against known mineral types.
    Supports single minerals and compound names (e.g., "iron ore", "copper-gold").
    
    Args:
        mineral_type (str): Mineral type to validate
        
    Returns:
        bool: True if mineral type is valid
    """
    if not mineral_type or not isinstance(mineral_type, str):
        return False  # Require valid mineral type
    
    # Normalize: lowercase, strip whitespace
    normalized = mineral_type.lower().strip()
    
    # Check if empty after normalization or too long
    if not normalized or len(normalized) > 100:
        return False
    
    # Check if it's just numbers (invalid)
    if normalized.isdigit():
        return False
    
    # Common mineral types and terms in African mining
    valid_minerals = {
        'gold', 'copper', 'diamond', 'platinum', 'palladium', 'iron', 'coal',
        'uranium', 'zinc', 'lead', 'nickel', 'chromium', 'manganese', 'bauxite',
        'phosphate', 'tin', 'tantalum', 'cobalt', 'rare_earth', 'lithium',
        'graphite', 'vanadium', 'titanium', 'silver', 'aluminum', 'ore', 'base',
        'metals', 'precious'
    }
    
    # For compound names (e.g., "iron ore", "copper-gold"), check if all parts are valid
    # Split by spaces and hyphens
    parts = re.split(r'[\s-]+', normalized)
    return all(part in valid_minerals for part in parts if part)


def validate_parc_section(section: str) -> bool:
    """
    Validate PARC section reference format.
    Supports numeric sections (e.g., "2.1", "2.4.5") and named sections
    (e.g., "Appendix A", "Table 1", "Figure 2.1").
    
    Args:
        section (str): PARC section reference
        
    Returns:
        bool: True if section format is valid
    """
    if not section or not isinstance(section, str):
        return False
    
    section = section.strip()
    
    if not section or len(section) > 100:
        return False
    
    # Numeric section format: number.number or number.number.number (e.g., "2.1", "2.3.4")
    # Limit to maximum 4 levels (e.g., "1.2.3.4" is max)
    numeric_pattern = r'^\d+(\.\d+){0,3}$'
    if re.match(numeric_pattern, section):
        return True
    
    # Named section format: "Appendix X", "Table X", "Figure X.Y", etc.
    # Allowed prefixes for named sections
    valid_prefixes = ['appendix', 'table', 'figure', 'section', 'chapter', 'annex']
    
    # Check if section starts with a valid prefix (case-insensitive)
    section_lower = section.lower()
    for prefix in valid_prefixes:
        if section_lower.startswith(prefix):
            # Check if there's a valid identifier after the prefix
            remainder = section[len(prefix):].strip()
            # Must have some identifier (letters, numbers, or dots)
            if remainder and re.match(r'^[A-Za-z0-9.\s-]+$', remainder):
                return True
    
    return False


# Enhanced validation classes for comprehensive input validation
class InputValidator:
    """Comprehensive input validation and sanitization."""
    
    # Validation patterns
    EMAIL_PATTERN = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
    USERNAME_PATTERN = re.compile(r'^[a-zA-Z0-9_-]{3,50}$')
    UUID_PATTERN = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$', re.IGNORECASE)
    SAFE_STRING_PATTERN = re.compile(r'^[a-zA-Z0-9\s\-_.,()]+$')
    
    # Dangerous patterns to block
    SQL_INJECTION_PATTERNS = [
        r"(\bSELECT\b|\bINSERT\b|\bUPDATE\b|\bDELETE\b|\bDROP\b|\bUNION\b)",
        r"(--|;|\/\*|\*\/)",
        r"(\bOR\b|\bAND\b)\s+\d+\s*=\s*\d+",
    ]
    
    XSS_PATTERNS = [
        r"<script[^>]*>.*?</script>",
        r"javascript:",
        r"on\w+\s*=",
        r"<iframe",
    ]
    
    @staticmethod
    def validate_email_strict(email: str) -> str:
        """Validate and sanitize email address with exceptions."""
        if not email or not isinstance(email, str):
            raise ValidationError("Email is required", field="email")
        
        email = email.strip().lower()
        
        if len(email) > 255:
            raise ValidationError("Email is too long", field="email")
        
        if not InputValidator.EMAIL_PATTERN.match(email):
            raise ValidationError("Invalid email format", field="email")
        
        return email
    
    @staticmethod
    def validate_string_strict(value: str, field_name: str, min_length: int = 0, 
                              max_length: int = 1000, required: bool = True,
                              pattern: Optional[re.Pattern] = None, 
                              allow_special: bool = False) -> Optional[str]:
        """Validate and sanitize string input with detailed checks."""
        if value is None or value == "":
            if required:
                raise ValidationError(f"{field_name} is required", field=field_name)
            return None
        
        if not isinstance(value, str):
            raise ValidationError(f"{field_name} must be a string", field=field_name)
        
        value = value.strip()
        
        if len(value) < min_length:
            raise ValidationError(
                f"{field_name} must be at least {min_length} characters",
                field=field_name
            )
        
        if len(value) > max_length:
            raise ValidationError(
                f"{field_name} must not exceed {max_length} characters",
                field=field_name
            )
        
        # Check for malicious patterns
        InputValidator.check_sql_injection(value, field_name)
        InputValidator.check_xss(value, field_name)
        
        # Check pattern if provided
        if pattern and not pattern.match(value):
            raise ValidationError(f"{field_name} has invalid format", field=field_name)
        
        # Check for safe characters if not allowing special chars
        if not allow_special and not InputValidator.SAFE_STRING_PATTERN.match(value):
            raise ValidationError(
                f"{field_name} contains invalid characters",
                field=field_name
            )
        
        return value
    
    @staticmethod
    def validate_integer_strict(value: Any, field_name: str, min_value: Optional[int] = None,
                               max_value: Optional[int] = None, required: bool = True) -> Optional[int]:
        """Validate integer input with range checks."""
        if value is None:
            if required:
                raise ValidationError(f"{field_name} is required", field=field_name)
            return None
        
        try:
            value = int(value)
        except (ValueError, TypeError):
            raise ValidationError(f"{field_name} must be an integer", field=field_name)
        
        if min_value is not None and value < min_value:
            raise ValidationError(
                f"{field_name} must be at least {min_value}",
                field=field_name
            )
        
        if max_value is not None and value > max_value:
            raise ValidationError(
                f"{field_name} must not exceed {max_value}",
                field=field_name
            )
        
        return value
    
    @staticmethod
    def check_sql_injection(value: str, field_name: str) -> None:
        """Check for potential SQL injection patterns."""
        for pattern in InputValidator.SQL_INJECTION_PATTERNS:
            if re.search(pattern, value, re.IGNORECASE):
                raise ValidationError(
                    f"{field_name} contains potentially malicious content",
                    field=field_name
                )
    
    @staticmethod
    def check_xss(value: str, field_name: str) -> None:
        """Check for potential XSS patterns."""
        for pattern in InputValidator.XSS_PATTERNS:
            if re.search(pattern, value, re.IGNORECASE):
                raise ValidationError(
                    f"{field_name} contains potentially malicious content",
                    field=field_name
                )


class FileValidator:
    """File upload validation and security checks."""
    
    # Allowed MIME types
    ALLOWED_MIME_TYPES = {
        'application/pdf',
        'application/msword',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    }
    
    # Allowed extensions
    ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx'}
    
    # Max file sizes (in bytes)
    MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB
    
    @staticmethod
    def validate_file(file: FileStorage, max_size: int = MAX_FILE_SIZE) -> Dict[str, Any]:
        """Comprehensive file validation with security checks."""
        if not file:
            raise FileValidationError("No file provided")
        
        if not file.filename:
            raise FileValidationError("File has no name")
        
        # Secure the filename
        filename = secure_filename(file.filename)
        if not filename:
            raise FileValidationError("Invalid filename")
        
        # Check extension
        if '.' not in filename:
            raise FileValidationError("File must have an extension", filename)
        
        extension = filename.rsplit('.', 1)[1].lower()
        if extension not in FileValidator.ALLOWED_EXTENSIONS:
            raise FileValidationError(
                f"File type not allowed. Allowed types: {', '.join(FileValidator.ALLOWED_EXTENSIONS)}",
                filename
            )
        
        # Check file size
        file.seek(0, os.SEEK_END)
        file_size = file.tell()
        file.seek(0)
        
        if file_size == 0:
            raise FileValidationError("File is empty", filename)
        
        if file_size > max_size:
            raise FileValidationError(
                f"File too large. Maximum size: {max_size / (1024*1024):.1f} MB",
                filename
            )
        
        # Check MIME type using python-magic
        try:
            file_content = file.read(2048)  # Read first 2KB for type detection
            file.seek(0)
            
            mime = magic.from_buffer(file_content, mime=True)
            
            if mime not in FileValidator.ALLOWED_MIME_TYPES:
                raise FileValidationError(
                    f"Invalid file type. Detected: {mime}",
                    filename
                )
        except FileValidationError:
            raise
        except Exception as e:
            raise FileValidationError(f"Could not verify file type: {str(e)}", filename)
        
        return {
            'filename': filename,
            'extension': extension,
            'mime_type': mime,
            'size': file_size
        }