"""
Tests for structured logging with correlation IDs.
"""
import pytest
import json
import logging
from unittest.mock import Mock, patch
from flask import Flask, g
from app.utils.structured_logging import (
    CorrelationIdFilter,
    JsonFormatter,
    get_correlation_id,
    init_structured_logging,
    track_operation,
    StructuredLogger,
    get_logger
)


class TestCorrelationIdFilter:
    """Test CorrelationIdFilter."""
    
    def test_filter_adds_correlation_id(self):
        """Test filter adds correlation ID to log record."""
        log_filter = CorrelationIdFilter()
        record = logging.LogRecord(
            name='test',
            level=logging.INFO,
            pathname='',
            lineno=0,
            msg='Test message',
            args=(),
            exc_info=None
        )
        
        result = log_filter.filter(record)
        assert result is True
        assert hasattr(record, 'correlation_id')
        assert hasattr(record, 'user_id')
    
    def test_filter_adds_request_context(self, app):
        """Test filter adds request context when available."""
        with app.test_request_context():
            log_filter = CorrelationIdFilter()
            record = logging.LogRecord(
                name='test',
                level=logging.INFO,
                pathname='',
                lineno=0,
                msg='Test message',
                args=(),
                exc_info=None
            )
            
            log_filter.filter(record)
            assert hasattr(record, 'request_method')
            assert hasattr(record, 'request_path')


class TestJsonFormatter:
    """Test JsonFormatter."""
    
    def test_format_creates_json(self):
        """Test formatter creates valid JSON."""
        formatter = JsonFormatter()
        record = logging.LogRecord(
            name='test.module',
            level=logging.INFO,
            pathname='/path/to/file.py',
            lineno=42,
            msg='Test message',
            args=(),
            exc_info=None
        )
        
        # Add required attributes
        record.correlation_id = 'test-correlation-id'
        record.user_id = 'test-user'
        record.request_method = 'GET'
        record.request_path = '/api/test'
        record.request_ip = '127.0.0.1'
        
        result = formatter.format(record)
        
        # Should be valid JSON
        log_data = json.loads(result)
        assert log_data['message'] == 'Test message'
        assert log_data['level'] == 'INFO'
        assert log_data['correlation_id'] == 'test-correlation-id'
        assert log_data['user_id'] == 'test-user'
    
    def test_format_includes_exception(self):
        """Test formatter includes exception info."""
        formatter = JsonFormatter()
        
        try:
            raise ValueError("Test error")
        except ValueError:
            import sys
            exc_info = sys.exc_info()
        
        record = logging.LogRecord(
            name='test',
            level=logging.ERROR,
            pathname='',
            lineno=0,
            msg='Error occurred',
            args=(),
            exc_info=exc_info
        )
        record.correlation_id = 'test-id'
        record.user_id = 'test-user'
        record.request_method = 'GET'
        record.request_path = '/'
        record.request_ip = '127.0.0.1'
        
        result = formatter.format(record)
        log_data = json.loads(result)
        
        assert 'exception' in log_data
        assert 'ValueError' in log_data['exception']


class TestGetCorrelationId:
    """Test correlation ID generation and retrieval."""
    
    def test_generates_correlation_id(self, app):
        """Test correlation ID is generated if not present."""
        with app.test_request_context():
            correlation_id = get_correlation_id()
            assert correlation_id is not None
            assert len(correlation_id) > 0
    
    def test_reuses_correlation_id(self, app):
        """Test correlation ID is reused within same request."""
        with app.test_request_context():
            id1 = get_correlation_id()
            id2 = get_correlation_id()
            assert id1 == id2
    
    def test_uses_header_correlation_id(self, app):
        """Test uses correlation ID from request header."""
        with app.test_request_context(headers={'X-Correlation-ID': 'custom-id'}):
            correlation_id = get_correlation_id()
            assert correlation_id == 'custom-id'
    
    def test_generates_outside_request_context(self):
        """Test generates correlation ID outside request context."""
        correlation_id = get_correlation_id()
        assert correlation_id is not None


class TestTrackOperation:
    """Test operation tracking decorator."""
    
    def test_track_operation_decorator(self, caplog):
        """Test track_operation decorator logs start and end."""
        
        @track_operation('test_operation')
        def test_func():
            return "result"
        
        with caplog.at_level(logging.INFO):
            result = test_func()
        
        assert result == "result"
        # Check logs contain operation messages
        messages = [record.message for record in caplog.records]
        assert any('Operation started: test_operation' in msg for msg in messages)
        assert any('Operation completed: test_operation' in msg for msg in messages)
    
    def test_track_operation_logs_error(self, caplog):
        """Test track_operation logs errors."""
        
        @track_operation('failing_operation')
        def failing_func():
            raise ValueError("Test error")
        
        with caplog.at_level(logging.ERROR):
            with pytest.raises(ValueError):
                failing_func()
        
        messages = [record.message for record in caplog.records]
        assert any('Operation failed: failing_operation' in msg for msg in messages)


class TestStructuredLogger:
    """Test StructuredLogger class."""
    
    def test_create_structured_logger(self):
        """Test creating structured logger."""
        logger = get_logger('test.logger')
        assert isinstance(logger, StructuredLogger)
        assert logger.logger.name == 'test.logger'
    
    def test_info_logging(self, caplog):
        """Test info level logging."""
        logger = get_logger('test.info')
        
        with caplog.at_level(logging.INFO, logger='test.info'):
            logger.info('Test info message', extra_field='extra_value')
        
        assert 'Test info message' in caplog.text
    
    def test_error_logging(self, caplog):
        """Test error level logging."""
        logger = get_logger('test.error')
        
        with caplog.at_level(logging.ERROR, logger='test.error'):
            logger.error('Test error message', error_code=500)
        
        assert 'Test error message' in caplog.text
    
    def test_error_with_exc_info(self, caplog):
        """Test error logging with exception info."""
        logger = get_logger('test.exception')
        
        try:
            raise ValueError("Test exception")
        except ValueError:
            with caplog.at_level(logging.ERROR, logger='test.exception'):
                logger.error('Error occurred', exc_info=True)
        
        assert 'Error occurred' in caplog.text
        assert 'ValueError' in caplog.text


class TestInitStructuredLogging:
    """Test structured logging initialization."""
    
    def test_init_adds_handlers(self):
        """Test initialization adds log handlers."""
        app = Flask(__name__)
        app.config['LOG_LEVEL'] = 'INFO'
        
        # Clear existing handlers
        app.logger.handlers.clear()
        
        init_structured_logging(app)
        
        # Should have at least console handler
        assert len(app.logger.handlers) > 0
    
    def test_init_adds_middleware(self):
        """Test initialization adds before/after request handlers."""
        app = Flask(__name__)
        app.config['LOG_LEVEL'] = 'INFO'
        
        init_structured_logging(app)
        
        # Check that after_request handler was added
        # Flask stores these in app.after_request_funcs
        assert app.after_request_funcs
    
    def test_correlation_id_in_response(self):
        """Test correlation ID is added to response headers."""
        app = Flask(__name__)
        app.config['TESTING'] = True
        app.config['LOG_LEVEL'] = 'INFO'
        
        init_structured_logging(app)
        
        @app.route('/test')
        def test_route():
            return 'OK'
        
        client = app.test_client()
        response = client.get('/test')
        
        assert 'X-Correlation-ID' in response.headers


@pytest.fixture
def app():
    """Create test Flask app."""
    app = Flask(__name__)
    app.config['TESTING'] = True
    return app
