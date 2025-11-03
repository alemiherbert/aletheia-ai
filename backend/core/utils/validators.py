"""
Validation utilities for the Aletheia AI application.
"""
import re
from typing import Dict, List
from django.core.exceptions import ValidationError
from django.core.validators import EmailValidator


def validate_email(email: str) -> bool:
    """
    Validate email address format.
    
    Args:
        email: Email address to validate
        
    Returns:
        bool: True if valid, False otherwise
    """
    validator = EmailValidator()
    try:
        validator(email)
        return True
    except ValidationError:
        return False


def validate_password(password: str) -> Dict[str, any]:
    """
    Validate password strength and return detailed feedback.
    
    Requirements:
    - At least 8 characters long
    - Contains at least one uppercase letter
    - Contains at least one lowercase letter
    - Contains at least one digit
    - Contains at least one special character
    
    Args:
        password: Password to validate
        
    Returns:
        dict: {
            'valid': bool,
            'errors': list of error messages,
            'strength': int (0-5)
        }
    """
    errors = []
    strength = 0
    
    if len(password) < 8:
        errors.append('Password must be at least 8 characters long')
    else:
        strength += 1
    
    if not re.search(r'[A-Z]', password):
        errors.append('Password must contain at least one uppercase letter')
    else:
        strength += 1
    
    if not re.search(r'[a-z]', password):
        errors.append('Password must contain at least one lowercase letter')
    else:
        strength += 1
    
    if not re.search(r'\d', password):
        errors.append('Password must contain at least one digit')
    else:
        strength += 1
    
    if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        errors.append('Password must contain at least one special character')
    else:
        strength += 1
    
    # Check for common weak passwords
    common_passwords = ['password', '12345678', 'qwerty', 'admin']
    if password.lower() in common_passwords:
        errors.append('Password is too common')
        strength = min(strength, 2)
    
    return {
        'valid': len(errors) == 0,
        'errors': errors,
        'strength': strength
    }


def validate_project_code(code: str) -> bool:
    """
    Validate project code format.
    
    Project codes must:
    - Be 3-50 characters long
    - Contain only uppercase letters, numbers, and hyphens
    - Start with a letter
    
    Args:
        code: Project code to validate
        
    Returns:
        bool: True if valid
        
    Raises:
        ValidationError: If code is invalid
    """
    if not code or len(code) < 3 or len(code) > 50:
        raise ValidationError('Project code must be 3-50 characters long')
    
    if not re.match(r'^[A-Z][A-Z0-9-]*$', code):
        raise ValidationError(
            'Project code must start with a letter and contain only '
            'uppercase letters, numbers, and hyphens'
        )
    
    return True


def validate_mineral_type(mineral_type: str) -> bool:
    """
    Validate mineral type against known types.
    
    Args:
        mineral_type: Mineral type to validate
        
    Returns:
        bool: True if valid
    """
    # Common mineral types - can be expanded
    known_types = [
        'gold', 'silver', 'copper', 'diamond', 'platinum', 'iron',
        'coal', 'uranium', 'lithium', 'cobalt', 'nickel', 'zinc',
        'lead', 'tin', 'aluminum', 'bauxite', 'chromium', 'manganese',
        'molybdenum', 'tungsten', 'rare earth elements'
    ]
    
    return mineral_type.lower() in known_types


def validate_file_extension(filename: str, allowed_extensions: List[str] = None) -> bool:
    """
    Validate file extension.
    
    Args:
        filename: Filename to validate
        allowed_extensions: List of allowed extensions (without dot)
        
    Returns:
        bool: True if valid
        
    Raises:
        ValidationError: If extension is not allowed
    """
    if allowed_extensions is None:
        allowed_extensions = ['pdf', 'doc', 'docx']
    
    if '.' not in filename:
        raise ValidationError('File must have an extension')
    
    ext = filename.rsplit('.', 1)[1].lower()
    
    if ext not in allowed_extensions:
        raise ValidationError(
            f'File type .{ext} is not allowed. '
            f'Allowed types: {", ".join(allowed_extensions)}'
        )
    
    return True


def sanitize_filename(filename: str) -> str:
    """
    Sanitize filename to prevent directory traversal and other attacks.
    
    Args:
        filename: Original filename
        
    Returns:
        str: Sanitized filename
    """
    # Remove directory separators
    filename = filename.replace('/', '_').replace('\\', '_')
    
    # Remove null bytes
    filename = filename.replace('\x00', '')
    
    # Remove leading dots
    while filename.startswith('.'):
        filename = filename[1:]
    
    # Keep only safe characters
    filename = re.sub(r'[^a-zA-Z0-9._-]', '_', filename)
    
    # Limit length
    if len(filename) > 255:
        name, ext = filename.rsplit('.', 1) if '.' in filename else (filename, '')
        max_name_len = 255 - len(ext) - 1
        filename = f"{name[:max_name_len]}.{ext}" if ext else name[:255]
    
    return filename


def validate_parc_version(version: str) -> bool:
    """
    Validate PARC standard version.
    
    Args:
        version: PARC version to validate (e.g., "2023", "2022")
        
    Returns:
        bool: True if valid
        
    Raises:
        ValidationError: If version is invalid
    """
    # PARC versions are typically year-based
    if not re.match(r'^20\d{2}$', version):
        raise ValidationError('PARC version must be a valid year (e.g., 2023)')
    
    year = int(version)
    if year < 2020 or year > 2030:
        raise ValidationError('PARC version year must be between 2020 and 2030')
    
    return True


def validate_rule_id(rule_id: str) -> bool:
    """
    Validate PARC rule ID format.
    
    Rule IDs should follow the format: PARC-CATEGORY-NNN
    Example: PARC-COMP-001, PARC-ENV-042
    
    Args:
        rule_id: Rule ID to validate
        
    Returns:
        bool: True if valid
        
    Raises:
        ValidationError: If rule ID format is invalid
    """
    pattern = r'^PARC-[A-Z]{2,6}-\d{3}$'
    
    if not re.match(pattern, rule_id):
        raise ValidationError(
            'Rule ID must follow the format PARC-CATEGORY-NNN '
            '(e.g., PARC-COMP-001)'
        )
    
    return True
