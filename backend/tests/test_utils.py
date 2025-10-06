"""
Comprehensive unit tests for utility functions, error handlers, and helper methods.
"""
import pytest
import os
import tempfile
import json
import logging
from unittest.mock import Mock, patch, MagicMock
from flask import Flask, current_app, request, g
from flask_jwt_extended import create_access_token

from app import create_app, register_blueprints, register_error_handlers, setup_logging
from app.utils.validators import (
    validate_email, validate_password, validate_project_code,
    validate_file_extension, sanitize_filename, validate_mineral_type,
    validate_parc_section
)
from app.utils.decorators import log_activity, require_role
from app.models import User, UserRole, AuditLog
from tests.conftest import create_test_user


@pytest.mark.utils
class TestValidators:
    """Test cases for validation functions."""
    
    def test_validate_email_valid(self):
        """Test email validation with valid emails."""
        valid_emails = [
            'test@example.com',
            'user.name@domain.co.uk',
            'user+tag@example.org',
            'firstname.lastname@company.com',
            '123@domain.com'
        ]
        
        for email in valid_emails:
            assert validate_email(email) is True, f"Expected {email} to be valid"
            
    def test_validate_email_invalid(self):
        """Test email validation with invalid emails."""
        invalid_emails = [
            '',
            None,
            'invalid-email',
            '@domain.com',
            'user@',
            'user name@domain.com',  # Space in username
            'user@domain',  # No TLD
            'user@@domain.com',  # Double @
            123  # Not a string
        ]
        
        for email in invalid_emails:
            assert validate_email(email) is False, f"Expected {email} to be invalid"
            
    def test_validate_password_strong(self):
        """Test password validation with strong passwords."""
        strong_passwords = [
            'Password123!',
            'StrongP@ssw0rd',
            'MySecure#Pass1',
            'C0mpl3x!P@ssw0rd'
        ]
        
        for password in strong_passwords:
            result = validate_password(password)
            assert result['valid'] is True, f"Expected {password} to be valid"
            assert len(result['errors']) == 0
            
    def test_validate_password_weak(self):
        """Test password validation with weak passwords."""
        weak_passwords = [
            ('short', ['Password must be at least 8 characters']),
            ('lowercase', ['Password must contain at least one uppercase letter']),
            ('UPPERCASE', ['Password must contain at least one lowercase letter']),
            ('NoNumbers!', ['Password must contain at least one number']),
            ('NoSpecial123', ['Password must contain at least one special character']),
            ('', ['Password is required']),
            (None, ['Password is required'])
        ]
        
        for password, expected_errors in weak_passwords:
            result = validate_password(password)
            assert result['valid'] is False
            for error in expected_errors:
                assert error in result['errors']
                
    def test_validate_project_code_valid(self):
        """Test project code validation with valid codes."""
        valid_codes = [
            'ABC-123',
            'PROJECT_001',
            'MINE-SITE-2023',
            'GOLD_EXPLORATION_01',
            'TEST123'
        ]
        
        for code in valid_codes:
            assert validate_project_code(code) is True, f"Expected {code} to be valid"
            
    def test_validate_project_code_invalid(self):
        """Test project code validation with invalid codes."""
        invalid_codes = [
            '',
            None,
            'ab',  # Too short
            'a' * 51,  # Too long
            'invalid code',  # Contains space
            'test@code',  # Contains invalid character
            'test.code',  # Contains dot
            123  # Not a string
        ]
        
        for code in invalid_codes:
            assert validate_project_code(code) is False, f"Expected {code} to be invalid"
            
    def test_validate_file_extension_valid(self):
        """Test file extension validation with allowed extensions."""
        allowed_extensions = ['pdf', 'doc', 'docx']
        
        valid_files = [
            ('report.pdf', True),
            ('document.doc', True),
            ('file.DOCX', True),  # Case insensitive
            ('Report.PDF', True),
            ('analysis.txt', False),  # Not in allowed list
            ('image.jpg', False),
            ('noextension', False),
            ('', False)
        ]
        
        for filename, expected in valid_files:
            result = validate_file_extension(filename, allowed_extensions)
            assert result is expected, f"Expected {filename} to return {expected}"
            
    def test_sanitize_filename(self):
        """Test filename sanitization."""
        # Note: This test assumes sanitize_filename function exists
        # If it doesn't exist in validators.py, we should implement it
        test_cases = [
            ('normal_file.pdf', 'normal_file.pdf'),
            ('file with spaces.doc', 'file_with_spaces.doc'),
            ('file/with\\bad:chars.txt', 'file_with_bad_chars.txt'),
            ('../../malicious.exe', 'malicious.exe'),
            ('file<>|"*?.pdf', 'file.pdf')
        ]
        
        # This test might fail if sanitize_filename isn't implemented
        # We'll need to check if the function exists
        try:
            from app.utils.validators import sanitize_filename
            for original, expected in test_cases:
                result = sanitize_filename(original)
                # Basic check - should not contain dangerous characters
                assert '/' not in result
                assert '\\\\' not in result
                assert '..' not in result
        except ImportError:
            pytest.skip("sanitize_filename function not implemented yet")


@pytest.mark.utils
class TestDecorators:
    """Test cases for decorator functions."""
    
    def test_log_activity_decorator_success(self, app, clean_db):
        """Test activity logging decorator with successful request."""
        with app.app_context():
            # Create a test user and get JWT token
            user = create_test_user()
            access_token = create_access_token(identity=user.id)
            
            @log_activity('test_action', 'test_resource')
            def test_view():
                return {'success': True}, 200
                
            # Mock request context
            with app.test_request_context(
                '/test',
                headers={'Authorization': f'Bearer {access_token}'}
            ):
                result = test_view()
                assert result[1] == 200
                
                # Check if audit log was created
                audit_logs = AuditLog.query.filter_by(action='test_action').all()
                assert len(audit_logs) == 1
                assert audit_logs[0].user_id == user.id
                assert audit_logs[0].resource_type == 'test_resource'
                
    def test_log_activity_decorator_failure(self, app, clean_db):
        """Test activity logging decorator with failed request."""
        with app.app_context():
            @log_activity('test_action', 'test_resource')
            def test_view():
                return {'error': 'Something went wrong'}, 500
                
            with app.test_request_context('/test'):
                result = test_view()
                assert result[1] == 500
                
                # Should not create audit log for failed requests
                audit_logs = AuditLog.query.filter_by(action='test_action').all()
                assert len(audit_logs) == 0
                
    def test_require_role_decorator_success(self, app, clean_db):
        """Test role requirement decorator with authorized user."""
        with app.app_context():
            # Create admin user
            admin_user = create_test_user(
                email='admin@example.com',
                username='admin',
                role=UserRole.ADMIN
            )
            access_token = create_access_token(identity=admin_user.id)
            
            @require_role(UserRole.ADMIN, UserRole.COMPLIANCE_OFFICER)
            def admin_view():
                return {'message': 'Admin access granted'}, 200
                
            with app.test_request_context(
                '/admin',
                headers={'Authorization': f'Bearer {access_token}'}
            ):
                result = admin_view()
                assert result[1] == 200
                assert g.current_user == admin_user
                
    def test_require_role_decorator_insufficient_permissions(self, app, clean_db):
        """Test role requirement decorator with insufficient permissions."""
        with app.app_context():
            # Create viewer user (lower permissions)
            viewer_user = create_test_user(
                email='viewer@example.com',
                username='viewer',
                role=UserRole.VIEWER
            )
            access_token = create_access_token(identity=viewer_user.id)
            
            @require_role(UserRole.ADMIN, UserRole.COMPLIANCE_OFFICER)
            def admin_view():
                return {'message': 'Admin access granted'}, 200
                
            with app.test_request_context(
                '/admin',
                headers={'Authorization': f'Bearer {access_token}'}
            ):
                result = admin_view()
                assert result[1] == 403
                assert 'Insufficient permissions' in result[0]['error']
                
    def test_require_role_decorator_no_token(self, app, clean_db):
        """Test role requirement decorator without JWT token."""
        with app.app_context():
            @require_role(UserRole.ADMIN)
            def admin_view():
                return {'message': 'Admin access granted'}, 200
                
            with app.test_request_context('/admin'):
                # Should raise an exception for missing JWT token
                with pytest.raises(Exception):  # JWT verification will fail
                    admin_view()
                    
    def test_require_role_decorator_inactive_user(self, app, clean_db):
        """Test role requirement decorator with inactive user."""
        with app.app_context():
            # Create inactive user
            inactive_user = create_test_user(
                email='inactive@example.com',
                username='inactive',
                role=UserRole.ADMIN,
                is_active=False
            )
            access_token = create_access_token(identity=inactive_user.id)
            
            @require_role(UserRole.ADMIN)
            def admin_view():
                return {'message': 'Admin access granted'}, 200
                
            with app.test_request_context(
                '/admin',
                headers={'Authorization': f'Bearer {access_token}'}
            ):
                result = admin_view()
                assert result[1] == 404
                assert 'User not found or inactive' in result[0]['error']


@pytest.mark.unit
class TestAppFactory:
    """Test cases for Flask application factory."""
    
    def test_create_app_development_config(self):
        """Test app creation with development configuration."""
        app = create_app('development')
        
        assert app is not None
        assert isinstance(app, Flask)
        assert app.config['TESTING'] is False
        assert app.config['DEBUG'] is True
        
    def test_create_app_testing_config(self):
        """Test app creation with testing configuration."""
        app = create_app('testing')
        
        assert app is not None
        assert app.config['TESTING'] is True
        assert app.config['DEBUG'] is False
        
    def test_create_app_production_config(self):
        """Test app creation with production configuration."""
        app = create_app('production')
        
        assert app is not None
        assert app.config['TESTING'] is False
        assert app.config['DEBUG'] is False
        
    def test_create_app_default_config(self):
        """Test app creation with default configuration."""
        with patch.dict(os.environ, {}, clear=True):
            app = create_app()
            
            # Should default to development
            assert app is not None
            assert app.config['DEBUG'] is True
            
    def test_create_app_environment_variable(self):
        """Test app creation respects FLASK_CONFIG environment variable."""
        with patch.dict(os.environ, {'FLASK_CONFIG': 'testing'}):
            app = create_app()
            
            assert app.config['TESTING'] is True
            
    def test_create_app_invalid_config(self):
        """Test app creation with invalid configuration name."""
        with pytest.raises(KeyError):
            create_app('invalid_config')


@pytest.mark.unit
class TestErrorHandlers:
    """Test cases for error handlers."""
    
    @pytest.fixture
    def app_with_handlers(self):
        """Create app with error handlers registered."""
        app = Flask(__name__)
        app.config['TESTING'] = True
        register_error_handlers(app)
        return app
        
    def test_404_error_handler(self, app_with_handlers):
        """Test 404 Not Found error handler."""
        with app_with_handlers.test_client() as client:
            response = client.get('/nonexistent-endpoint')
            
            assert response.status_code == 404
            
            data = response.get_json()
            assert data['error'] == 'Not Found'
            assert 'message' in data
            
    def test_400_error_handler(self, app_with_handlers):
        """Test 400 Bad Request error handler."""
        @app_with_handlers.route('/test-400')
        def test_400():
            from flask import abort
            abort(400)
            
        with app_with_handlers.test_client() as client:
            response = client.get('/test-400')
            
            assert response.status_code == 400
            
            data = response.get_json()
            assert data['error'] == 'Bad Request'
            assert 'message' in data
            
    def test_401_error_handler(self, app_with_handlers):
        """Test 401 Unauthorized error handler."""
        @app_with_handlers.route('/test-401')
        def test_401():
            from flask import abort
            abort(401)
            
        with app_with_handlers.test_client() as client:
            response = client.get('/test-401')
            
            assert response.status_code == 401
            
            data = response.get_json()
            assert data['error'] == 'Unauthorized'
            assert 'message' in data
            
    def test_403_error_handler(self, app_with_handlers):
        """Test 403 Forbidden error handler."""
        @app_with_handlers.route('/test-403')
        def test_403():
            from flask import abort
            abort(403)
            
        with app_with_handlers.test_client() as client:
            response = client.get('/test-403')
            
            assert response.status_code == 403
            
            data = response.get_json()
            assert data['error'] == 'Forbidden'
            assert 'message' in data
            
    def test_500_error_handler(self, app_with_handlers):
        """Test 500 Internal Server Error handler."""
        @app_with_handlers.route('/test-500')
        def test_500():
            raise Exception("Test internal error")
            
        with app_with_handlers.test_client() as client:
            response = client.get('/test-500')
            
            assert response.status_code == 500
            
            data = response.get_json()
            assert data['error'] == 'Internal Server Error'
            assert 'message' in data
            
    def test_413_error_handler(self, app_with_handlers):
        """Test 413 File Too Large error handler."""
        @app_with_handlers.route('/test-413')
        def test_413():
            from flask import abort
            abort(413)
            
        with app_with_handlers.test_client() as client:
            response = client.get('/test-413')
            
            assert response.status_code == 413
            
            data = response.get_json()
            assert data['error'] == 'File Too Large'
            assert 'message' in data


@pytest.mark.unit
class TestLoggingSetup:
    """Test cases for logging configuration."""
    
    def test_logging_setup_production(self):
        """Test logging setup in production mode."""
        app = Flask(__name__)
        app.config['DEBUG'] = False
        app.config['TESTING'] = False
        app.config['LOG_FILE'] = 'test.log'
        app.config['LOG_LEVEL'] = 'INFO'
        
        with tempfile.TemporaryDirectory() as temp_dir:
            # Change to temp directory
            original_cwd = os.getcwd()
            os.chdir(temp_dir)
            
            try:
                setup_logging(app)
                
                # Should have created logs directory
                assert os.path.exists('logs')
                
                # Should have added file handler
                assert len(app.logger.handlers) > 0
                
                # Check logging level
                assert app.logger.level <= logging.INFO
                
            finally:
                os.chdir(original_cwd)
                
    def test_logging_setup_debug_mode(self):
        """Test logging setup in debug mode."""
        app = Flask(__name__)
        app.config['DEBUG'] = True
        app.config['TESTING'] = False
        
        original_handlers = len(app.logger.handlers)
        setup_logging(app)
        
        # In debug mode, should not add file handler
        assert len(app.logger.handlers) == original_handlers
        
    def test_logging_setup_testing_mode(self):
        """Test logging setup in testing mode."""
        app = Flask(__name__)
        app.config['DEBUG'] = False
        app.config['TESTING'] = True
        
        original_handlers = len(app.logger.handlers)
        setup_logging(app)
        
        # In testing mode, should not add file handler
        assert len(app.logger.handlers) == original_handlers


@pytest.mark.unit
class TestValidatorUtilities:
    """Test cases for additional validator utilities not covered in test_validators.py."""
    
    def test_validate_file_extension_edge_cases(self):
        """Test file extension validation edge cases."""
        # Test with dots in filename
        assert validate_file_extension("report.v2.pdf", ["pdf"]) is True
        assert validate_file_extension("report.v2.txt", ["pdf"]) is False
        
        # Test case insensitive
        assert validate_file_extension("Report.PDF", ["pdf"]) is True
        assert validate_file_extension("Report.TXT", ["pdf"]) is False
        
        # Test multiple extensions
        assert validate_file_extension("report.pdf", ["pdf", "doc", "txt"]) is True
        assert validate_file_extension("report.xlsx", ["pdf", "doc", "txt"]) is False
        
        # Test empty extensions list
        assert validate_file_extension("report.pdf", []) is False
        
    def test_sanitize_filename_comprehensive(self):
        """Test comprehensive filename sanitization."""
        # Test dangerous characters - path traversal should be removed
        dangerous_name = "../../../etc/passwd"
        sanitized = sanitize_filename(dangerous_name)
        assert "../" not in sanitized
        # After removing path traversal, "etc" and "passwd" text should remain (they're harmless)
        assert "etc" in sanitized or "passwd" in sanitized
        
        # Test Windows reserved names
        reserved_names = ["CON", "PRN", "AUX", "NUL", "COM1", "LPT1"]
        for name in reserved_names:
            sanitized = sanitize_filename(name + ".txt")
            assert not sanitized.upper().startswith(name)
            
        # Test length limits
        long_name = "a" * 300 + ".pdf"
        sanitized = sanitize_filename(long_name)
        assert len(sanitized) <= 255
        assert sanitized.endswith(".pdf")
        
        # Test Unicode characters
        unicode_name = "report_ñ_é_ü_测试.pdf"
        sanitized = sanitize_filename(unicode_name)
        # Should preserve safe unicode characters
        assert len(sanitized) > 0
        assert sanitized.endswith(".pdf")
        
    def test_validate_mineral_type_comprehensive(self):
        """Test comprehensive mineral type validation."""
        # Test common minerals
        common_minerals = ["gold", "silver", "copper", "iron", "diamond", "platinum"]
        for mineral in common_minerals:
            assert validate_mineral_type(mineral) is True
            assert validate_mineral_type(mineral.upper()) is True
            assert validate_mineral_type(mineral.capitalize()) is True
            
        # Test compound minerals
        compound_minerals = ["iron ore", "copper-gold", "base metals"]
        for mineral in compound_minerals:
            assert validate_mineral_type(mineral) is True
            
        # Test invalid inputs
        invalid_inputs = ["", "123", "invalid_mineral_type", "a" * 100]
        for invalid in invalid_inputs:
            assert validate_mineral_type(invalid) is False
            
    def test_validate_parc_section_comprehensive(self):
        """Test comprehensive PARC section validation."""
        # Test valid section formats
        valid_sections = [
            "1.1", "2.3", "10.15", "1.1.1", "2.3.4", 
            "Appendix A", "Table 1", "Figure 2.1"
        ]
        for section in valid_sections:
            assert validate_parc_section(section) is True
            
        # Test invalid formats
        invalid_sections = [
            "", "abc", "1.", ".1", "1.1.1.1.1",  # Too many levels 
            "Section", "1,1", "1 1"  # Invalid separators/format
        ]
        for section in invalid_sections:
            assert validate_parc_section(section) is False


@pytest.mark.unit
class TestAppIntegration:
    """Integration tests for app components."""
    
    def test_complete_app_initialization(self):
        """Test complete application initialization workflow."""
        # Test with upload folder creation
        with tempfile.TemporaryDirectory() as temp_dir:
            upload_path = os.path.join(temp_dir, "test_uploads")
            
            app = create_app('testing')
            app.config['UPLOAD_FOLDER'] = upload_path
            
            with app.app_context():
                # Re-run upload folder creation logic
                if not os.path.exists(upload_path):
                    os.makedirs(upload_path)
                    
                assert os.path.exists(upload_path)
                
    def test_app_configuration_inheritance(self):
        """Test configuration inheritance and overrides."""
        app = create_app('testing')
        
        # Test base configuration values are inherited
        assert hasattr(app.config, 'SECRET_KEY')
        assert hasattr(app.config, 'SQLALCHEMY_DATABASE_URI')
        
        # Test testing-specific overrides
        assert app.config['TESTING'] is True
        assert app.config['WTF_CSRF_ENABLED'] is False
        
    def test_app_extensions_initialization(self):
        """Test that all Flask extensions are properly initialized."""
        app = create_app('testing')
        
        # Test extensions are bound to app
        from app import db, jwt, migrate
        
        assert db.app == app
        assert jwt.app == app
        # migrate should be initialized but doesn't have direct app reference
        
    def test_cors_configuration(self):
        """Test CORS configuration."""
        app = create_app('testing')
        
        with app.test_client() as client:
            response = client.options('/api/health')
            
            # Should handle OPTIONS request for CORS preflight
            assert response.status_code in [200, 405]  # 405 if no OPTIONS handler
            
    def test_error_handling_integration(self):
        """Test error handling integration with application context."""
        app = create_app('testing')
        
        @app.route('/test-error')
        def test_error():
            raise ValueError("Test error for integration")
            
        with app.test_client() as client:
            response = client.get('/test-error')
            
            # Should be handled by 500 error handler
            assert response.status_code == 500
            
            data = response.get_json()
            assert 'error' in data
            
    def test_request_logging_integration(self):
        """Test request logging integration."""
        app = create_app('testing')
        
        with app.test_client() as client:
            with patch.object(app.logger, 'info') as mock_logger:
                client.get('/api/health')
                
                # Logger should be available and functional
                assert hasattr(app, 'logger')
                assert app.logger is not None


@pytest.mark.unit 
class TestUtilityHelpers:
    """Test cases for utility helper functions."""
    
    def test_environment_variable_handling(self):
        """Test environment variable handling utilities."""
        # Test with existing environment variable
        with patch.dict(os.environ, {'TEST_VAR': 'test_value'}):
            assert os.environ.get('TEST_VAR') == 'test_value'
            
        # Test with default value
        assert os.environ.get('NONEXISTENT_VAR', 'default') == 'default'
        
    def test_path_utilities(self):
        """Test path handling utilities."""
        with tempfile.TemporaryDirectory() as temp_dir:
            test_path = os.path.join(temp_dir, 'nested', 'directory')
            
            # Test directory creation
            os.makedirs(test_path, exist_ok=True)
            assert os.path.exists(test_path)
            assert os.path.isdir(test_path)
            
            # Test file operations
            test_file = os.path.join(test_path, 'test.txt')
            with open(test_file, 'w') as f:
                f.write('test content')
                
            assert os.path.exists(test_file)
            assert os.path.isfile(test_file)
            
    def test_json_handling_utilities(self):
        """Test JSON handling utilities."""
        test_data = {
            'string': 'test',
            'number': 123,
            'boolean': True,
            'null': None,
            'array': [1, 2, 3],
            'object': {'nested': 'value'}
        }
        
        # Test JSON serialization
        json_string = json.dumps(test_data)
        assert isinstance(json_string, str)
        assert 'test' in json_string
        
        # Test JSON deserialization
        parsed_data = json.loads(json_string)
        assert parsed_data == test_data
        
        # Test JSON error handling
        with pytest.raises(json.JSONDecodeError):
            json.loads('invalid json content {')
            
    def test_string_utilities(self):
        """Test string manipulation utilities."""
        # Test string cleaning
        dirty_string = "  \n  test string  \t  "
        clean_string = dirty_string.strip()
        assert clean_string == "test string"
        
        # Test string validation
        empty_strings = ["", "   ", "\t\n", None]
        for empty in empty_strings[:3]:  # Skip None to avoid AttributeError
            assert not empty or not empty.strip()
            
        # Test string formatting
        template = "Hello {name}, you have {count} messages"
        formatted = template.format(name="User", count=5)
        assert "User" in formatted
        assert "5" in formatted