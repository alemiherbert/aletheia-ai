"""
Configuration settings for the Aletheia AI Flask application.
"""
import os
import secrets
from datetime import timedelta


class Config:
    """Base configuration class."""
    
    # Basic Flask settings
    SECRET_KEY = os.environ.get('SECRET_KEY')
    if not SECRET_KEY:
        # Generate a secure random key for development only
        SECRET_KEY = secrets.token_urlsafe(32)
    DEBUG = False
    TESTING = False
    
    # Database configuration
    DATABASE_URL = os.environ.get('DATABASE_URL') or 'sqlite:///aletheia.db'
    SQLALCHEMY_DATABASE_URI = DATABASE_URL
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Engine options - SQLite doesn't support pool options
    _is_sqlite = SQLALCHEMY_DATABASE_URI.startswith('sqlite:///')
    if _is_sqlite:
        SQLALCHEMY_ENGINE_OPTIONS = {
            'pool_pre_ping': True,  # Verify connections before use
            'echo_pool': os.environ.get('DB_ECHO_POOL', 'false').lower() == 'true'  # Debug pool in dev
        }
    else:
        SQLALCHEMY_ENGINE_OPTIONS = {
            'pool_size': int(os.environ.get('DB_POOL_SIZE', 10)),  # Normal connection pool size
            'max_overflow': int(os.environ.get('DB_MAX_OVERFLOW', 20)),  # Max additional connections
            'pool_recycle': int(os.environ.get('DB_POOL_RECYCLE', 300)),  # Recycle connections after 5 min
            'pool_pre_ping': True,  # Verify connections before use
            'pool_timeout': int(os.environ.get('DB_POOL_TIMEOUT', 30)),  # Timeout waiting for connection
            'echo_pool': os.environ.get('DB_ECHO_POOL', 'false').lower() == 'true'  # Debug pool in dev
        }
    
    # Timeout configurations
    REQUEST_TIMEOUT = int(os.environ.get('REQUEST_TIMEOUT', 30))  # General request timeout
    DATABASE_TIMEOUT = int(os.environ.get('DATABASE_TIMEOUT', 30))  # Database query timeout
    GEMINI_TIMEOUT = int(os.environ.get('GEMINI_TIMEOUT', 60))  # AI API call timeout
    FILE_PROCESSING_TIMEOUT = int(os.environ.get('FILE_PROCESSING_TIMEOUT', 300))  # 5 min for files
    CACHE_TIMEOUT = int(os.environ.get('CACHE_TIMEOUT', 3600))  # 1 hour cache default
    
    # File upload settings
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50MB max file size
    UPLOAD_FOLDER = os.environ.get('UPLOAD_FOLDER') or 'uploads'
    ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx'}
    
    # JWT settings
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY')
    if not JWT_SECRET_KEY:
        # Use SECRET_KEY as fallback, or generate a new one
        JWT_SECRET_KEY = SECRET_KEY
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=1)
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=30)
    
    # PARC Rules configuration
    PARC_RULES_PATH = os.environ.get('PARC_RULES_PATH') or 'parc_rules'
    PARC_VERSION = '2023'
    
    # AI/ML settings
    AI_MODEL_PATH = os.environ.get('AI_MODEL_PATH') or 'models'
    PROCESSING_TIMEOUT = 300  # 5 minutes for document processing
    
    # Gemini API configuration
    GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY')
    GEMINI_MODEL = os.environ.get('GEMINI_MODEL') or 'gemini-2.5-flash'
    GEMINI_MAX_TOKENS = int(os.environ.get('GEMINI_MAX_TOKENS') or '8192')
    GEMINI_TEMPERATURE = float(os.environ.get('GEMINI_TEMPERATURE') or '0.1')
    GEMINI_THINKING_BUDGET = int(os.environ.get('GEMINI_THINKING_BUDGET') or '10000')
    
    # Logging
    LOG_LEVEL = os.environ.get('LOG_LEVEL') or 'INFO'
    LOG_FILE = os.environ.get('LOG_FILE') or 'aletheia.log'
    
    # CORS settings
    _cors_origins = os.environ.get('CORS_ORIGINS', '*')
    CORS_ORIGINS = [origin.strip() for origin in _cors_origins.split(',')]
    
    # Redis settings (for rate limiting, caching, and JWT blacklist)
    REDIS_URL = os.environ.get('REDIS_URL') or 'redis://localhost:6379/0'
    REDIS_HOST = os.environ.get('REDIS_HOST', 'localhost')
    REDIS_PORT = int(os.environ.get('REDIS_PORT', 6379))
    REDIS_DB = int(os.environ.get('REDIS_DB', 0))
    RATE_LIMIT_ENABLED = os.environ.get('RATE_LIMIT_ENABLED', 'true').lower() == 'true'
    
    # Caching settings
    CACHE_TYPE = 'redis' if REDIS_URL else 'simple'
    CACHE_REDIS_URL = REDIS_URL
    CACHE_DEFAULT_TIMEOUT = int(os.environ.get('CACHE_DEFAULT_TIMEOUT', '3600'))  # 1 hour
    CACHE_KEY_PREFIX = 'aletheia:'


class DevelopmentConfig(Config):
    """Development configuration."""
    DEBUG = True
    LOG_LEVEL = 'DEBUG'
    # Allow localhost in development
    CORS_ORIGINS = os.environ.get('CORS_ORIGINS', 'http://localhost:3000,http://localhost:5173').split(',')


class ProductionConfig(Config):
    """Production configuration - requires explicit environment variables."""
    DEBUG = False
    LOG_LEVEL = 'WARNING'
    
    # Get secrets from environment
    SECRET_KEY = os.environ.get('SECRET_KEY')
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY')
    
    # MUST be explicitly set via environment variable in production
    _cors_env = os.environ.get('CORS_ORIGINS', '')
    if _cors_env:
        CORS_ORIGINS = [origin.strip() for origin in _cors_env.split(',')]
    else:
        CORS_ORIGINS = []
    
    @classmethod
    def validate(cls):
        """Validate production configuration.
        
        Call this method when actually using production config to ensure
        all required environment variables are set.
        """
        if not cls.SECRET_KEY:
            raise ValueError(
                "SECRET_KEY environment variable must be set in production. "
                "Generate one with: python -c 'import secrets; print(secrets.token_urlsafe(32))'"
            )
        if not cls.JWT_SECRET_KEY:
            raise ValueError(
                "JWT_SECRET_KEY environment variable must be set in production. "
                "Generate one with: python -c 'import secrets; print(secrets.token_urlsafe(32))'"
            )


class TestingConfig(Config):
    """Testing configuration."""
    TESTING = True
    DEBUG = True  # Enable debug mode for better test error messages
    # Use in-memory database for fast testing, or local file if TEST_DATABASE_URL is set
    SQLALCHEMY_DATABASE_URI = os.environ.get('TEST_DATABASE_URL') or 'sqlite:///:memory:'
    WTF_CSRF_ENABLED = False
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(seconds=1)
    RATE_LIMIT_ENABLED = False  # Disable rate limiting in tests by default
    
    # Override engine options for testing (always SQLite in tests)
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_pre_ping': True,
        'echo_pool': False
    }


# Configuration mapping
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}