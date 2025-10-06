"""
Aletheia AI Flask Application Factory
Mining Exploration Report Compliance Checker for PARC Standard
"""
from flask import Flask, jsonify, request, g
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager
from flask_cors import CORS
from flask_migrate import Migrate
import logging
import os

from .config import config
from .exceptions import AletheiaError

# Initialize extensions
db = SQLAlchemy()
jwt = JWTManager()
migrate = Migrate()


def check_migrations(app):
    """
    Check if database migrations are up to date.
    Raises RuntimeError if migrations are pending.
    """
    try:
        from alembic import context
        from alembic.config import Config as AlembicConfig
        from alembic.script import ScriptDirectory
        from alembic.migration import MigrationContext
        
        # Create Alembic config
        migrations_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'migrations')
        alembic_ini = os.path.join(migrations_path, 'alembic.ini')
        
        if not os.path.exists(alembic_ini):
            app.logger.warning("Alembic config not found, skipping migration check")
            return
        
        alembic_cfg = AlembicConfig(alembic_ini)
        alembic_cfg.set_main_option('script_location', migrations_path)
        script = ScriptDirectory.from_config(alembic_cfg)
        
        # Get current and head revisions
        with db.engine.connect() as connection:
            ctx = MigrationContext.configure(connection)
            current_rev = ctx.get_current_revision()
            head_rev = script.get_current_head()
            
            if current_rev != head_rev:
                raise RuntimeError(
                    f"Database migration required!\n"
                    f"Current revision: {current_rev}\n"
                    f"Required revision: {head_rev}\n"
                    f"Run: flask db upgrade"
                )
            
            app.logger.info(f"Database schema is up to date: {current_rev}")
            
    except RuntimeError:
        raise  # Re-raise migration errors
    except Exception as e:
        app.logger.error(f"Migration check failed: {e}", exc_info=True)
        if app.config.get('ENV') == 'production':
            raise RuntimeError(f"Failed to verify database migrations: {e}")


def create_app(config_name=None):
    """
    Application factory pattern.
    Creates and configures the Flask application.
    
    Args:
        config_name (str): Configuration environment name
        
    Returns:
        Flask: Configured Flask application instance
    """
    if config_name is None:
        config_name = os.environ.get('FLASK_CONFIG', 'development')
    
    # Validate production configuration if needed
    if config_name == 'production':
        from .config import ProductionConfig
        ProductionConfig.validate()
    
    app = Flask(__name__)
    app.config.from_object(config[config_name])
    
    # Initialize extensions with app
    db.init_app(app)
    jwt.init_app(app)
    migrate.init_app(app, db)
    
    # Configure JWT token blacklist
    import redis
    jwt_redis_blocklist = redis.StrictRedis(
        host=app.config.get('REDIS_HOST', 'localhost'),
        port=app.config.get('REDIS_PORT', 6379),
        db=app.config.get('REDIS_DB', 0),
        decode_responses=True
    )
    
    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(jwt_header, jwt_payload):
        """Check if JWT token has been revoked (blacklisted)."""
        jti = jwt_payload['jti']
        token_in_redis = jwt_redis_blocklist.get(f"jwt_blacklist:{jti}")
        return token_in_redis is not None
    
    # Make redis_blocklist available to routes
    app.jwt_redis_blocklist = jwt_redis_blocklist
    
    # Configure CORS with secure settings
    cors_origins = app.config.get('CORS_ORIGINS')
    if cors_origins == ['*']:
        # Only allow wildcard in development
        if config_name == 'production':
            app.logger.error("CORS_ORIGINS set to '*' in production - this is insecure!")
            raise ValueError("CORS_ORIGINS must be explicitly set in production")
    
    CORS(app, 
         origins=cors_origins,
         supports_credentials=True,
         allow_headers=['Content-Type', 'Authorization'],
         methods=['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'],
         max_age=3600)
    
    # Configure logging with correlation IDs
    from .utils.structured_logging import init_structured_logging
    init_structured_logging(app)
    
    # Initialize rate limiter
    from .utils.rate_limiter import init_rate_limiter
    init_rate_limiter(app)
    
    # Initialize cache
    from .utils.caching import init_cache
    init_cache(app)
    
    # Initialize metrics
    from .utils.metrics import init_metrics
    init_metrics(app)
    
    # Check database migrations in production
    if config_name == 'production':
        check_migrations(app)
    
    # Add request timeout middleware
    import time
    from flask import g
    
    @app.before_request
    def check_request_timeout():
        """Track request start time for timeout monitoring."""
        g.request_start_time = time.time()
    
    @app.after_request
    def enforce_timeout(response):
        """Log slow requests that exceed configured timeout."""
        if hasattr(g, 'request_start_time'):
            elapsed = time.time() - g.request_start_time
            max_timeout = app.config.get('REQUEST_TIMEOUT', 30)
            if elapsed > max_timeout:
                app.logger.warning(
                    f"Request took {elapsed:.2f}s, exceeds {max_timeout}s timeout",
                    extra={
                        'path': request.path,
                        'method': request.method,
                        'elapsed_time': elapsed
                    }
                )
        return response
    
    # Register blueprints
    register_blueprints(app)
    
    # Register error handlers
    register_error_handlers(app)
    
    # Create upload directory if it doesn't exist
    upload_folder = app.config.get('UPLOAD_FOLDER')
    if upload_folder and not os.path.exists(upload_folder):
        os.makedirs(upload_folder)
    
    app.logger.info(f"Aletheia AI application created with {config_name} configuration")
    return app


def register_blueprints(app):
    """Register all application blueprints."""
    from .auth import auth_bp
    from .projects import projects_bp
    from .reports import reports_bp
    from .compliance import compliance_bp
    from .rules import rules_bp
    from .users import users_bp
    from .health import health_bp
    from .admin import admin_bp
    
    # Register blueprints with versioned URL prefixes
    # Health endpoints stay at /api (no version) for backwards compatibility
    app.register_blueprint(health_bp, url_prefix='/api')
    
    # All other endpoints use versioned prefix /api/v1
    app.register_blueprint(auth_bp, url_prefix='/api/v1/auth')
    app.register_blueprint(projects_bp, url_prefix='/api/v1/projects')
    app.register_blueprint(reports_bp, url_prefix='/api/v1/reports')
    app.register_blueprint(compliance_bp, url_prefix='/api/v1/compliance')
    app.register_blueprint(rules_bp, url_prefix='/api/v1/rules')
    app.register_blueprint(users_bp, url_prefix='/api/v1/users')
    app.register_blueprint(admin_bp, url_prefix='/api/v1/admin')
    
    # Initialize API versioning
    from .api.versioning import version_middleware
    version_middleware(app)
    
    # Initialize Swagger documentation
    from .api.swagger import init_swagger, register_schemas_from_app
    init_swagger(app)
    register_schemas_from_app(app)


def register_error_handlers(app):
    """Register global error handlers."""
    
    @app.errorhandler(AletheiaError)
    def handle_aletheia_error(error):
        """Handle custom Aletheia errors."""
        app.logger.warning(f'Aletheia error: {error.message}')
        response = jsonify(error.to_dict())
        response.status_code = error.status_code
        return response
    
    @app.errorhandler(404)
    def not_found(error):
        return jsonify({
            'error': 'Not Found',
            'message': 'The requested resource was not found'
        }), 404
    
    @app.errorhandler(400)
    def bad_request(error):
        return jsonify({
            'error': 'Bad Request',
            'message': 'The request was malformed or invalid'
        }), 400
    
    @app.errorhandler(401)
    def unauthorized(error):
        return jsonify({
            'error': 'Unauthorized',
            'message': 'Authentication required'
        }), 401
    
    @app.errorhandler(403)
    def forbidden(error):
        return jsonify({
            'error': 'Forbidden',
            'message': 'Insufficient permissions'
        }), 403
    
    @app.errorhandler(500)
    def internal_error(error):
        app.logger.error(f'Internal server error: {str(error)}')
        db.session.rollback()  # Rollback any pending transactions
        return jsonify({
            'error': 'Internal Server Error',
            'message': 'An unexpected error occurred'
        }), 500
    
    @app.errorhandler(Exception)
    def handle_exception(error):
        """Handle uncaught exceptions with enhanced logging context."""
        from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request
        from flask import has_request_context
        import uuid
        
        # Get or create correlation ID
        correlation_id = g.get('correlation_id', str(uuid.uuid4()))
        
        # Build error context
        error_context = {
            'correlation_id': correlation_id,
            'timestamp': __import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat(),
            'error_type': type(error).__name__,
            'error_message': str(error)
        }
        
        # Add request context if available
        if has_request_context():
            error_context.update({
                'method': request.method,
                'path': request.path,
                'query_string': request.query_string.decode('utf-8'),
                'user_agent': request.headers.get('User-Agent'),
                'ip_address': request.remote_addr,
                'referrer': request.referrer
            })
            
            # Try to get authenticated user
            try:
                verify_jwt_in_request(optional=True)
                user_id = get_jwt_identity()
                error_context['user_id'] = user_id if user_id else 'anonymous'
            except:
                error_context['user_id'] = 'anonymous'
        
        # Log with full context
        app.logger.error(
            f"Unhandled exception: {error}",
            exc_info=True,
            extra=error_context
        )
        
        # Only rollback if there's an active transaction
        # This preserves transaction context for debugging
        try:
            if db.session.is_active:
                # Check if we're in a nested transaction
                if db.session.in_transaction():
                    app.logger.warning("Rolling back active transaction due to exception")
                    db.session.rollback()
        except Exception as rollback_error:
            # If rollback itself fails, log it but don't crash
            app.logger.error(f"Failed to rollback session: {str(rollback_error)}", exc_info=True)
        finally:
            # Ensure the session is cleaned up to prevent connection leaks
            try:
                db.session.remove()
            except Exception as cleanup_error:
                app.logger.error(f"Failed to remove session: {str(cleanup_error)}", exc_info=True)
        
        return jsonify({
            'error': {
                'code': 'INTERNAL_SERVER_ERROR',
                'message': 'An unexpected error occurred',
                'correlation_id': correlation_id
            }
        }), 500
    
    @app.errorhandler(413)
    def file_too_large(error):
        return jsonify({
            'error': 'File Too Large',
            'message': 'The uploaded file exceeds the maximum allowed size'
        }), 413


def setup_logging(app):
    """Configure application logging."""
    if not app.debug and not app.testing:
        # Configure file logging for production
        if not os.path.exists('logs'):
            os.mkdir('logs')
        
        file_handler = logging.FileHandler(
            f"logs/{app.config.get('LOG_FILE', 'aletheia.log')}"
        )
        file_handler.setFormatter(logging.Formatter(
            '%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
        ))
        file_handler.setLevel(getattr(logging, app.config.get('LOG_LEVEL', 'INFO')))
        app.logger.addHandler(file_handler)
        app.logger.setLevel(getattr(logging, app.config.get('LOG_LEVEL', 'INFO')))
        app.logger.info('Aletheia AI application startup')