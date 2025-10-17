"""
Test configuration and fixtures.
"""
import os
import tempfile
import pytest
import uuid
from flask import Flask
from datetime import datetime

from app import create_app, db
from app.models import User, Project, Report, UserRole, ProjectStatus, ReportStatus


@pytest.fixture(scope='session')
def app():
    """Create and configure a test Flask application."""
    # Use in-memory database for testing (fast and isolated)
    # Can override with TEST_DATABASE_URL environment variable if needed
    test_config = {
        'TESTING': True,
        'SQLALCHEMY_DATABASE_URI': os.environ.get('TEST_DATABASE_URL', 'sqlite:///:memory:'),
        'SQLALCHEMY_TRACK_MODIFICATIONS': False,
        'WTF_CSRF_ENABLED': False,
        'JWT_SECRET_KEY': 'test-jwt-secret-key',
        'UPLOAD_FOLDER': tempfile.mkdtemp(),
        'SECRET_KEY': 'test-secret-key'
    }
    
    app = create_app('testing')
    app.config.update(test_config)
    
    with app.app_context():
        db.create_all()
        yield app
        
        # Cleanup
        db.drop_all()


@pytest.fixture
def client(app):
    """Create a test client."""
    return app.test_client()


@pytest.fixture
def runner(app):
    """Create a test CLI runner."""
    return app.test_cli_runner()


@pytest.fixture
def auth_headers(client):
    """Get authentication headers for testing."""
    # Create a test user and get JWT token
    user = create_test_user()
    
    response = client.post('/api/v1/auth/login', json={
        'email': user.email,
        'password': 'TestPassword123!'
    })
    
    if response.status_code == 200:
        token = response.get_json()['access_token']
        return {'Authorization': f'Bearer {token}'}
    
    return {}


@pytest.fixture(scope='function')
def clean_db(app):
    """Provide a clean database for each test."""
    with app.app_context():
        # Clear all tables
        db.session.execute(db.text('DELETE FROM audit_logs'))
        db.session.execute(db.text('DELETE FROM rule_results'))
        db.session.execute(db.text('DELETE FROM compliance_results'))
        db.session.execute(db.text('DELETE FROM reports'))
        db.session.execute(db.text('DELETE FROM projects'))
        db.session.execute(db.text('DELETE FROM users'))
        db.session.commit()
        yield db


def create_test_user(**kwargs):
    """Create a test user with default values."""
    # Generate unique username and email if not provided
    unique_suffix = str(uuid.uuid4())[:8]
    defaults = {
        'email': kwargs.get('email', f'test-{unique_suffix}@example.com'),
        'username': kwargs.get('username', f'testuser-{unique_suffix}'),
        'first_name': 'Test',
        'last_name': 'User',
        'role': UserRole.VIEWER,
        'is_active': True
    }
    defaults.update(kwargs)
    
    user = User(**defaults)
    user.set_password('TestPassword123!')
    
    db.session.add(user)
    db.session.commit()
    return user


def create_test_project(owner_id, **kwargs):
    """Create a test project with default values."""
    # Generate unique project code if not provided
    unique_suffix = str(uuid.uuid4())[:8].upper()
    defaults = {
        'name': 'Test Project',
        'description': 'A test mining project',
        'project_code': kwargs.get('project_code', f'TEST-{unique_suffix}'),
        'status': ProjectStatus.ACTIVE,
        'mineral_type': 'gold',
        'location': 'Test Location',
        'owner_id': owner_id
    }
    defaults.update(kwargs)
    
    project = Project(**defaults)
    db.session.add(project)
    db.session.commit()
    return project


def create_test_report(project_id, uploaded_by, **kwargs):
    """Create a test report with default values."""
    defaults = {
        'title': 'Test Report',
        'filename': 'test_report.pdf',
        'file_path': '/test/path/test_report.pdf',
        'file_size': 1024000,
        'mime_type': 'application/pdf',
        'status': ReportStatus.UPLOADED,
        'project_id': project_id,
        'uploaded_by': uploaded_by,
        'page_count': 10
    }
    defaults.update(kwargs)
    
    report = Report(**defaults)
    db.session.add(report)
    db.session.commit()
    return report


@pytest.fixture(autouse=True)
def clear_cache_before_test(app):
    """Clear cache before each test."""
    with app.app_context():
        try:
            from app.utils.caching import cache
            cache.clear()
        except Exception:
            pass  # Cache might not be available
    yield


@pytest.fixture
def app_with_health(app):
    """Provide app with health check blueprint registered."""
    return app


@pytest.fixture
def mock_redis():
    """Mock Redis client for testing."""
    redis_mock = MagicMock()
    redis_mock.ping.return_value = True
    redis_mock.get.return_value = None
    redis_mock.set.return_value = True
    redis_mock.delete.return_value = 1
    redis_mock.exists.return_value = False
    redis_mock.ttl.return_value = -1
    redis_mock.keys.return_value = []
    return redis_mock


@pytest.fixture
def mock_cache():
    """Mock Flask-Caching for testing."""
    cache_mock = MagicMock()
    cache_mock.get.return_value = None
    cache_mock.set.return_value = True
    cache_mock.delete.return_value = True
    cache_mock.clear.return_value = True
    return cache_mock


@pytest.fixture
def mock_celery():
    """Mock Celery app for testing."""
    celery_mock = MagicMock()
    celery_mock.send_task.return_value = MagicMock(id='test-task-id')
    
    # Mock task result
    task_result = MagicMock()
    task_result.ready.return_value = False
    task_result.successful.return_value = False
    task_result.get.return_value = {'status': 'pending'}
    celery_mock.AsyncResult.return_value = task_result
    
    return celery_mock


@pytest.fixture
def mock_gemini_service():
    """Mock Gemini AI service for testing."""
    gemini_mock = MagicMock()
    gemini_mock.analyze_document.return_value = {
        'findings': ['Finding 1', 'Finding 2'],
        'compliance_score': 95,
        'risks': ['Risk 1'],
        'recommendations': ['Recommendation 1']
    }
    gemini_mock.check_health.return_value = True
    return gemini_mock


@pytest.fixture
def mock_circuit_breaker():
    """Mock circuit breaker for testing."""
    breaker_mock = MagicMock()
    breaker_mock.is_closed.return_value = True
    breaker_mock.is_open.return_value = False
    breaker_mock.is_half_open.return_value = False
    breaker_mock.call.return_value = {'status': 'success'}
    return breaker_mock


@pytest.fixture(autouse=True)
def clear_cache_before_test(app):
    """Clear cache before each test."""
    with app.app_context():
        try:
            from app.utils.caching import cache
            cache.clear()
        except Exception:
            pass  # Cache might not be available
    yield


@pytest.fixture
def mock_limiter():
    """Mock Flask-Limiter for testing."""
    limiter_mock = MagicMock()
    limiter_mock.limit.return_value = lambda f: f  # Return decorator that does nothing
    return limiter_mock


@pytest.fixture
def app_with_mocked_services(app, mock_redis, mock_cache, mock_celery, mock_gemini_service):
    """Create app with all external services mocked."""
    with app.app_context():
        with patch('app.extensions.redis_client', mock_redis), \
             patch('app.extensions.cache', mock_cache), \
             patch('app.extensions.celery', mock_celery), \
             patch('app.compliance.gemini_service', mock_gemini_service):
            yield app


@pytest.fixture
def app_with_limiter():
    """Create a test app with rate limiter enabled."""
    from flask import Flask
    from app.utils.rate_limiter import limiter, init_rate_limiter
    
    test_app = Flask(__name__)
    test_app.config['TESTING'] = True
    test_app.config['RATE_LIMIT_ENABLED'] = True
    
    init_rate_limiter(test_app)
    
    return test_app, limiter


@pytest.fixture
def app_with_strict_limiter():
    """Create a test app with very strict rate limits for testing."""
    from flask import Flask
    from flask_limiter import Limiter
    from flask_limiter.util import get_remote_address
    
    test_app = Flask(__name__)
    test_app.config['TESTING'] = True
    test_app.config['RATE_LIMIT_ENABLED'] = True
    
    # Create a limiter with very low limits for testing
    strict_limiter = Limiter(
        app=test_app,
        key_func=get_remote_address,
        storage_uri="memory://",
        default_limits=["10 per day"],
        headers_enabled=True
    )
    
    return test_app, strict_limiter