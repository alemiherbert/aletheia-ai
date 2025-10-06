"""
Comprehensive unit tests for decorators.
"""
import pytest
from unittest.mock import patch, MagicMock, Mock
from flask import Flask, request, g
from flask_jwt_extended import JWTManager, create_access_token
import json

from app import create_app, db
from app.models import User, UserRole, AuditLog, Project
from app.utils.decorators import log_activity, require_role
from tests.conftest import create_test_user, create_test_project


@pytest.fixture
def decorated_app(app):
    """Create app with JWT manager for decorator testing."""
    jwt = JWTManager(app)
    return app


@pytest.mark.unit
class TestLogActivityDecorator:
    """Test cases for log_activity decorator."""
    
    def test_log_activity_decorator_basic(self, app, clean_db):
        """Test basic log_activity decorator functionality."""
        
        # Create a test view function
        @log_activity('test_action', 'test_resource')
        def test_view():
            return {'message': 'success'}, 200
            
        # Create test user and JWT token
        user = create_test_user()
        
        with app.test_request_context('/', method='POST'):
            with patch('app.utils.decorators.verify_jwt_in_request') as mock_jwt:
                with patch('app.utils.decorators.get_jwt_identity') as mock_identity:
                    mock_identity.return_value = user.id
                    
                    # Execute decorated function
                    result = test_view()
                    
                    # Check function result
                    assert result[0]['message'] == 'success'
                    assert result[1] == 200
                    
                    # Check audit log was created
                    audit_logs = AuditLog.query.all()
                    assert len(audit_logs) == 1
                    
                    log = audit_logs[0]
                    assert log.user_id == user.id
                    assert log.action == 'test_action'
                    assert log.resource_type == 'test_resource'
                    
    def test_log_activity_decorator_no_jwt(self, app, clean_db):
        """Test log_activity decorator without JWT token."""
        
        @log_activity('anonymous_action')
        def test_view():
            return {'message': 'success'}, 200
            
        with app.test_request_context('/'):
            with patch('app.utils.decorators.verify_jwt_in_request') as mock_jwt:
                mock_jwt.side_effect = Exception("No JWT token")
                
                # Execute decorated function
                result = test_view()
                
                # Should still work but log with no user
                assert result[0]['message'] == 'success'
                
                # Check audit log was created without user
                audit_logs = AuditLog.query.all()
                assert len(audit_logs) == 1
                
                log = audit_logs[0]
                assert log.user_id is None
                assert log.action == 'anonymous_action'
                
    def test_log_activity_decorator_failure_response(self, app, clean_db):
        """Test log_activity decorator with failed response (should not log)."""
        
        @log_activity('failed_action')
        def test_view():
            return {'error': 'something went wrong'}, 400
            
        user = create_test_user()
        
        with app.test_request_context('/'):
            with patch('app.utils.decorators.verify_jwt_in_request'):
                with patch('app.utils.decorators.get_jwt_identity', return_value=user.id):
                    
                    # Execute decorated function
                    result = test_view()
                    
                    # Check function result
                    assert result[1] == 400
                    
                    # Should not create audit log for failed request
                    audit_logs = AuditLog.query.all()
                    assert len(audit_logs) == 0
                    
    def test_log_activity_decorator_with_resource_id(self, app, clean_db):
        """Test log_activity decorator captures resource ID from URL parameters."""
        
        @log_activity('update_resource', 'project')
        def test_view(project_id):
            return {'message': f'updated project {project_id}'}, 200
            
        user = create_test_user()
        project = create_test_project(user.id)
        
        with app.test_request_context(f'/projects/{project.id}', method='PUT'):
            # Mock request.view_args to simulate Flask URL parameters
            with patch('app.utils.decorators.request') as mock_request:
                mock_request.view_args = {'id': project.id}
                mock_request.endpoint = 'projects.update'
                mock_request.method = 'PUT'
                mock_request.url = f'/projects/{project.id}'
                mock_request.remote_addr = '127.0.0.1'
                mock_request.headers = {'User-Agent': 'Test Client'}
                mock_request.is_json = False
                
                with patch('app.utils.decorators.verify_jwt_in_request'):
                    with patch('app.utils.decorators.get_jwt_identity', return_value=user.id):
                        
                        # Execute decorated function
                        result = test_view(project.id)
                        
                        # Check audit log includes resource ID
                        audit_logs = AuditLog.query.all()
                        assert len(audit_logs) == 1
                        
                        log = audit_logs[0]
                        assert log.resource_id == project.id
                        assert log.resource_type == 'project'
                        assert log.details['endpoint'] == 'projects.update'
                        assert log.details['method'] == 'PUT'
                        
    def test_log_activity_decorator_with_json_data(self, app, clean_db):
        """Test log_activity decorator captures JSON request data keys."""
        
        @log_activity('create_resource', 'user')
        def test_view():
            return {'message': 'created'}, 201
            
        user = create_test_user()
        
        with app.test_request_context('/', method='POST', json={'name': 'test', 'email': 'test@example.com'}):
            with patch('app.utils.decorators.verify_jwt_in_request'):
                with patch('app.utils.decorators.get_jwt_identity', return_value=user.id):
                    
                    # Execute decorated function
                    result = test_view()
                    
                    # Check audit log includes request data keys
                    audit_logs = AuditLog.query.all()
                    assert len(audit_logs) == 1
                    
                    log = audit_logs[0]
                    assert 'data_keys' in log.details
                    assert set(log.details['data_keys']) == {'name', 'email'}
                    
    def test_log_activity_decorator_preserves_function_metadata(self, app):
        """Test log_activity decorator preserves original function metadata."""
        
        @log_activity('test_action')
        def original_function():
            """Original function docstring."""
            return 'result'
            
        # Function name and docstring should be preserved
        assert original_function.__name__ == 'original_function'
        assert original_function.__doc__ == 'Original function docstring.'
        
    def test_log_activity_decorator_handles_exceptions(self, app, clean_db):
        """Test log_activity decorator handles database exceptions gracefully."""
        
        @log_activity('test_action')
        def test_view():
            return {'message': 'success'}, 200
            
        user = create_test_user()
        
        with app.test_request_context('/'):
            with patch('app.utils.decorators.verify_jwt_in_request'):
                with patch('app.utils.decorators.get_jwt_identity', return_value=user.id):
                    with patch('app.utils.decorators.db.session.commit') as mock_commit:
                        mock_commit.side_effect = Exception("Database error")
                        
                        # Should not fail even if logging fails
                        result = test_view()
                        assert result[0]['message'] == 'success'
                        assert result[1] == 200


@pytest.mark.unit
class TestRequireRoleDecorator:
    """Test cases for require_role decorator."""
    
    def test_require_role_decorator_authorized_user(self, app, clean_db):
        """Test require_role decorator with authorized user."""
        
        @require_role(UserRole.ADMIN, UserRole.COMPLIANCE_OFFICER)
        def admin_view():
            return {'message': 'admin access granted'}, 200
            
        admin_user = create_test_user(role=UserRole.ADMIN)
        
        with app.test_request_context('/'):
            with patch('app.utils.decorators.verify_jwt_in_request'):
                with patch('app.utils.decorators.get_jwt_identity', return_value=admin_user.id):
                    
                    result = admin_view()
                    
                    assert result[0]['message'] == 'admin access granted'
                    assert result[1] == 200
                    assert g.current_user == admin_user
                    
    def test_require_role_decorator_unauthorized_user(self, app, clean_db):
        """Test require_role decorator with unauthorized user."""
        
        @require_role(UserRole.ADMIN)
        def admin_view():
            return {'message': 'admin access granted'}, 200
            
        viewer_user = create_test_user(role=UserRole.VIEWER)
        
        with app.test_request_context('/'):
            with patch('app.utils.decorators.verify_jwt_in_request'):
                with patch('app.utils.decorators.get_jwt_identity', return_value=viewer_user.id):
                    
                    result = admin_view()
                    
                    assert result[0]['error'] == 'Insufficient permissions'
                    assert result[1] == 403
                    assert 'required_roles' in result[0]
                    assert 'user_role' in result[0]
                    assert result[0]['required_roles'] == ['admin']
                    assert result[0]['user_role'] == 'viewer'
                    
    def test_require_role_decorator_multiple_allowed_roles(self, app, clean_db):
        """Test require_role decorator with multiple allowed roles."""
        
        @require_role(UserRole.ADMIN, UserRole.COMPLIANCE_OFFICER, UserRole.AUDITOR)
        def restricted_view():
            return {'message': 'access granted'}, 200
            
        # Test each allowed role
        allowed_roles = [UserRole.ADMIN, UserRole.COMPLIANCE_OFFICER, UserRole.AUDITOR]
        
        for role in allowed_roles:
            user = create_test_user(role=role, email=f'user_{role.value}@example.com', username=f'user_{role.value}')
            
            with app.test_request_context('/'):
                with patch('app.utils.decorators.verify_jwt_in_request'):
                    with patch('app.utils.decorators.get_jwt_identity', return_value=user.id):
                        
                        result = restricted_view()
                        
                        assert result[0]['message'] == 'access granted'
                        assert result[1] == 200
                        
        # Test disallowed role
        viewer_user = create_test_user(role=UserRole.VIEWER, email='viewer@example.com', username='viewer')
        
        with app.test_request_context('/'):
            with patch('app.utils.decorators.verify_jwt_in_request'):
                with patch('app.utils.decorators.get_jwt_identity', return_value=viewer_user.id):
                    
                    result = restricted_view()
                    
                    assert result[1] == 403
                    assert result[0]['error'] == 'Insufficient permissions'
                    
    def test_require_role_decorator_user_not_found(self, app, clean_db):
        """Test require_role decorator when user is not found."""
        
        @require_role(UserRole.ADMIN)
        def admin_view():
            return {'message': 'admin access granted'}, 200
            
        non_existent_user_id = 'non-existent-id'
        
        with app.test_request_context('/'):
            with patch('app.utils.decorators.verify_jwt_in_request'):
                with patch('app.utils.decorators.get_jwt_identity', return_value=non_existent_user_id):
                    
                    result = admin_view()
                    
                    assert result[0]['error'] == 'User not found or inactive'
                    assert result[1] == 404
                    
    def test_require_role_decorator_inactive_user(self, app, clean_db):
        """Test require_role decorator with inactive user."""
        
        @require_role(UserRole.ADMIN)
        def admin_view():
            return {'message': 'admin access granted'}, 200
            
        inactive_user = create_test_user(role=UserRole.ADMIN, is_active=False)
        
        with app.test_request_context('/'):
            with patch('app.utils.decorators.verify_jwt_in_request'):
                with patch('app.utils.decorators.get_jwt_identity', return_value=inactive_user.id):
                    
                    result = admin_view()
                    
                    assert result[0]['error'] == 'User not found or inactive'
                    assert result[1] == 404
                    
    def test_require_role_decorator_no_jwt_token(self, app, clean_db):
        """Test require_role decorator without JWT token."""
        
        @require_role(UserRole.ADMIN)
        def admin_view():
            return {'message': 'admin access granted'}, 200
            
        with app.test_request_context('/'):
            with patch('app.utils.decorators.verify_jwt_in_request') as mock_verify:
                mock_verify.side_effect = Exception("JWT required")
                
                with pytest.raises(Exception, match="JWT required"):
                    admin_view()
                    
    def test_require_role_decorator_stores_user_in_g(self, app, clean_db):
        """Test require_role decorator stores user in Flask g object."""
        
        @require_role(UserRole.COMPLIANCE_OFFICER)
        def protected_view():
            # Access user from g
            current_user = g.current_user
            return {'user_id': current_user.id, 'role': current_user.role.value}, 200
            
        user = create_test_user(role=UserRole.COMPLIANCE_OFFICER)
        
        with app.test_request_context('/'):
            with patch('app.utils.decorators.verify_jwt_in_request'):
                with patch('app.utils.decorators.get_jwt_identity', return_value=user.id):
                    
                    result = protected_view()
                    
                    assert result[0]['user_id'] == user.id
                    assert result[0]['role'] == 'compliance_officer'
                    assert result[1] == 200
                    
    def test_require_role_decorator_preserves_function_metadata(self, app):
        """Test require_role decorator preserves original function metadata."""
        
        @require_role(UserRole.ADMIN)
        def original_function():
            """Original admin function."""
            return 'result'
            
        # Function name and docstring should be preserved
        assert original_function.__name__ == 'original_function'
        assert original_function.__doc__ == 'Original admin function.'


@pytest.mark.unit
class TestDecoratorIntegration:
    """Integration tests for decorators working together."""
    
    def test_combined_decorators(self, app, clean_db):
        """Test log_activity and require_role decorators working together."""
        
        @log_activity('admin_action', 'system')
        @require_role(UserRole.ADMIN)
        def admin_action():
            return {'message': 'admin action completed'}, 200
            
        admin_user = create_test_user(role=UserRole.ADMIN)
        
        with app.test_request_context('/admin/action', method='POST'):
            with patch('app.utils.decorators.verify_jwt_in_request'):
                with patch('app.utils.decorators.get_jwt_identity', return_value=admin_user.id):
                    
                    result = admin_action()
                    
                    # Check function result
                    assert result[0]['message'] == 'admin action completed'
                    assert result[1] == 200
                    
                    # Check user was authorized
                    assert g.current_user == admin_user
                    
                    # Check action was logged
                    audit_logs = AuditLog.query.all()
                    assert len(audit_logs) == 1
                    
                    log = audit_logs[0]
                    assert log.user_id == admin_user.id
                    assert log.action == 'admin_action'
                    assert log.resource_type == 'system'
                    
    def test_combined_decorators_authorization_failure(self, app, clean_db):
        """Test combined decorators when authorization fails."""
        
        @log_activity('admin_action', 'system')
        @require_role(UserRole.ADMIN)
        def admin_action():
            return {'message': 'admin action completed'}, 200
            
        viewer_user = create_test_user(role=UserRole.VIEWER)
        
        with app.test_request_context('/admin/action', method='POST'):
            with patch('app.utils.decorators.verify_jwt_in_request'):
                with patch('app.utils.decorators.get_jwt_identity', return_value=viewer_user.id):
                    
                    result = admin_action()
                    
                    # Authorization should fail
                    assert result[1] == 403
                    
                    # No action should be logged since authorization failed
                    audit_logs = AuditLog.query.all()
                    assert len(audit_logs) == 0
                    
    def test_decorator_order_matters(self, app, clean_db):
        """Test that decorator order affects behavior."""
        
        # Order 1: log_activity first, then require_role
        @log_activity('action_1', 'test')
        @require_role(UserRole.ADMIN)
        def action_1():
            return {'message': 'success'}, 200
            
        # Order 2: require_role first, then log_activity
        @require_role(UserRole.ADMIN)
        @log_activity('action_2', 'test')
        def action_2():
            return {'message': 'success'}, 200
            
        viewer_user = create_test_user(role=UserRole.VIEWER)
        
        # Test both orders with unauthorized user
        for i, action in enumerate([action_1, action_2], 1):
            with app.test_request_context(f'/action_{i}'):
                with patch('app.utils.decorators.verify_jwt_in_request'):
                    with patch('app.utils.decorators.get_jwt_identity', return_value=viewer_user.id):
                        
                        result = action()
                        
                        # Both should fail authorization
                        assert result[1] == 403
                        
        # No actions should be logged due to authorization failures
        audit_logs = AuditLog.query.all()
        assert len(audit_logs) == 0
        
    def test_decorator_error_handling_isolation(self, app, clean_db):
        """Test that decorator errors don't interfere with each other."""
        
        @log_activity('test_action', 'test')
        @require_role(UserRole.ADMIN)
        def test_action():
            return {'message': 'success'}, 200
            
        admin_user = create_test_user(role=UserRole.ADMIN)
        
        with app.test_request_context('/'):
            with patch('app.utils.decorators.verify_jwt_in_request'):
                with patch('app.utils.decorators.get_jwt_identity', return_value=admin_user.id):
                    # Mock database error in logging
                    with patch('app.utils.decorators.db.session.commit') as mock_commit:
                        mock_commit.side_effect = Exception("Database error")
                        
                        # Function should still work despite logging error
                        result = test_action()
                        
                        assert result[0]['message'] == 'success'
                        assert result[1] == 200
                        
                        # User should still be in g despite logging error
                        assert g.current_user == admin_user


@pytest.mark.unit
class TestDecoratorPerformance:
    """Performance tests for decorators."""
    
    def test_decorator_performance_overhead(self, app, clean_db):
        """Test decorator performance overhead is minimal."""
        import time
        
        # Undecorated function
        def plain_function():
            return {'message': 'success'}, 200
            
        # Decorated function
        @log_activity('test_action')
        @require_role(UserRole.VIEWER)
        def decorated_function():
            return {'message': 'success'}, 200
            
        user = create_test_user(role=UserRole.VIEWER)
        
        # Time plain function
        plain_times = []
        for _ in range(100):
            start = time.time()
            plain_function()
            plain_times.append(time.time() - start)
            
        # Time decorated function
        decorated_times = []
        for _ in range(100):
            with app.test_request_context('/'):
                with patch('app.utils.decorators.verify_jwt_in_request'):
                    with patch('app.utils.decorators.get_jwt_identity', return_value=user.id):
                        start = time.time()
                        decorated_function()
                        decorated_times.append(time.time() - start)
                        
        avg_plain = sum(plain_times) / len(plain_times)
        avg_decorated = sum(decorated_times) / len(decorated_times)
        
        # Decorated function should not be more than 10x slower
        # (This is a reasonable overhead for the functionality provided)
        assert avg_decorated < avg_plain * 10, f"Decorator overhead too high: {avg_decorated/avg_plain:.2f}x"