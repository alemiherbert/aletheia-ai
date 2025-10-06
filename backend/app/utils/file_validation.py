"""
Secure file upload validation utilities.
Provides comprehensive validation for uploaded files including:
- File size limits
- Magic byte verification (real file type)
- Extension whitelisting
- Content sanitization
"""
import magic
import os
from werkzeug.datastructures import FileStorage
from typing import Tuple, Optional


class FileValidationError(Exception):
    """Custom exception for file validation errors."""
    pass


# Allowed MIME types mapped to their allowed extensions
ALLOWED_MIME_TYPES = {
    'application/pdf': ['.pdf'],
    'application/msword': ['.doc'],
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx'],
}

# Maximum file size in bytes (50MB)
MAX_FILE_SIZE = 50 * 1024 * 1024


def validate_file_upload(
    file: FileStorage, 
    max_size: int = MAX_FILE_SIZE,
    allowed_extensions: Optional[set] = None
) -> Tuple[bool, Optional[str], Optional[dict]]:
    """
    Comprehensively validate an uploaded file.
    
    Args:
        file: Flask FileStorage object
        max_size: Maximum allowed file size in bytes
        allowed_extensions: Set of allowed extensions (e.g., {'.pdf', '.doc'})
    
    Returns:
        Tuple of (is_valid, error_message, file_info)
        - is_valid: Boolean indicating if file is valid
        - error_message: Error message if validation failed, None otherwise
        - file_info: Dictionary with file metadata if valid
    
    Raises:
        FileValidationError: If validation fails with detailed error
    """
    if allowed_extensions is None:
        allowed_extensions = {'.pdf', '.doc', '.docx'}
    
    # 1. Check if file exists
    if not file or not file.filename:
        raise FileValidationError("No file provided")
    
    # 2. Check filename is not empty or malicious
    filename = file.filename.strip()
    if not filename or filename == '':
        raise FileValidationError("Invalid filename")
    
    # Check for path traversal attempts
    if '..' in filename or '/' in filename or '\\' in filename:
        raise FileValidationError("Invalid filename: path traversal detected")
    
    # 3. Check file extension
    file_ext = os.path.splitext(filename)[1].lower()
    if file_ext not in allowed_extensions:
        raise FileValidationError(
            f"File extension '{file_ext}' not allowed. "
            f"Allowed extensions: {', '.join(allowed_extensions)}"
        )
    
    # 4. Read file content for validation (don't exceed max_size)
    file.seek(0)  # Ensure we're at the start
    file_content = file.read(max_size + 1)  # Read one byte more to check size
    
    # 5. Check file size
    file_size = len(file_content)
    if file_size == 0:
        raise FileValidationError("File is empty")
    
    if file_size > max_size:
        max_size_mb = max_size / (1024 * 1024)
        raise FileValidationError(
            f"File size ({file_size / (1024 * 1024):.2f} MB) exceeds "
            f"maximum allowed size ({max_size_mb:.2f} MB)"
        )
    
    # 6. Verify actual file type using magic bytes
    try:
        mime_type = magic.from_buffer(file_content[:2048], mime=True)
    except Exception as e:
        raise FileValidationError(f"Could not determine file type: {str(e)}")
    
    # 7. Validate MIME type matches extension
    if mime_type not in ALLOWED_MIME_TYPES:
        raise FileValidationError(
            f"File type '{mime_type}' is not allowed. "
            f"Allowed types: {', '.join(ALLOWED_MIME_TYPES.keys())}"
        )
    
    # Check if the extension matches the MIME type
    allowed_exts_for_mime = ALLOWED_MIME_TYPES[mime_type]
    if file_ext not in allowed_exts_for_mime:
        raise FileValidationError(
            f"File extension '{file_ext}' does not match detected file type '{mime_type}'. "
            f"This may indicate a malicious file."
        )
    
    # 8. Reset file pointer for subsequent reads
    file.seek(0)
    
    # 9. Return validation success with file info
    file_info = {
        'filename': filename,
        'size': file_size,
        'size_mb': round(file_size / (1024 * 1024), 2),
        'mime_type': mime_type,
        'extension': file_ext
    }
    
    return True, None, file_info


def sanitize_filename(filename: str) -> str:
    """
    Sanitize a filename to prevent security issues.
    
    Args:
        filename: Original filename
    
    Returns:
        Sanitized filename safe for filesystem storage
    """
    # Remove path components
    filename = os.path.basename(filename)
    
    # Remove any dangerous characters
    # Allow alphanumeric, dash, underscore, and period
    import re
    filename = re.sub(r'[^a-zA-Z0-9._-]', '_', filename)
    
    # Ensure it doesn't start with a dot (hidden file)
    if filename.startswith('.'):
        filename = '_' + filename
    
    # Limit length
    name, ext = os.path.splitext(filename)
    if len(name) > 200:
        name = name[:200]
    
    return name + ext


def validate_and_save_file(
    file: FileStorage,
    upload_folder: str,
    max_size: int = MAX_FILE_SIZE
) -> Tuple[str, dict]:
    """
    Validate and save an uploaded file.
    
    Args:
        file: Flask FileStorage object
        upload_folder: Directory to save file
        max_size: Maximum file size in bytes
    
    Returns:
        Tuple of (filepath, file_info)
    
    Raises:
        FileValidationError: If validation fails
    """
    # Validate the file
    is_valid, error, file_info = validate_file_upload(file, max_size)
    
    if not is_valid:
        raise FileValidationError(error)
    
    # Sanitize filename
    safe_filename = sanitize_filename(file_info['filename'])
    
    # Ensure upload folder exists
    os.makedirs(upload_folder, exist_ok=True)
    
    # Generate unique filename if file already exists
    base_name, extension = os.path.splitext(safe_filename)
    counter = 1
    final_filename = safe_filename
    
    while os.path.exists(os.path.join(upload_folder, final_filename)):
        final_filename = f"{base_name}_{counter}{extension}"
        counter += 1
    
    # Save the file
    filepath = os.path.join(upload_folder, final_filename)
    file.save(filepath)
    
    # Update file info with final path
    file_info['saved_filename'] = final_filename
    file_info['filepath'] = filepath
    
    return filepath, file_info
