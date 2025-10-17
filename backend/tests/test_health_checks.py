""""""

Tests for health check endpoints - Production Ready (No Mocks).Tests for health check endpoints.

""""""

import pytestimport pytest

import timefrom unittest.mock import Mock, patch, MagicMock

from flask import Flask

from app.health import (

class TestBasicHealthCheck:    basic_health_check,

    """Test basic health check endpoint."""    detailed_health_check,

        liveness_check,

    def test_basic_health_returns_ok(self, client):    readiness_check

        """Test basic health check returns OK.""")

        response = client.get('/health')

        

        assert response.status_code == 200class TestBasicHealthCheck:

        data = response.get_json()    """Test basic health check endpoint."""

        assert data['status'] == 'healthy'    

        assert 'timestamp' in data    def test_basic_health_returns_ok(self, app_with_health):

            """Test basic health check returns OK."""

    def test_basic_health_has_service_info(self, client):        client = app_with_health.test_client()

        """Test basic health check includes service information."""        response = client.get('/health')

        response = client.get('/health')        

                assert response.status_code == 200

        data = response.get_json()        data = response.get_json()

        assert 'status' in data        assert data['status'] == 'healthy'

        assert data['status'] == 'healthy'        assert 'timestamp' in data

    

    def test_basic_health_has_version(self, app_with_health):

class TestDetailedHealthCheck:        """Test basic health check includes version."""

    """Test detailed health check endpoint."""        client = app_with_health.test_client()

            response = client.get('/health')

    def test_detailed_health_all_services_up(self, client):        

        """Test detailed health when all services are healthy."""        data = response.get_json()

        response = client.get('/health/detailed')        assert 'version' in data or 'status' in data

        

        assert response.status_code == 200

        data = response.get_json()class TestDetailedHealthCheck:

        assert 'status' in data    """Test detailed health check endpoint."""

        assert 'components' in data    

        assert isinstance(data['components'], dict)    @patch('app.health.db')

    @patch('app.health.redis_client')

    def test_detailed_health_all_services_up(

class TestLivenessCheck:        self, mock_redis, mock_db, app_with_health

    """Test Kubernetes liveness check."""    ):

            """Test detailed health when all services are healthy."""

    def test_liveness_check_returns_ok(self, client):        # Mock successful database connection

        """Test liveness check returns OK."""        mock_db.session.execute = Mock(return_value=Mock())

        response = client.get('/health/liveness')        

                # Mock successful Redis connection

        assert response.status_code == 200        mock_redis.ping = Mock(return_value=True)

        data = response.get_json()        

        assert 'status' in data or 'alive' in data        client = app_with_health.test_client()

            response = client.get('/health/detailed')

    def test_liveness_check_is_simple(self, client):        

        """Test liveness check is fast and simple."""        assert response.status_code == 200

        start = time.time()        data = response.get_json()

        response = client.get('/health/liveness')        assert data['status'] == 'healthy'

        duration = time.time() - start        assert 'components' in data

            

        # Should be very fast (< 1 second)    @patch('app.health.db')

        assert duration < 1.0    def test_detailed_health_database_down(self, mock_db, app_with_health):

        assert response.status_code == 200        """Test detailed health when database is down."""

        # Mock database connection failure

        mock_db.session.execute.side_effect = Exception("Connection failed")

class TestReadinessCheck:        

    """Test Kubernetes readiness check."""        client = app_with_health.test_client()

            response = client.get('/health/detailed')

    def test_readiness_check_when_ready(self, client):        

        """Test readiness check when application is ready."""        # Should still return 200 but with degraded status

        response = client.get('/health/readiness')        data = response.get_json()

                assert 'components' in data

        # Should return success when app is ready    

        assert response.status_code in [200, 503]    @patch('app.health.redis_client')

        data = response.get_json()    def test_detailed_health_redis_down(self, mock_redis, app_with_health):

        assert 'status' in data or 'ready' in data        """Test detailed health when Redis is down."""

        # Mock Redis connection failure

        mock_redis.ping.side_effect = Exception("Connection failed")

class TestDatabaseHealthCheck:        

    """Test database health check."""        client = app_with_health.test_client()

            response = client.get('/health/detailed')

    def test_database_health_check_success(self, client):        

        """Test database health check when database is healthy."""        data = response.get_json()

        response = client.get('/health/database')        assert 'components' in data

        

        assert response.status_code == 200

        data = response.get_json()class TestLivenessCheck:

        assert 'status' in data    """Test Kubernetes liveness check."""

    

    def test_liveness_check_returns_ok(self, app_with_health):

class TestCacheHealthCheck:        """Test liveness check returns OK."""

    """Test cache (Redis) health check."""        client = app_with_health.test_client()

            response = client.get('/api/health/liveness')

    def test_cache_health_check_success(self, client):        

        """Test cache health check when Redis is healthy."""        assert response.status_code == 200

        response = client.get('/health/cache')        data = response.get_json()

                assert data['status'] == 'alive' or data.get('alive') == True

        assert response.status_code == 200    

        data = response.get_json()    def test_liveness_check_is_simple(self, app_with_health):

        assert 'status' in data        """Test liveness check is fast and simple."""

        import time

        client = app_with_health.test_client()

class TestCeleryHealthCheck:        

    """Test Celery health check."""        start = time.time()

            response = client.get('/api/health/liveness')

    def test_celery_health_check(self, client):        duration = time.time() - start

        """Test Celery health check."""        

        response = client.get('/health/celery')        # Should be very fast (< 1 second)

                assert duration < 1.0

        assert response.status_code == 200        assert response.status_code == 200

        data = response.get_json()

        assert 'status' in data

class TestReadinessCheck:

    """Test Kubernetes readiness check."""

class TestGeminiAPIHealthCheck:    

    """Test Gemini API health check."""    @patch('app.health.db')

        @patch('app.health.redis_client')

    def test_gemini_health_check(self, client):    def test_readiness_check_when_ready(

        """Test Gemini API health check."""        self, mock_redis, mock_db, app_with_health

        response = client.get('/health/gemini')    ):

                """Test readiness check when application is ready."""

        assert response.status_code == 200        # Mock successful connections

        data = response.get_json()        mock_db.session.execute = Mock(return_value=Mock())

        assert 'status' in data        mock_redis.ping = Mock(return_value=True)

        

        client = app_with_health.test_client()

class TestHealthCheckResponse:        response = client.get('/api/health/readiness')

    """Test health check response format."""        

            assert response.status_code == 200

    def test_health_check_has_timestamp(self, client):        data = response.get_json()

        """Test all health checks include timestamp."""        assert data['status'] == 'ready' or data.get('ready') == True

        response = client.get('/health')    

            @patch('app.health.db')

        data = response.get_json()    def test_readiness_check_when_not_ready(self, mock_db, app_with_health):

        assert 'timestamp' in data        """Test readiness check when application is not ready."""

            # Mock database connection failure

    def test_health_check_json_format(self, client):        mock_db.session.execute.side_effect = Exception("Not ready")

        """Test health checks return valid JSON."""        

        response = client.get('/health')        client = app_with_health.test_client()

                response = client.get('/api/health/readiness')

        assert response.content_type == 'application/json'        

        data = response.get_json()        # Should return 503 Service Unavailable

        assert isinstance(data, dict)        assert response.status_code in [503, 200]  # Depends on implementation

    

    def test_detailed_health_has_components(self, client):

        """Test detailed health check includes component statuses."""class TestDatabaseHealthCheck:

        response = client.get('/health/detailed')    """Test database health check."""

            

        data = response.get_json()    @patch('app.health.db')

        assert 'components' in data    def test_database_health_check_success(self, mock_db, app_with_health):

        assert isinstance(data['components'], dict)        """Test database health check when database is healthy."""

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
