"""
API versioning module.
Provides blueprint structure for API versioning.
"""
from flask import Blueprint

# Create v1 API blueprint
api_v1 = Blueprint('api_v1', __name__, url_prefix='/api/v1')

def init_api_v1(app):
    """Initialize API v1 routes."""
    # Import and register v1 routes
    from ..auth import auth_bp
    from ..projects import projects_bp
    from ..reports import reports_bp
    from ..compliance import compliance_bp
    from ..rules import rules_bp
    from ..users import users_bp
    
    # Register blueprints under v1
    api_v1.register_blueprint(auth_bp, url_prefix='/auth')
    api_v1.register_blueprint(projects_bp, url_prefix='/projects')
    api_v1.register_blueprint(reports_bp, url_prefix='/reports')
    api_v1.register_blueprint(compliance_bp, url_prefix='/compliance')
    api_v1.register_blueprint(rules_bp, url_prefix='/rules')
    api_v1.register_blueprint(users_bp, url_prefix='/users')
    
    # Register v1 blueprint
    app.register_blueprint(api_v1)
