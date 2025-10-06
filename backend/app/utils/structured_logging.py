"""
Structured logging with correlation IDs for request tracking.
Provides comprehensive logging across all requests and services.
"""
import os
import json
import logging
import uuid
from datetime import datetime, timezone
from functools import wraps
from typing import Optional, Dict, Any

from flask import request, g, has_request_context
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request


class CorrelationIdFilter(logging.Filter):
    """Add correlation ID to log records."""
    
    def filter(self, record):
        """
        Add correlation ID and other context to log record.
        
        Args:
            record: Log record
            
        Returns:
            True to allow record to be logged
        """
        # Add correlation ID
        record.correlation_id = get_correlation_id()
        
        # Add user ID if available
        try:
            if has_request_context():
                verify_jwt_in_request(optional=True)
                user_id = get_jwt_identity()
                record.user_id = user_id if user_id else 'anonymous'
            else:
                record.user_id = 'system'
        except:
            record.user_id = 'anonymous'
        
        # Add request context if available
        if has_request_context():
            record.request_method = request.method
            record.request_path = request.path
            record.request_ip = request.remote_addr
        else:
            record.request_method = 'N/A'
            record.request_path = 'N/A'
            record.request_ip = 'N/A'
        
        return True


class JsonFormatter(logging.Formatter):
    """Format log records as JSON for structured logging."""
    
    def format(self, record):
        """
        Format log record as JSON.
        
        Args:
            record: Log record
            
        Returns:
            JSON string
        """
        log_data = {
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'correlation_id': getattr(record, 'correlation_id', 'N/A'),
            'user_id': getattr(record, 'user_id', 'N/A'),
            'request': {
                'method': getattr(record, 'request_method', 'N/A'),
                'path': getattr(record, 'request_path', 'N/A'),
                'ip': getattr(record, 'request_ip', 'N/A'),
            },
            'module': record.module,
            'function': record.funcName,
            'line': record.lineno
        }
        
        # Add exception info if present
        if record.exc_info:
            log_data['exception'] = self.formatException(record.exc_info)
        
        # Add extra fields
        if hasattr(record, 'extra_data'):
            log_data['extra'] = record.extra_data
        
        return json.dumps(log_data)


def get_correlation_id() -> str:
    """
    Get or create correlation ID for current request.
    
    Returns:
        Correlation ID string
    """
    if has_request_context():
        # Check if correlation ID already exists in request context
        if not hasattr(g, 'correlation_id'):
            # Check if correlation ID was provided in request headers
            correlation_id = request.headers.get('X-Correlation-ID')
            
            if not correlation_id:
                # Generate new correlation ID
                correlation_id = str(uuid.uuid4())
            
            g.correlation_id = correlation_id
        
        return g.correlation_id
    else:
        # Not in request context, generate a temporary ID
        return str(uuid.uuid4())


def init_structured_logging(app):
    """
    Initialize structured logging for Flask app.
    
    Args:
        app: Flask application instance
    """
    # Remove existing handlers
    app.logger.handlers.clear()
    
    # Set log level
    log_level = getattr(logging, app.config.get('LOG_LEVEL', 'INFO'))
    app.logger.setLevel(log_level)
    
    # Create console handler with JSON formatter
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    
    if os.environ.get('LOG_FORMAT', 'json') == 'json':
        console_handler.setFormatter(JsonFormatter())
    else:
        # Use standard formatter for development
        console_handler.setFormatter(logging.Formatter(
            '[%(asctime)s] [%(correlation_id)s] [%(user_id)s] '
            '%(levelname)s in %(module)s: %(message)s'
        ))
    
    console_handler.addFilter(CorrelationIdFilter())
    app.logger.addHandler(console_handler)
    
    # Create file handler for production
    if not app.debug and not app.testing:
        log_dir = 'logs'
        if not os.path.exists(log_dir):
            os.makedirs(log_dir)
        
        log_file = os.path.join(log_dir, app.config.get('LOG_FILE', 'aletheia.log'))
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(log_level)
        file_handler.setFormatter(JsonFormatter())
        file_handler.addFilter(CorrelationIdFilter())
        app.logger.addHandler(file_handler)
    
    # Add middleware to add correlation ID to responses
    @app.after_request
    def add_correlation_id_header(response):
        """Add correlation ID to response headers."""
        correlation_id = get_correlation_id()
        response.headers['X-Correlation-ID'] = correlation_id
        return response
    
    # Add middleware to log requests
    @app.before_request
    def log_request():
        """Log incoming request."""
        correlation_id = get_correlation_id()
        app.logger.info(
            f"Request started: {request.method} {request.path}",
            extra={
                'extra_data': {
                    'query_params': dict(request.args),
                    'content_type': request.content_type,
                    'content_length': request.content_length,
                }
            }
        )
    
    @app.after_request
    def log_response(response):
        """Log response."""
        app.logger.info(
            f"Request completed: {request.method} {request.path} - {response.status_code}",
            extra={
                'extra_data': {
                    'status_code': response.status_code,
                    'content_type': response.content_type,
                    'content_length': response.content_length,
                }
            }
        )
        return response
    
    app.logger.info("Structured logging initialized with correlation IDs")


def log_with_context(logger: logging.Logger, level: str, message: str, 
                     extra_data: Optional[Dict[str, Any]] = None):
    """
    Log message with correlation ID and extra context.
    
    Args:
        logger: Logger instance
        level: Log level ('info', 'warning', 'error', 'debug')
        message: Log message
        extra_data: Additional data to include in log
    """
    log_func = getattr(logger, level.lower())
    
    if extra_data:
        log_func(message, extra={'extra_data': extra_data})
    else:
        log_func(message)


def track_operation(operation_name: str):
    """
    Decorator to track operations with correlation ID.
    
    Args:
        operation_name: Name of the operation
        
    Returns:
        Decorator function
        
    Example:
        @track_operation('document_analysis')
        def analyze_document(doc):
            # Analysis logic
            pass
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            correlation_id = get_correlation_id()
            logger = logging.getLogger(func.__module__)
            
            logger.info(
                f"Operation started: {operation_name}",
                extra={'extra_data': {'operation': operation_name}}
            )
            
            start_time = datetime.now(timezone.utc)
            
            try:
                result = func(*args, **kwargs)
                
                duration = (datetime.now(timezone.utc) - start_time).total_seconds()
                logger.info(
                    f"Operation completed: {operation_name}",
                    extra={
                        'extra_data': {
                            'operation': operation_name,
                            'duration_seconds': duration
                        }
                    }
                )
                
                return result
                
            except Exception as e:
                duration = (datetime.now(timezone.utc) - start_time).total_seconds()
                logger.error(
                    f"Operation failed: {operation_name}",
                    extra={
                        'extra_data': {
                            'operation': operation_name,
                            'duration_seconds': duration,
                            'error': str(e)
                        }
                    },
                    exc_info=True
                )
                raise
        
        return wrapper
    return decorator


class StructuredLogger:
    """Wrapper for structured logging with consistent interface."""
    
    def __init__(self, name: str):
        """
        Initialize structured logger.
        
        Args:
            name: Logger name
        """
        self.logger = logging.getLogger(name)
    
    def _log(self, level: str, message: str, **kwargs):
        """Internal log method."""
        log_func = getattr(self.logger, level)
        
        if kwargs:
            log_func(message, extra={'extra_data': kwargs})
        else:
            log_func(message)
    
    def info(self, message: str, **kwargs):
        """Log info message."""
        self._log('info', message, **kwargs)
    
    def warning(self, message: str, **kwargs):
        """Log warning message."""
        self._log('warning', message, **kwargs)
    
    def error(self, message: str, exc_info: bool = False, **kwargs):
        """Log error message."""
        if exc_info:
            self.logger.error(message, extra={'extra_data': kwargs}, exc_info=True)
        else:
            self._log('error', message, **kwargs)
    
    def debug(self, message: str, **kwargs):
        """Log debug message."""
        self._log('debug', message, **kwargs)


def get_logger(name: str) -> StructuredLogger:
    """
    Get a structured logger instance.
    
    Args:
        name: Logger name
        
    Returns:
        StructuredLogger instance
    """
    return StructuredLogger(name)
