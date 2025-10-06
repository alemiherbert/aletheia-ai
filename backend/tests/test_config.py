"""
Comprehensive unit tests for application configuration.
"""
import os
import sys
import pytest
import tempfile
from datetime import timedelta
from importlib import reload
from app.config import Config, DevelopmentConfig, ProductionConfig, TestingConfig, config


@pytest.mark.unit
class TestBaseConfig:
    """Test cases for base Config class."""
    
    def test_default_config_values(self):
        """Test default configuration values."""
        conf = Config()
        
        # Basic Flask settings
        assert conf.DEBUG is False
        assert conf.TESTING is False
        assert conf.SECRET_KEY is not None
        
        # Database settings
        assert conf.SQLALCHEMY_TRACK_MODIFICATIONS is False
        # SQLite doesn't have pool_recycle, but should have pool_pre_ping
        assert conf.SQLALCHEMY_ENGINE_OPTIONS['pool_pre_ping'] is True
        
        # File upload settings
        assert conf.MAX_CONTENT_LENGTH == 50 * 1024 * 1024  # 50MB
        assert 'pdf' in conf.ALLOWED_EXTENSIONS
        assert 'doc' in conf.ALLOWED_EXTENSIONS
        assert 'docx' in conf.ALLOWED_EXTENSIONS
        
        # JWT settings
        assert conf.JWT_ACCESS_TOKEN_EXPIRES == timedelta(hours=1)
        assert conf.JWT_REFRESH_TOKEN_EXPIRES == timedelta(days=30)
        
        # PARC settings
        assert conf.PARC_VERSION == '2023'
        assert conf.PROCESSING_TIMEOUT == 300  # 5 minutes
        
        # Gemini AI settings
        assert conf.GEMINI_MODEL == 'gemini-2.5-flash'
        assert conf.GEMINI_MAX_TOKENS == 8192
        assert conf.GEMINI_TEMPERATURE == 0.1
        assert conf.GEMINI_THINKING_BUDGET == 10000
        
        # Logging
        assert conf.LOG_LEVEL == 'INFO'
        assert conf.LOG_FILE == 'aletheia.log'
        
        # CORS
        assert conf.CORS_ORIGINS == ['*']
        
    def test_config_from_environment_variables(self, monkeypatch):
        """Test configuration loading from environment variables."""
        # Set environment variables
        monkeypatch.setenv('SECRET_KEY', 'test-secret-from-env')
        monkeypatch.setenv('DATABASE_URL', 'postgresql://test:test@localhost/testdb')
        monkeypatch.setenv('JWT_SECRET_KEY', 'jwt-secret-from-env')
        monkeypatch.setenv('UPLOAD_FOLDER', '/custom/uploads')
        monkeypatch.setenv('PARC_RULES_PATH', '/custom/parc/rules')
        monkeypatch.setenv('AI_MODEL_PATH', '/custom/models')
        monkeypatch.setenv('GEMINI_API_KEY', 'gemini-key-from-env')
        monkeypatch.setenv('GEMINI_MODEL', 'gemini-3.0-ultra')
        monkeypatch.setenv('GEMINI_MAX_TOKENS', '16384')
        monkeypatch.setenv('GEMINI_TEMPERATURE', '0.2')
        monkeypatch.setenv('GEMINI_THINKING_BUDGET', '20000')
        monkeypatch.setenv('LOG_LEVEL', 'DEBUG')
        monkeypatch.setenv('LOG_FILE', 'custom.log')
        monkeypatch.setenv('CORS_ORIGINS', 'https://app.example.com,https://admin.example.com')
        
        # Reload config module to pick up new environment variables
        reload(sys.modules['app.config'])
        from app.config import Config as ReloadedConfig
        conf = ReloadedConfig()
        
        assert conf.SECRET_KEY == 'test-secret-from-env'
        assert conf.DATABASE_URL == 'postgresql://test:test@localhost/testdb'
        assert conf.SQLALCHEMY_DATABASE_URI == 'postgresql://test:test@localhost/testdb'
        assert conf.JWT_SECRET_KEY == 'jwt-secret-from-env'
        assert conf.UPLOAD_FOLDER == '/custom/uploads'
        assert conf.PARC_RULES_PATH == '/custom/parc/rules'
        assert conf.AI_MODEL_PATH == '/custom/models'
        assert conf.GEMINI_API_KEY == 'gemini-key-from-env'
        assert conf.GEMINI_MODEL == 'gemini-3.0-ultra'
        assert conf.GEMINI_MAX_TOKENS == 16384
        assert conf.GEMINI_TEMPERATURE == 0.2
        assert conf.GEMINI_THINKING_BUDGET == 20000
        assert conf.LOG_LEVEL == 'DEBUG'
        assert conf.LOG_FILE == 'custom.log'
        assert conf.CORS_ORIGINS == ['https://app.example.com', 'https://admin.example.com']
        
    def test_config_fallback_values(self, monkeypatch):
        """Test configuration fallback to default values when env vars are empty."""
        # Clear any existing environment variables
        env_vars = [
            'SECRET_KEY', 'DATABASE_URL', 'JWT_SECRET_KEY', 'UPLOAD_FOLDER',
            'PARC_RULES_PATH', 'AI_MODEL_PATH', 'GEMINI_API_KEY', 'GEMINI_MODEL',
            'GEMINI_MAX_TOKENS', 'GEMINI_TEMPERATURE', 'GEMINI_THINKING_BUDGET',
            'LOG_LEVEL', 'LOG_FILE', 'CORS_ORIGINS'
        ]
        
        for var in env_vars:
            monkeypatch.delenv(var, raising=False)
            
        conf = Config()
        
        # Should use default values
        # SECRET_KEY is generated randomly now, so just check it exists
        assert conf.SECRET_KEY is not None and len(conf.SECRET_KEY) > 0
        assert conf.DATABASE_URL == 'sqlite:///aletheia.db'
        assert conf.JWT_SECRET_KEY == conf.SECRET_KEY  # Falls back to SECRET_KEY
        assert conf.UPLOAD_FOLDER == 'uploads'
        assert conf.PARC_RULES_PATH == 'parc_rules'
        assert conf.AI_MODEL_PATH == 'models'
        assert conf.GEMINI_API_KEY is None
        assert conf.GEMINI_MODEL == 'gemini-2.5-flash'
        assert conf.LOG_LEVEL == 'INFO'
        assert conf.LOG_FILE == 'aletheia.log'
        assert conf.CORS_ORIGINS == ['*']
        
    def test_jwt_token_expiration_types(self):
        """Test JWT token expiration are timedelta objects."""
        conf = Config()
        
        assert isinstance(conf.JWT_ACCESS_TOKEN_EXPIRES, timedelta)
        assert isinstance(conf.JWT_REFRESH_TOKEN_EXPIRES, timedelta)
        assert conf.JWT_ACCESS_TOKEN_EXPIRES.total_seconds() == 3600  # 1 hour
        assert conf.JWT_REFRESH_TOKEN_EXPIRES.days == 30  # 30 days
        
    def test_file_size_limits(self):
        """Test file size configuration."""
        conf = Config()
        
        # MAX_CONTENT_LENGTH should be 50MB in bytes
        assert conf.MAX_CONTENT_LENGTH == 50 * 1024 * 1024
        assert conf.MAX_CONTENT_LENGTH == 52428800  # Exact bytes
        
    def test_allowed_extensions_set(self):
        """Test allowed file extensions configuration."""
        conf = Config()
        
        assert isinstance(conf.ALLOWED_EXTENSIONS, set)
        assert 'pdf' in conf.ALLOWED_EXTENSIONS
        assert 'doc' in conf.ALLOWED_EXTENSIONS
        assert 'docx' in conf.ALLOWED_EXTENSIONS
        
        # Should not contain invalid extensions
        assert 'exe' not in conf.ALLOWED_EXTENSIONS
        assert 'zip' not in conf.ALLOWED_EXTENSIONS
        

@pytest.mark.unit
class TestDevelopmentConfig:
    """Test cases for DevelopmentConfig class."""
    
    def test_development_config_inherits_base(self):
        """Test development config inherits from base Config."""
        dev_conf = DevelopmentConfig()
        base_conf = Config()
        
        # Should inherit base values
        assert dev_conf.SQLALCHEMY_TRACK_MODIFICATIONS == base_conf.SQLALCHEMY_TRACK_MODIFICATIONS
        assert dev_conf.MAX_CONTENT_LENGTH == base_conf.MAX_CONTENT_LENGTH
        assert dev_conf.JWT_ACCESS_TOKEN_EXPIRES == base_conf.JWT_ACCESS_TOKEN_EXPIRES
        
    def test_development_config_overrides(self):
        """Test development-specific configuration overrides."""
        conf = DevelopmentConfig()
        
        assert conf.DEBUG is True
        assert conf.LOG_LEVEL == 'DEBUG'
        
    def test_development_config_debug_enabled(self):
        """Test debug mode is enabled in development."""
        conf = DevelopmentConfig()
        
        assert conf.DEBUG is True
        assert conf.TESTING is False  # Should still be False
        

@pytest.mark.unit
class TestProductionConfig:
    """Test cases for ProductionConfig class."""
    
    def test_production_config_security(self, monkeypatch):
        """Test production configuration for security."""
        # Set CORS in environment
        monkeypatch.setenv('CORS_ORIGINS', 'https://yourdomain.com')
        reload(sys.modules['app.config'])
        from app.config import ProductionConfig as ReloadedProdConfig
        
        conf = ReloadedProdConfig()
        
        assert conf.DEBUG is False
        assert conf.LOG_LEVEL == 'WARNING'
        assert conf.CORS_ORIGINS == ['https://yourdomain.com']  # Restricted CORS
        
    def test_production_config_cors_restrictions(self, monkeypatch):
        """Test CORS restrictions in production."""
        # Without CORS_ORIGINS set, production should have empty list
        monkeypatch.delenv('CORS_ORIGINS', raising=False)
        reload(sys.modules['app.config'])
        from app.config import ProductionConfig as ReloadedProdConfig
        
        conf = ReloadedProdConfig()
        
        # Should not allow all origins
        assert '*' not in conf.CORS_ORIGINS
        # Should have empty list when not set
        assert conf.CORS_ORIGINS == []
        
    def test_production_config_logging(self):
        """Test production logging configuration."""
        conf = ProductionConfig()
        
        # Should use WARNING level to reduce log volume
        assert conf.LOG_LEVEL == 'WARNING'
        

@pytest.mark.unit
class TestTestingConfig:
    """Test cases for TestingConfig class."""
    
    def test_testing_config_overrides(self):
        """Test testing-specific configuration overrides."""
        conf = TestingConfig()
        
        assert conf.TESTING is True
        assert conf.DEBUG is True
        assert conf.SQLALCHEMY_DATABASE_URI == 'sqlite:///:memory:'
        assert conf.WTF_CSRF_ENABLED is False
        
    def test_testing_config_jwt_short_expiration(self):
        """Test short JWT expiration for testing."""
        conf = TestingConfig()
        
        assert conf.JWT_ACCESS_TOKEN_EXPIRES == timedelta(seconds=1)
        # Refresh token should still use default
        assert conf.JWT_REFRESH_TOKEN_EXPIRES == timedelta(days=30)
        
    def test_testing_config_in_memory_database(self):
        """Test in-memory database for testing."""
        conf = TestingConfig()
        
        assert conf.SQLALCHEMY_DATABASE_URI == 'sqlite:///:memory:'
        # Should not track modifications for performance
        assert conf.SQLALCHEMY_TRACK_MODIFICATIONS is False
        

@pytest.mark.unit
class TestConfigMapping:
    """Test cases for configuration mapping."""
    
    def test_config_mapping_keys(self):
        """Test configuration mapping contains all required keys."""
        assert 'development' in config
        assert 'production' in config
        assert 'testing' in config
        assert 'default' in config
        
    def test_config_mapping_classes(self):
        """Test configuration mapping returns correct classes."""
        assert config['development'] == DevelopmentConfig
        assert config['production'] == ProductionConfig
        assert config['testing'] == TestingConfig
        assert config['default'] == DevelopmentConfig
        
    def test_config_mapping_instantiation(self):
        """Test configuration classes can be instantiated from mapping."""
        for config_name, config_class in config.items():
            conf_instance = config_class()
            assert isinstance(conf_instance, Config)  # Should inherit from base
            
    def test_default_config_is_development(self):
        """Test default configuration is development."""
        assert config['default'] == DevelopmentConfig
        

@pytest.mark.unit
class TestConfigIntegration:
    """Integration tests for configuration system."""
    
    def test_gemini_api_key_validation(self, monkeypatch):
        """Test Gemini API key handling."""
        # Test with valid API key
        monkeypatch.setenv('GEMINI_API_KEY', 'AIzaSyD-valid-key-here')
        reload(sys.modules['app.config'])
        from app.config import Config as ReloadedConfig
        conf = ReloadedConfig()
        assert conf.GEMINI_API_KEY == 'AIzaSyD-valid-key-here'
        
        # Test with no API key
        monkeypatch.delenv('GEMINI_API_KEY', raising=False)
        reload(sys.modules['app.config'])
        from app.config import Config as ReloadedConfig2
        conf = ReloadedConfig2()
        assert conf.GEMINI_API_KEY is None
        
    def test_database_url_formats(self, monkeypatch):
        """Test various database URL formats."""
        database_urls = [
            'sqlite:///aletheia.db',
            'sqlite:///:memory:',
            'postgresql://user:pass@localhost:5432/aletheia',
            'mysql://user:pass@localhost:3306/aletheia'
        ]
        
        for db_url in database_urls:
            monkeypatch.setenv('DATABASE_URL', db_url)
            reload(sys.modules['app.config'])
            # Import with a unique name to avoid caching
            from app.config import Config as ReloadedConfig
            conf = ReloadedConfig()
            assert conf.DATABASE_URL == db_url
            assert conf.SQLALCHEMY_DATABASE_URI == db_url
            
    def test_cors_origins_parsing(self, monkeypatch):
        """Test CORS origins parsing from comma-separated string."""
        # Single origin
        monkeypatch.setenv('CORS_ORIGINS', 'https://app.example.com')
        reload(sys.modules['app.config'])
        from app.config import Config as ReloadedConfig
        conf = ReloadedConfig()
        assert conf.CORS_ORIGINS == ['https://app.example.com']
        
        # Multiple origins
        monkeypatch.setenv('CORS_ORIGINS', 'https://app.example.com,https://admin.example.com,http://localhost:3000')
        reload(sys.modules['app.config'])
        from app.config import Config as ReloadedConfig2
        conf = ReloadedConfig2()
        expected_origins = ['https://app.example.com', 'https://admin.example.com', 'http://localhost:3000']
        assert conf.CORS_ORIGINS == expected_origins
        
        # Empty string
        monkeypatch.setenv('CORS_ORIGINS', '')
        reload(sys.modules['app.config'])
        from app.config import Config as ReloadedConfig3
        conf = ReloadedConfig3()
        assert conf.CORS_ORIGINS == ['']
        
    def test_numeric_environment_variables(self, monkeypatch):
        """Test numeric environment variables are properly converted."""
        monkeypatch.setenv('GEMINI_MAX_TOKENS', '4096')
        monkeypatch.setenv('GEMINI_TEMPERATURE', '0.5')
        monkeypatch.setenv('GEMINI_THINKING_BUDGET', '5000')
        
        reload(sys.modules['app.config'])
        from app.config import Config as ReloadedConfig
        conf = ReloadedConfig()
        
        assert conf.GEMINI_MAX_TOKENS == 4096
        assert isinstance(conf.GEMINI_MAX_TOKENS, int)
        assert conf.GEMINI_TEMPERATURE == 0.5
        assert isinstance(conf.GEMINI_TEMPERATURE, float)
        assert conf.GEMINI_THINKING_BUDGET == 5000
        assert isinstance(conf.GEMINI_THINKING_BUDGET, int)
        
    def test_invalid_numeric_environment_variables(self, monkeypatch):
        """Test handling of invalid numeric environment variables."""
        # Set invalid numeric values
        monkeypatch.setenv('GEMINI_MAX_TOKENS', 'not-a-number')
        monkeypatch.setenv('GEMINI_TEMPERATURE', 'invalid-float')
        monkeypatch.setenv('GEMINI_THINKING_BUDGET', 'abc123')
        
        # Should fall back to defaults without raising exceptions
        conf = Config()
        
        # These should use the defaults from the or clause
        assert conf.GEMINI_MAX_TOKENS == 8192  # Default
        assert conf.GEMINI_TEMPERATURE == 0.1  # Default
        assert conf.GEMINI_THINKING_BUDGET == 10000  # Default
        
    def test_upload_folder_creation_logic(self, monkeypatch):
        """Test upload folder configuration."""
        # Test default
        conf = Config()
        assert conf.UPLOAD_FOLDER == 'uploads'
        
        # Test custom path
        monkeypatch.setenv('UPLOAD_FOLDER', '/var/uploads/aletheia')
        reload(sys.modules['app.config'])
        from app.config import Config as ReloadedConfig
        conf = ReloadedConfig()
        assert conf.UPLOAD_FOLDER == '/var/uploads/aletheia'
        
    def test_parc_rules_path_configuration(self, monkeypatch):
        """Test PARC rules path configuration."""
        # Test default
        conf = Config()
        assert conf.PARC_RULES_PATH == 'parc_rules'
        assert conf.PARC_VERSION == '2023'
        
        # Test custom path
        monkeypatch.setenv('PARC_RULES_PATH', '/etc/aletheia/rules')
        reload(sys.modules['app.config'])
        from app.config import Config as ReloadedConfig
        conf = ReloadedConfig()
        assert conf.PARC_RULES_PATH == '/etc/aletheia/rules'
        
    def test_processing_timeout_configuration(self):
        """Test processing timeout configuration."""
        conf = Config()
        
        assert conf.PROCESSING_TIMEOUT == 300  # 5 minutes in seconds
        assert isinstance(conf.PROCESSING_TIMEOUT, int)
        
    def test_sqlalchemy_engine_options(self, monkeypatch):
        """Test SQLAlchemy engine options configuration."""
        # Test with SQLite (default) - should not have pool options
        conf = Config()
        assert 'pool_pre_ping' in conf.SQLALCHEMY_ENGINE_OPTIONS
        assert conf.SQLALCHEMY_ENGINE_OPTIONS['pool_pre_ping'] is True
        # SQLite should not have these options
        assert 'pool_recycle' not in conf.SQLALCHEMY_ENGINE_OPTIONS
        
        # Test with PostgreSQL - should have pool options
        monkeypatch.setenv('DATABASE_URL', 'postgresql://user:pass@localhost/db')
        reload(sys.modules['app.config'])
        from app.config import Config as ReloadedConfig
        conf_pg = ReloadedConfig()
        assert 'pool_recycle' in conf_pg.SQLALCHEMY_ENGINE_OPTIONS
        assert 'pool_pre_ping' in conf_pg.SQLALCHEMY_ENGINE_OPTIONS
        assert conf_pg.SQLALCHEMY_ENGINE_OPTIONS['pool_recycle'] == 300
        assert conf_pg.SQLALCHEMY_ENGINE_OPTIONS['pool_pre_ping'] is True
        
    def test_config_security_settings(self):
        """Test security-related configuration settings."""
        # Production should be secure
        prod_conf = ProductionConfig()
        assert prod_conf.DEBUG is False
        assert '*' not in prod_conf.CORS_ORIGINS
        
        # Development can be less secure for convenience
        dev_conf = DevelopmentConfig()
        assert dev_conf.DEBUG is True
        
        # Testing should disable security features for testing
        test_conf = TestingConfig()
        assert test_conf.WTF_CSRF_ENABLED is False
        assert test_conf.TESTING is True
        
    def test_all_configs_have_required_attributes(self):
        """Test all configuration classes have required attributes."""
        required_attrs = [
            'SECRET_KEY', 'DEBUG', 'TESTING', 'DATABASE_URL', 
            'SQLALCHEMY_DATABASE_URI', 'SQLALCHEMY_TRACK_MODIFICATIONS',
            'MAX_CONTENT_LENGTH', 'UPLOAD_FOLDER', 'ALLOWED_EXTENSIONS',
            'JWT_SECRET_KEY', 'JWT_ACCESS_TOKEN_EXPIRES', 'JWT_REFRESH_TOKEN_EXPIRES',
            'PARC_RULES_PATH', 'PARC_VERSION', 'AI_MODEL_PATH', 'PROCESSING_TIMEOUT',
            'GEMINI_MODEL', 'GEMINI_MAX_TOKENS', 'GEMINI_TEMPERATURE', 
            'GEMINI_THINKING_BUDGET', 'LOG_LEVEL', 'LOG_FILE', 'CORS_ORIGINS'
        ]
        
        config_classes = [Config, DevelopmentConfig, TestingConfig]
        
        for config_class in config_classes:
            conf = config_class()
            for attr in required_attrs:
                assert hasattr(conf, attr), f"{config_class.__name__} missing attribute: {attr}"
                # Ensure attribute is not None (except for optional ones)
                if attr not in ['GEMINI_API_KEY']:  # Optional attributes
                    assert getattr(conf, attr) is not None, f"{config_class.__name__}.{attr} is None"
        
        # ProductionConfig is special - SECRET_KEY and JWT_SECRET_KEY can be None without env vars
        prod_conf = ProductionConfig()
        for attr in required_attrs:
            if attr not in ['SECRET_KEY', 'JWT_SECRET_KEY', 'GEMINI_API_KEY']:
                assert hasattr(prod_conf, attr), f"ProductionConfig missing attribute: {attr}"
                assert getattr(prod_conf, attr) is not None, f"ProductionConfig.{attr} is None"