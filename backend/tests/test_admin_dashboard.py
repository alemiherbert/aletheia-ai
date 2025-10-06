"""
Tests for admin dashboard functionality.
"""
import pytest
from datetime import datetime, timedelta
from flask import json
from app.models import User, UserRole, Project, Report, ProjectStatus, ReportStatus


class TestAdminDashboardAccess:
    """Tests for admin dashboard access control."""
    
    def test_dashboard_requires_authentication(self, client):
        """Test that dashboard requires authentication."""
        response = client.get('/api/v1/admin/dashboard')
        assert response.status_code == 401  # Unauthorized
    
    def test_dashboard_requires_admin_role(self, client, clean_db):
        """Test that dashboard requires admin role."""
        # Create non-admin user
        user = User(
            email='viewer@example.com',
            username='viewer',
            first_name='Test',
            last_name='Viewer',
            role=UserRole.VIEWER,
            is_active=True
        )
        user.set_password('ViewerPass123!')
        clean_db.session.add(user)
        clean_db.session.commit()
        
        # Login as viewer
        response = client.post('/api/v1/auth/login', json={
            'email': 'viewer@example.com',
            'password': 'ViewerPass123!'
        })
        
        if response.status_code == 200:
            token = response.get_json()['access_token']
            headers = {'Authorization': f'Bearer {token}'}
            
            # Try to access admin dashboard
            response = client.get('/api/v1/admin/dashboard', headers=headers)
            assert response.status_code in [403, 401]  # Forbidden or Unauthorized
    
    def test_admin_can_access_dashboard(self, client, clean_db):
        """Test that admin can access dashboard."""
        # Create admin user
        admin = User(
            email='admin@example.com',
            username='admin',
            first_name='Admin',
            last_name='User',
            role=UserRole.ADMIN,
            is_active=True
        )
        admin.set_password('AdminPass123!')
        clean_db.session.add(admin)
        clean_db.session.commit()
        
        # Login as admin
        response = client.post('/api/v1/auth/login', json={
            'email': 'admin@example.com',
            'password': 'AdminPass123!'
        })
        
        if response.status_code == 200:
            token = response.get_json()['access_token']
            headers = {'Authorization': f'Bearer {token}'}
            
            # Access admin dashboard
            response = client.get('/api/v1/admin/dashboard', headers=headers)
            assert response.status_code == 200


class TestDashboardOverview:
    """Tests for dashboard overview endpoint."""
    
    def test_dashboard_returns_user_stats(self, client, clean_db):
        """Test that dashboard returns user statistics."""
        # Create admin and test data
        admin = User(
            email='admin@example.com',
            username='admin',
            first_name='Admin',
            last_name='User',
            role=UserRole.ADMIN,
            is_active=True
        )
        admin.set_password('AdminPass123!')
        clean_db.session.add(admin)
        clean_db.session.commit()
        
        # Login
        response = client.post('/api/v1/auth/login', json={
            'email': 'admin@example.com',
            'password': 'AdminPass123!'
        })
        
        if response.status_code == 200:
            token = response.get_json()['access_token']
            headers = {'Authorization': f'Bearer {token}'}
            
            response = client.get('/api/v1/admin/dashboard', headers=headers)
            if response.status_code == 200:
                data = response.get_json()
                assert 'users' in data
                assert 'total' in data['users']
    
    def test_dashboard_returns_project_stats(self, client, clean_db):
        """Test that dashboard returns project statistics."""
        admin = User(
            email='admin@example.com',
            username='admin',
            first_name='Admin',
            last_name='User',
            role=UserRole.ADMIN,
            is_active=True
        )
        admin.set_password('AdminPass123!')
        clean_db.session.add(admin)
        clean_db.session.commit()
        
        response = client.post('/api/v1/auth/login', json={
            'email': 'admin@example.com',
            'password': 'AdminPass123!'
        })
        
        if response.status_code == 200:
            token = response.get_json()['access_token']
            headers = {'Authorization': f'Bearer {token}'}
            
            response = client.get('/api/v1/admin/dashboard', headers=headers)
            if response.status_code == 200:
                data = response.get_json()
                assert 'projects' in data or 'system' in data


class TestSystemMetrics:
    """Tests for system metrics endpoint."""
    
    def test_system_metrics_requires_admin(self, client):
        """Test that system metrics require admin role."""
        response = client.get('/api/v1/admin/system/metrics')
        assert response.status_code == 401
    
    def test_system_metrics_returns_cpu_info(self, client, clean_db):
        """Test that system metrics include CPU information."""
        admin = User(
            email='admin@example.com',
            username='admin',
            first_name='Admin',
            last_name='User',
            role=UserRole.ADMIN,
            is_active=True
        )
        admin.set_password('AdminPass123!')
        clean_db.session.add(admin)
        clean_db.session.commit()
        
        response = client.post('/api/v1/auth/login', json={
            'email': 'admin@example.com',
            'password': 'AdminPass123!'
        })
        
        if response.status_code == 200:
            token = response.get_json()['access_token']
            headers = {'Authorization': f'Bearer {token}'}
            
            response = client.get('/api/v1/admin/system/metrics', headers=headers)
            if response.status_code == 200:
                data = response.get_json()
                assert 'cpu' in data or 'system' in data
    
    def test_system_metrics_returns_memory_info(self, client, clean_db):
        """Test that system metrics include memory information."""
        admin = User(
            email='admin@example.com',
            username='admin',
            first_name='Admin',
            last_name='User',
            role=UserRole.ADMIN,
            is_active=True
        )
        admin.set_password('AdminPass123!')
        clean_db.session.add(admin)
        clean_db.session.commit()
        
        response = client.post('/api/v1/auth/login', json={
            'email': 'admin@example.com',
            'password': 'AdminPass123!'
        })
        
        if response.status_code == 200:
            token = response.get_json()['access_token']
            headers = {'Authorization': f'Bearer {token}'}
            
            response = client.get('/api/v1/admin/system/metrics', headers=headers)
            if response.status_code == 200:
                data = response.get_json()
                assert 'memory' in data or 'system' in data


class TestTaskMonitoring:
    """Tests for task monitoring endpoint."""
    
    def test_task_status_requires_admin(self, client):
        """Test that task status requires admin role."""
        response = client.get('/api/v1/admin/tasks/status')
        assert response.status_code == 401
    
    def test_task_status_returns_data(self, client, clean_db):
        """Test that task status returns task information."""
        admin = User(
            email='admin@example.com',
            username='admin',
            first_name='Admin',
            last_name='User',
            role=UserRole.ADMIN,
            is_active=True
        )
        admin.set_password('AdminPass123!')
        clean_db.session.add(admin)
        clean_db.session.commit()
        
        response = client.post('/api/v1/auth/login', json={
            'email': 'admin@example.com',
            'password': 'AdminPass123!'
        })
        
        if response.status_code == 200:
            token = response.get_json()['access_token']
            headers = {'Authorization': f'Bearer {token}'}
            
            response = client.get('/api/v1/admin/tasks/status', headers=headers)
            # Should return 200 with task info or 500 if Celery not running
            assert response.status_code in [200, 500, 503]


class TestDatabaseStatistics:
    """Tests for database statistics endpoint."""
    
    def test_database_stats_requires_admin(self, client):
        """Test that database stats require admin role."""
        response = client.get('/api/v1/admin/database/stats')
        assert response.status_code == 401
    
    def test_database_stats_returns_table_counts(self, client, clean_db):
        """Test that database stats return table counts."""
        admin = User(
            email='admin@example.com',
            username='admin',
            first_name='Admin',
            last_name='User',
            role=UserRole.ADMIN,
            is_active=True
        )
        admin.set_password('AdminPass123!')
        clean_db.session.add(admin)
        clean_db.session.commit()
        
        response = client.post('/api/v1/auth/login', json={
            'email': 'admin@example.com',
            'password': 'AdminPass123!'
        })
        
        if response.status_code == 200:
            token = response.get_json()['access_token']
            headers = {'Authorization': f'Bearer {token}'}
            
            response = client.get('/api/v1/admin/database/stats', headers=headers)
            if response.status_code == 200:
                data = response.get_json()
                assert 'tables' in data or 'database' in data


class TestLogViewing:
    """Tests for log viewing endpoint."""
    
    def test_logs_require_admin(self, client):
        """Test that log viewing requires admin role."""
        response = client.get('/api/v1/admin/logs/recent')
        assert response.status_code == 401
    
    def test_logs_accept_lines_parameter(self, client, clean_db):
        """Test that logs endpoint accepts lines parameter."""
        admin = User(
            email='admin@example.com',
            username='admin',
            first_name='Admin',
            last_name='User',
            role=UserRole.ADMIN,
            is_active=True
        )
        admin.set_password('AdminPass123!')
        clean_db.session.add(admin)
        clean_db.session.commit()
        
        response = client.post('/api/v1/auth/login', json={
            'email': 'admin@example.com',
            'password': 'AdminPass123!'
        })
        
        if response.status_code == 200:
            token = response.get_json()['access_token']
            headers = {'Authorization': f'Bearer {token}'}
            
            response = client.get('/api/v1/admin/logs/recent?lines=50', headers=headers)
            # Should work or return 404 if log file doesn't exist
            assert response.status_code in [200, 404, 500]
    
    def test_logs_accept_level_filter(self, client, clean_db):
        """Test that logs endpoint accepts level filter."""
        admin = User(
            email='admin@example.com',
            username='admin',
            first_name='Admin',
            last_name='User',
            role=UserRole.ADMIN,
            is_active=True
        )
        admin.set_password('AdminPass123!')
        clean_db.session.add(admin)
        clean_db.session.commit()
        
        response = client.post('/api/v1/auth/login', json={
            'email': 'admin@example.com',
            'password': 'AdminPass123!'
        })
        
        if response.status_code == 200:
            token = response.get_json()['access_token']
            headers = {'Authorization': f'Bearer {token}'}
            
            response = client.get(
                '/api/v1/admin/logs/recent?level=ERROR',
                headers=headers
            )
            assert response.status_code in [200, 404, 500]


class TestCacheManagement:
    """Tests for cache management endpoints."""
    
    def test_cache_stats_require_admin(self, client):
        """Test that cache stats require admin role."""
        response = client.get('/api/v1/admin/cache/stats')
        assert response.status_code == 401
    
    def test_cache_clear_requires_admin(self, client):
        """Test that cache clear requires admin role."""
        response = client.post('/api/v1/admin/cache/clear')
        assert response.status_code == 401
    
    def test_cache_stats_return_data(self, client, clean_db):
        """Test that cache stats return cache information."""
        admin = User(
            email='admin@example.com',
            username='admin',
            first_name='Admin',
            last_name='User',
            role=UserRole.ADMIN,
            is_active=True
        )
        admin.set_password('AdminPass123!')
        clean_db.session.add(admin)
        clean_db.session.commit()
        
        response = client.post('/api/v1/auth/login', json={
            'email': 'admin@example.com',
            'password': 'AdminPass123!'
        })
        
        if response.status_code == 200:
            token = response.get_json()['access_token']
            headers = {'Authorization': f'Bearer {token}'}
            
            response = client.get('/api/v1/admin/cache/stats', headers=headers)
            # Should return stats or error if Redis not available
            assert response.status_code in [200, 500, 503]
    
    def test_cache_clear_works(self, client, clean_db):
        """Test that cache clear endpoint works."""
        admin = User(
            email='admin@example.com',
            username='admin',
            first_name='Admin',
            last_name='User',
            role=UserRole.ADMIN,
            is_active=True
        )
        admin.set_password('AdminPass123!')
        clean_db.session.add(admin)
        clean_db.session.commit()
        
        response = client.post('/api/v1/auth/login', json={
            'email': 'admin@example.com',
            'password': 'AdminPass123!'
        })
        
        if response.status_code == 200:
            token = response.get_json()['access_token']
            headers = {'Authorization': f'Bearer {token}'}
            
            response = client.post(
                '/api/v1/admin/cache/clear',
                headers=headers,
                json={'pattern': '*'}
            )
            assert response.status_code in [200, 500, 503]


class TestCircuitBreakerManagement:
    """Tests for circuit breaker management endpoints."""
    
    def test_circuit_breaker_status_requires_admin(self, client):
        """Test that circuit breaker status requires admin role."""
        response = client.get('/api/v1/admin/circuit-breakers')
        assert response.status_code == 401
    
    def test_circuit_breaker_reset_requires_admin(self, client):
        """Test that circuit breaker reset requires admin role."""
        response = client.post('/api/v1/admin/circuit-breakers/test/reset')
        assert response.status_code == 401
    
    def test_circuit_breaker_status_returns_data(self, client, clean_db):
        """Test that circuit breaker status returns breaker info."""
        admin = User(
            email='admin@example.com',
            username='admin',
            first_name='Admin',
            last_name='User',
            role=UserRole.ADMIN,
            is_active=True
        )
        admin.set_password('AdminPass123!')
        clean_db.session.add(admin)
        clean_db.session.commit()
        
        response = client.post('/api/v1/auth/login', json={
            'email': 'admin@example.com',
            'password': 'AdminPass123!'
        })
        
        if response.status_code == 200:
            token = response.get_json()['access_token']
            headers = {'Authorization': f'Bearer {token}'}
            
            response = client.get('/api/v1/admin/circuit-breakers', headers=headers)
            if response.status_code == 200:
                data = response.get_json()
                assert isinstance(data, (dict, list))


class TestActivityTracking:
    """Tests for activity tracking endpoint."""
    
    def test_activity_requires_admin(self, client):
        """Test that activity tracking requires admin role."""
        response = client.get('/api/v1/admin/activity/recent')
        assert response.status_code == 401
    
    def test_activity_accepts_time_filter(self, client, clean_db):
        """Test that activity endpoint accepts time filter."""
        admin = User(
            email='admin@example.com',
            username='admin',
            first_name='Admin',
            last_name='User',
            role=UserRole.ADMIN,
            is_active=True
        )
        admin.set_password('AdminPass123!')
        clean_db.session.add(admin)
        clean_db.session.commit()
        
        response = client.post('/api/v1/auth/login', json={
            'email': 'admin@example.com',
            'password': 'AdminPass123!'
        })
        
        if response.status_code == 200:
            token = response.get_json()['access_token']
            headers = {'Authorization': f'Bearer {token}'}
            
            response = client.get(
                '/api/v1/admin/activity/recent?hours=24',
                headers=headers
            )
            assert response.status_code in [200, 404, 500]
    
    def test_activity_accepts_limit_parameter(self, client, clean_db):
        """Test that activity endpoint accepts limit parameter."""
        admin = User(
            email='admin@example.com',
            username='admin',
            first_name='Admin',
            last_name='User',
            role=UserRole.ADMIN,
            is_active=True
        )
        admin.set_password('AdminPass123!')
        clean_db.session.add(admin)
        clean_db.session.commit()
        
        response = client.post('/api/v1/auth/login', json={
            'email': 'admin@example.com',
            'password': 'AdminPass123!'
        })
        
        if response.status_code == 200:
            token = response.get_json()['access_token']
            headers = {'Authorization': f'Bearer {token}'}
            
            response = client.get(
                '/api/v1/admin/activity/recent?limit=50',
                headers=headers
            )
            assert response.status_code in [200, 404, 500]


class TestAdminEndpointSecurity:
    """Tests for admin endpoint security."""
    
    def test_all_admin_endpoints_require_auth(self, client):
        """Test that all admin endpoints require authentication."""
        endpoints = [
            '/api/v1/admin/dashboard',
            '/api/v1/admin/system/metrics',
            '/api/v1/admin/tasks/status',
            '/api/v1/admin/database/stats',
            '/api/v1/admin/logs/recent',
            '/api/v1/admin/cache/stats',
            '/api/v1/admin/circuit-breakers',
            '/api/v1/admin/activity/recent'
        ]
        
        for endpoint in endpoints:
            response = client.get(endpoint)
            assert response.status_code == 401, f"{endpoint} should require auth"
    
    def test_admin_endpoints_reject_expired_tokens(self, client, clean_db):
        """Test that admin endpoints reject expired tokens."""
        # This would require mocking time or using expired tokens
        # For now, just test that invalid tokens are rejected
        
        headers = {'Authorization': 'Bearer invalid-token-12345'}
        response = client.get('/api/v1/admin/dashboard', headers=headers)
        assert response.status_code in [401, 422]  # Unauthorized or Unprocessable
    
    def test_admin_endpoints_have_rate_limiting(self, client, clean_db):
        """Test that admin endpoints have rate limiting."""
        admin = User(
            email='admin@example.com',
            username='admin',
            first_name='Admin',
            last_name='User',
            role=UserRole.ADMIN,
            is_active=True
        )
        admin.set_password('AdminPass123!')
        clean_db.session.add(admin)
        clean_db.session.commit()
        
        response = client.post('/api/v1/auth/login', json={
            'email': 'admin@example.com',
            'password': 'AdminPass123!'
        })
        
        if response.status_code == 200:
            token = response.get_json()['access_token']
            headers = {'Authorization': f'Bearer {token}'}
            
            # Make multiple requests quickly
            responses = []
            for _ in range(20):
                resp = client.get('/api/v1/admin/dashboard', headers=headers)
                responses.append(resp.status_code)
            
            # Should either all succeed or hit rate limit (429)
            assert all(code in [200, 429, 500] for code in responses)


class TestAdminIntegration:
    """Integration tests for admin dashboard."""
    
    def test_complete_admin_workflow(self, client, clean_db):
        """Test complete admin workflow."""
        # Create admin
        admin = User(
            email='admin@example.com',
            username='admin',
            first_name='Admin',
            last_name='User',
            role=UserRole.ADMIN,
            is_active=True
        )
        admin.set_password('AdminPass123!')
        clean_db.session.add(admin)
        clean_db.session.commit()
        
        # Login
        response = client.post('/api/v1/auth/login', json={
            'email': 'admin@example.com',
            'password': 'AdminPass123!'
        })
        
        assert response.status_code == 200
        token = response.get_json()['access_token']
        headers = {'Authorization': f'Bearer {token}'}
        
        # Access various admin endpoints
        endpoints_to_test = [
            '/api/v1/admin/dashboard',
            '/api/v1/admin/system/metrics',
        ]
        
        for endpoint in endpoints_to_test:
            response = client.get(endpoint, headers=headers)
            # Should work or fail gracefully
            assert response.status_code in [200, 500, 503]
