"""
Utility functions for Aletheia AI.
"""

import magic
from django.core.exceptions import ValidationError as DjangoValidationError
from core.exceptions import ValidationError, FileProcessingError


def validate_file_size(file, max_size_mb=50):
    """
    Validate that file size is within allowed limit.
    
    Args:
        file: UploadedFile object
        max_size_mb: Maximum size in megabytes
        
    Raises:
        ValidationError: If file is too large
    """
    max_size = max_size_mb * 1024 * 1024  # Convert to bytes
    if file.size > max_size:
        raise ValidationError(
            f"File size ({file.size / 1024 / 1024:.2f}MB) exceeds maximum allowed size ({max_size_mb}MB)"
        )


def validate_file_type(file, allowed_types=None):
    """
    Validate file type using python-magic.
    
    Args:
        file: UploadedFile object
        allowed_types: List of allowed MIME types
        
    Raises:
        ValidationError: If file type is not allowed
    """
    if allowed_types is None:
        allowed_types = ['application/pdf', 'application/msword', 
                        'application/vnd.openxmlformats-officedocument.wordprocessingml.document']
    
    # Read first 2048 bytes to determine file type
    file.seek(0)
    file_start = file.read(2048)
    file.seek(0)
    
    mime = magic.from_buffer(file_start, mime=True)
    
    if mime not in allowed_types:
        raise ValidationError(
            f"File type '{mime}' is not allowed. Allowed types: {', '.join(allowed_types)}"
        )


def validate_file_extension(filename, allowed_extensions=None):
    """
    Validate file extension.
    
    Args:
        filename: Name of the file
        allowed_extensions: Set of allowed extensions
        
    Raises:
        ValidationError: If extension is not allowed
    """
    if allowed_extensions is None:
        allowed_extensions = {'pdf', 'doc', 'docx'}
    
    extension = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
    
    if extension not in allowed_extensions:
        raise ValidationError(
            f"File extension '.{extension}' is not allowed. Allowed extensions: {', '.join(allowed_extensions)}"
        )


def sanitize_filename(filename):
    """
    Sanitize filename to prevent path traversal attacks.
    
    Args:
        filename: Original filename
        
    Returns:
        Sanitized filename
    """
    import os
    import re
    
    # Remove any directory path
    filename = os.path.basename(filename)
    
    # Remove any non-alphanumeric characters except dots, dashes, and underscores
    filename = re.sub(r'[^\w\s.-]', '', filename)
    
    # Replace spaces with underscores
    filename = filename.replace(' ', '_')
    
    # Limit filename length
    max_length = 255
    if len(filename) > max_length:
        name, ext = os.path.splitext(filename)
        filename = name[:max_length - len(ext)] + ext
    
    return filename


def get_file_hash(file):
    """
    Calculate SHA256 hash of file.
    
    Args:
        file: File-like object
        
    Returns:
        Hex digest of file hash
    """
    import hashlib
    
    file.seek(0)
    file_hash = hashlib.sha256()
    
    for chunk in iter(lambda: file.read(4096), b''):
        file_hash.update(chunk)
    
    file.seek(0)
    return file_hash.hexdigest()
