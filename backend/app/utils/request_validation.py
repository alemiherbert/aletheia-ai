"""
Request validation utilities for Aletheia AI.
Protects against malicious payloads and DoS attacks.
"""
from functools import wraps
from flask import request, jsonify
import json


# Default limits
MAX_JSON_SIZE = 1024 * 1024  # 1MB
MAX_JSON_DEPTH = 10


def get_json_depth(obj, current_depth=0):
    """
    Calculate the depth of a JSON object recursively.
    
    Args:
        obj: JSON object (dict, list, or primitive)
        current_depth: Current recursion depth
        
    Returns:
        int: Maximum depth of the JSON structure
    """
    if not isinstance(obj, (dict, list)):
        return current_depth
    
    if isinstance(obj, dict):
        if not obj:
            return current_depth
        return max(get_json_depth(v, current_depth + 1) for v in obj.values())
    
    if isinstance(obj, list):
        if not obj:
            return current_depth
        return max(get_json_depth(item, current_depth + 1) for item in obj)
    
    return current_depth


def validate_json_request(max_size=MAX_JSON_SIZE, max_depth=MAX_JSON_DEPTH):
    """
    Decorator to validate JSON request payloads.
    Protects against:
    - JSON bombs (extremely large payloads)
    - Deep nesting attacks
    - Invalid JSON
    
    Args:
        max_size: Maximum payload size in bytes (default: 1MB)
        max_depth: Maximum nesting depth (default: 10)
        
    Returns:
        Decorated function
        
    Example:
        @app.route('/api/endpoint', methods=['POST'])
        @validate_json_request(max_size=500*1024, max_depth=5)
        def my_endpoint():
            data = request.get_json()
            return jsonify(data)
    """
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            # Check content length
            if request.content_length and request.content_length > max_size:
                return jsonify({
                    'error': {
                        'code': 'PAYLOAD_TOO_LARGE',
                        'message': 'Request payload too large',
                        'max_size_mb': max_size / (1024 * 1024),
                        'actual_size_mb': request.content_length / (1024 * 1024)
                    }
                }), 413
            
            # Validate JSON
            try:
                data = request.get_json(force=True)
            except Exception as e:
                return jsonify({
                    'error': {
                        'code': 'INVALID_JSON',
                        'message': 'Invalid JSON in request body',
                        'details': str(e)
                    }
                }), 400
            
            # Check nesting depth
            if data:
                depth = get_json_depth(data)
                if depth > max_depth:
                    return jsonify({
                        'error': {
                            'code': 'JSON_TOO_DEEP',
                            'message': 'JSON nesting too deep',
                            'max_depth': max_depth,
                            'actual_depth': depth
                        }
                    }), 400
            
            return f(*args, **kwargs)
        return wrapper
    return decorator


def validate_request_size(max_size=MAX_JSON_SIZE):
    """
    Decorator to validate request size only (for non-JSON endpoints).
    
    Args:
        max_size: Maximum payload size in bytes (default: 1MB)
        
    Returns:
        Decorated function
    """
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            if request.content_length and request.content_length > max_size:
                return jsonify({
                    'error': {
                        'code': 'PAYLOAD_TOO_LARGE',
                        'message': 'Request payload too large',
                        'max_size_mb': max_size / (1024 * 1024),
                        'actual_size_mb': request.content_length / (1024 * 1024)
                    }
                }), 413
            return f(*args, **kwargs)
        return wrapper
    return decorator


class SizeValidatedRequest:
    """
    Custom request class with size validation.
    Can be used as app.request_class for global validation.
    """
    max_content_length = 1024 * 1024  # 1MB default
    max_json_depth = 10
    
    @classmethod
    def validate_json(cls, data):
        """Validate JSON depth."""
        if data:
            depth = get_json_depth(data)
            if depth > cls.max_json_depth:
                raise ValueError(f"JSON nesting too deep: {depth} > {cls.max_json_depth}")
        return data
