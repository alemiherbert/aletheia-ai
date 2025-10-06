"""
Integration tests for authentication routes.
"""
import pytest
import json
from flask_jwt_extended import create_access_token

from app.models import User, UserRole
from tests.conftest import create_test_user


@pytest.mark.routes
@pytest.mark.auth
class TestAuthRoutes:
    """Test cases for authentication API routes."""
    
    def test_health_check(self, client):
        """Test health check endpoint."""
        response = client.get('/api/health')
        assert response.status_code == 200
        
        data = response.get_json()
        assert data['status'] == 'healthy'
        assert 'version' in data
        
    def test_register_success(self, client, clean_db):
        """Test successful user registration."""
        user_data = {
            'email': 'newuser@example.com',
            'username': 'newuser',
            'password': 'SecurePassword123!',
            'first_name': 'New',
            'last_name': 'User',
            'role': 'viewer'
        }
        
        response = client.post('/api/v1/auth/register', 
                              json=user_data,
                              content_type='application/json')
        
        assert response.status_code == 201
        data = response.get_json()
        assert 'user' in data
        assert data['user']['email'] == user_data['email']
        assert data['user']['username'] == user_data['username']
        assert 'password_hash' not in data['user']
        
        # Verify user was created in database
        user = User.query.filter_by(email=user_data['email']).first()
        assert user is not None
        assert user.check_password(user_data['password'])
        
    def test_register_missing_fields(self, client, clean_db):
        """Test registration with missing required fields."""
        incomplete_data = {
            'email': 'test@example.com',
            'username': 'testuser'
            # Missing password, first_name, last_name
        }
        
        response = client.post('/api/v1/auth/register', 
                              json=incomplete_data,
                              content_type='application/json')
        
        assert response.status_code == 400
        data = response.get_json()
        assert 'error' in data
        assert 'missing_fields' in data
        
    def test_register_invalid_email(self, client, clean_db):
        """Test registration with invalid email."""
        user_data = {
            'email': 'invalid-email',
            'username': 'testuser',
            'password': 'SecurePassword123!',
            'first_name': 'Test',
            'last_name': 'User'
        }
        
        response = client.post('/api/v1/auth/register', 
                              json=user_data,
                              content_type='application/json')
        
        assert response.status_code == 400
        data = response.get_json()
        assert 'Invalid email format' in data['error']
        
    def test_register_weak_password(self, client, clean_db):
        """Test registration with weak password."""
        user_data = {
            'email': 'test@example.com',
            'username': 'testuser',
            'password': 'weak',  # Too weak
            'first_name': 'Test',
            'last_name': 'User'
        }
        
        response = client.post('/api/v1/auth/register', 
                              json=user_data,
                              content_type='application/json')
        
        assert response.status_code == 400
        data = response.get_json()
        assert 'Password validation failed' in data['error']
        
    def test_register_duplicate_email(self, client, clean_db):
        """Test registration with existing email."""
        # Create existing user
        existing_user = create_test_user(email='existing@example.com')
        
        user_data = {
            'email': 'existing@example.com',  # Duplicate email
            'username': 'newuser',
            'password': 'SecurePassword123!',
            'first_name': 'New',
            'last_name': 'User'
        }
        
        response = client.post('/api/v1/auth/register', 
                              json=user_data,
                              content_type='application/json')
        
        assert response.status_code == 400
        data = response.get_json()
        assert 'already exists' in data['error']
        
    def test_login_success(self, client, clean_db):
        """Test successful login."""
        # Create test user
        user = create_test_user()
        
        login_data = {
            'email': user.email,
            'password': 'TestPassword123!'
        }
        
        response = client.post('/api/v1/auth/login',
                              json=login_data,
                              content_type='application/json')
        
        assert response.status_code == 200
        data = response.get_json()
        assert 'access_token' in data
        assert 'refresh_token' in data
        assert 'user' in data
        assert data['user']['email'] == user.email
        
    def test_login_invalid_email(self, client, clean_db):
        """Test login with non-existent email."""
        login_data = {
            'email': 'nonexistent@example.com',
            'password': 'password123'
        }
        
        response = client.post('/api/v1/auth/login',
                              json=login_data,
                              content_type='application/json')
        
        assert response.status_code == 401
        data = response.get_json()
        assert 'Invalid credentials' in data['error']
        
    def test_login_wrong_password(self, client, clean_db):
        """Test login with wrong password."""
        user = create_test_user()
        
        login_data = {
            'email': user.email,
            'password': 'wrongpassword'
        }
        
        response = client.post('/api/v1/auth/login',
                              json=login_data,
                              content_type='application/json')
        
        assert response.status_code == 401
        data = response.get_json()
        assert 'Invalid credentials' in data['error']
        
    def test_login_inactive_user(self, client, clean_db):
        """Test login with inactive user."""
        user = create_test_user(is_active=False)
        
        login_data = {
            'email': user.email,
            'password': 'TestPassword123!'
        }
        
        response = client.post('/api/v1/auth/login',
                              json=login_data,
                              content_type='application/json')
        
        assert response.status_code == 401
        data = response.get_json()
        assert 'Account is deactivated' in data['error']
        
    def test_protected_route_with_valid_token(self, client, clean_db):
        """Test accessing protected route with valid JWT token."""
        user = create_test_user()
        
        # Login to get token
        login_data = {'email': user.email, 'password': 'TestPassword123!'}
        login_response = client.post('/api/v1/auth/login', json=login_data)
        token = login_response.get_json()['access_token']
        
        # Access protected route
        headers = {'Authorization': f'Bearer {token}'}
        response = client.get('/api/v1/auth/profile', headers=headers)
        
        assert response.status_code == 200
        data = response.get_json()
        assert data['user']['email'] == user.email
        
    def test_protected_route_without_token(self, client, clean_db):
        """Test accessing protected route without JWT token."""
        response = client.get('/api/v1/auth/profile')
        
        assert response.status_code == 401
        
    def test_protected_route_with_invalid_token(self, client, clean_db):
        """Test accessing protected route with invalid JWT token."""
        headers = {'Authorization': 'Bearer invalid_token_here'}
        response = client.get('/api/v1/auth/profile', headers=headers)
        
        assert response.status_code == 422  # Invalid token format
        
    def test_refresh_token(self, client, clean_db):
        """Test JWT token refresh."""
        user = create_test_user()
        
        # Login to get tokens
        login_data = {'email': user.email, 'password': 'TestPassword123!'}
        login_response = client.post('/api/v1/auth/login', json=login_data)
        refresh_token = login_response.get_json()['refresh_token']
        
        # Use refresh token to get new access token
        headers = {'Authorization': f'Bearer {refresh_token}'}
        response = client.post('/api/v1/auth/refresh', headers=headers)
        
        assert response.status_code == 200
        data = response.get_json()
        assert 'access_token' in data
        
    def test_logout(self, client, clean_db):
        """Test user logout."""
        user = create_test_user()
        
        # Login to get token
        login_data = {'email': user.email, 'password': 'TestPassword123!'}
        login_response = client.post('/api/v1/auth/login', json=login_data)
        token = login_response.get_json()['access_token']
        
        # Logout
        headers = {'Authorization': f'Bearer {token}'}
        response = client.post('/api/v1/auth/logout', headers=headers)
        
        assert response.status_code == 200
        data = response.get_json()
        assert 'Successfully logged out' in data['message']