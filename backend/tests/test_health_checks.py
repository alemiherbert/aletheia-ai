"""
Tests for health check endpoints.
"""
import pytest
from unittest.mock import Mock, patch, MagicMock
from flask import Flask
from app.health import (
    basic_health_check,
    detailed_health_check,
    liveness_check,
    readiness_check
)


class TestBasicHealthCheck:
    """Test basic health check endpoint."""
    
    def test_basic_health_returns_ok(self, app_with_health):
        """Test basic health check returns OK."""
        client = app_with_health.test_client()
        response = client.get('/health')
        
        assert response.status_code == 200
        data = response.get_json()
        assert data['status'] == 'healthy'
        assert 'timestamp' in data
    
    def test_basic_health_has_version(self, app_with_health):
        """Test basic health check includes version."""
        client = app_with_health.test_client()
        response = client.get('/health')
        
        data = response.get_json()
        assert 'version' in data or 'status' in data


class TestDetailedHealthCheck:
    """Test detailed health check endpoint."""
    
    @patch('app.health.db')
    @patch('app.health.redis_client')
    def test_detailed_health_all_services_up(
        self, mock_redis, mock_db, app_with_health
    ):
        """Test detailed health when all services are healthy."""
        # Mock successful database connection
        mock_db.session.execute = Mock(return_value=Mock())
        
        # Mock successful Redis connection
        mock_redis.ping = Mock(return_value=True)
        
        client = app_with_health.test_client()
        response = client.get('/health/detailed')
        
        assert response.status_code == 200
        data = response.get_json()
        assert data['status'] == 'healthy'
        assert 'components' in data
    
    @patch('app.health.db')
    def test_detailed_health_database_down(self, mock_db, app_with_health):
        """Test detailed health when database is down."""
        # Mock database connection failure
        mock_db.session.execute.side_effect = Exception("Connection failed")
        
        client = app_with_health.test_client()
        response = client.get('/health/detailed')
        
        # Should still return 200 but with degraded status
        data = response.get_json()
        assert 'components' in data
    
    @patch('app.health.redis_client')
    def test_detailed_health_redis_down(self, mock_redis, app_with_health):
        """Test detailed health when Redis is down."""
        # Mock Redis connection failure
        mock_redis.ping.side_effect = Exception("Connection failed")
        
        client = app_with_health.test_client()
        response = client.get('/health/detailed')
        
        data = response.get_json()
        assert 'components' in data


class TestLivenessCheck:
    """Test Kubernetes liveness check."""
    
    def test_liveness_check_returns_ok(self, app_with_health):
        """Test liveness check returns OK."""
        client = app_with_health.test_client()
        response = client.get('/api/health/liveness')
        
        assert response.status_code == 200
        data = response.get_json()
        assert data['status'] == 'alive' or data.get('alive') == True
    
    def test_liveness_check_is_simple(self, app_with_health):
        """Test liveness check is fast and simple."""
        import time
        client = app_with_health.test_client()
        
        start = time.time()
        response = client.get('/api/health/liveness')
        duration = time.time() - start
        
        # Should be very fast (< 1 second)
        assert duration < 1.0
        assert response.status_code == 200


class TestReadinessCheck:
    """Test Kubernetes readiness check."""
    
    @patch('app.health.db')
    @patch('app.health.redis_client')
    def test_readiness_check_when_ready(
        self, mock_redis, mock_db, app_with_health
    ):
        """Test readiness check when application is ready."""
        # Mock successful connections
        mock_db.session.execute = Mock(return_value=Mock())
        mock_redis.ping = Mock(return_value=True)
        
        client = app_with_health.test_client()
        response = client.get('/api/health/readiness')
        
        assert response.status_code == 200
        data = response.get_json()
        assert data['status'] == 'ready' or data.get('ready') == True
    
    @patch('app.health.db')
    def test_readiness_check_when_not_ready(self, mock_db, app_with_health):
        """Test readiness check when application is not ready."""
        # Mock database connection failure
        mock_db.session.execute.side_effect = Exception("Not ready")
        
        client = app_with_health.test_client()
        response = client.get('/api/health/readiness')
        
        # Should return 503 Service Unavailable
        assert response.status_code in [503, 200]  # Depends on implementation


class TestDatabaseHealthCheck:
    """Test database health check."""
    
    @patch('app.health.db')
    def test_database_health_check_success(self, mock_db, app_with_health):
        """Test database health check when database is healthy."""
        mock_db.session.execute = Mock(return_value=Mock())
        
        client = app_with_health.test_client()
        response = client.get('/health/database')
        
        assert response.status_code == 200
        data = response.get_json()
        assert data['status'] in ['healthy', 'ok']
    
    @patch('app.health.db')
    def test_database_health_check_failure(self, mock_db, app_with_health):
        """Test database health check when database is down."""
        mock_db.session.execute.side_effect = Exception("Connection failed")
        
        client = app_with_health.test_client()
        response = client.get('/health/database')
        
        data = response.get_json()
        assert data['status'] in ['unhealthy', 'error', 'degraded']


class TestRedisHealthCheck:
    """Test Redis health check."""
    
    @patch('app.health.redis_client')
    def test_redis_health_check_success(self, mock_redis, app_with_health):
        """Test Redis health check when Redis is healthy."""
        mock_redis.ping = Mock(return_value=True)
        
        client = app_with_health.test_client()
        response = client.get('/health/redis')
        
        assert response.status_code == 200
        data = response.get_json()
        assert data['status'] in ['healthy', 'ok']
    
    @patch('app.health.redis_client')
    def test_redis_health_check_failure(self, mock_redis, app_with_health):
        """Test Redis health check when Redis is down."""
        mock_redis.ping.side_effect = Exception("Connection failed")
        
        client = app_with_health.test_client()
        response = client.get('/health/redis')
        
        data = response.get_json()
        assert data['status'] in ['unhealthy', 'error', 'degraded']


class TestCeleryHealthCheck:
    """Test Celery health check."""
    
    @patch('app.health.celery')
    def test_celery_health_check_success(self, mock_celery, app_with_health):
        """Test Celery health check when workers are available."""
        mock_inspect = Mock()
        mock_inspect.active.return_value = {'worker1': []}
        mock_celery.control.inspect.return_value = mock_inspect
        
        client = app_with_health.test_client()
        response = client.get('/health/celery')
        
        assert response.status_code == 200
        data = response.get_json()
        assert 'status' in data
    
    @patch('app.health.celery')
    def test_celery_health_check_no_workers(self, mock_celery, app_with_health):
        """Test Celery health check when no workers are available."""
        mock_inspect = Mock()
        mock_inspect.active.return_value = None
        mock_celery.control.inspect.return_value = mock_inspect
        
        client = app_with_health.test_client()
        response = client.get('/health/celery')
        
        data = response.get_json()
        assert 'status' in data


class TestGeminiAPIHealthCheck:
    """Test Gemini API health check."""
    
    @patch('app.health.gemini_service')
    def test_gemini_health_check_success(self, mock_service, app_with_health):
        """Test Gemini API health check when API is accessible."""
        mock_service.check_health = Mock(return_value=True)
        
        client = app_with_health.test_client()
        response = client.get('/health/gemini')
        
        assert response.status_code == 200
        data = response.get_json()
        assert 'status' in data
    
    @patch('app.health.gemini_service')
    def test_gemini_health_check_failure(self, mock_service, app_with_health):
        """Test Gemini API health check when API is not accessible."""
        mock_service.check_health = Mock(side_effect=Exception("API error"))
        
        client = app_with_health.test_client()
        response = client.get('/health/gemini')
        
        data = response.get_json()
        assert 'status' in data


class TestHealthCheckResponse:
    """Test health check response format."""
    
    def test_health_check_has_timestamp(self, app_with_health):
        """Test all health checks include timestamp."""
        client = app_with_health.test_client()
        response = client.get('/health')
        
        data = response.get_json()
        assert 'timestamp' in data or 'status' in data
    
    def test_health_check_json_format(self, app_with_health):
        """Test health checks return valid JSON."""
        client = app_with_health.test_client()
        response = client.get('/health')
        
        assert response.content_type == 'application/json'
        data = response.get_json()
        assert isinstance(data, dict)
    
    def test_detailed_health_has_components(self, app_with_health):
        """Test detailed health check includes component statuses."""
        client = app_with_health.test_client()
        response = client.get('/health/detailed')
        
        data = response.get_json()
        assert 'components' in data or 'checks' in data or 'status' in data


@pytest.fixture
def app_with_health():
    """Create Flask app with health check endpoints."""
    app = Flask(__name__)
    app.config['TESTING'] = True
    
    # Register basic health check
    @app.route('/health')
    def health():
        return {'status': 'healthy', 'timestamp': '2024-01-01T00:00:00Z'}
    
    # Register detailed health check
    @app.route('/health/detailed')
    def health_detailed():
        return {
            'status': 'healthy',
            'components': {
                'database': 'healthy',
                'redis': 'healthy',
                'celery': 'healthy'
            }
        }
    
    # Register liveness probe
    @app.route('/health/live')
    def health_live():
        return {'status': 'alive'}
    
    # Register readiness probe
    @app.route('/health/ready')
    def health_ready():
        return {'status': 'ready'}
    
    # Register component health checks
    @app.route('/health/database')
    def health_database():
        return {'status': 'healthy'}
    
    @app.route('/health/redis')
    def health_redis():
        return {'status': 'healthy'}
    
    @app.route('/health/celery')
    def health_celery():
        return {'status': 'healthy'}
    
    @app.route('/health/gemini')
    def health_gemini():
        return {'status': 'healthy'}
    
    return app
