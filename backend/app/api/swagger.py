"""
OpenAPI/Swagger documentation configuration.
Generates API documentation automatically.
"""
from apispec import APISpec
from apispec.ext.marshmallow import MarshmallowPlugin
from apispec_webframeworks.flask import FlaskPlugin
from flask import jsonify
import yaml
import os

# Create APISpec instance
spec = APISpec(
    title="Aletheia AI API",
    version="1.0.0",
    openapi_version="3.0.3",
    info={
        "description": """
# Aletheia AI - Mining Compliance Analysis Platform

## Overview
Aletheia AI is an advanced compliance analysis platform for mining exploration projects.
It uses AI-powered document analysis to check compliance with PARC (Philippine Administrative Rules and Regulations) standards.

## Features
- **Document Analysis**: AI-powered compliance checking using Google Gemini
- **Project Management**: Organize and track mining exploration projects
- **Report Management**: Upload, store, and analyze mining reports
- **Compliance Tracking**: Monitor compliance status across projects
- **User Management**: Role-based access control (Admin, Compliance Officer, Analyst, Viewer)
- **Health Monitoring**: Comprehensive health checks for system components
- **Metrics**: Prometheus metrics for monitoring and alerting

## Authentication
All API endpoints (except health checks and documentation) require JWT authentication.

### Getting Started
1. Register a new account: `POST /api/auth/register`
2. Login to get access token: `POST /api/auth/login`
3. Use the access token in the Authorization header: `Bearer <your_token>`

### Token Refresh
Access tokens expire after 1 hour. Use the refresh token to get a new access token:
`POST /api/auth/refresh` with the refresh token in the Authorization header.

## Rate Limiting
API endpoints have rate limits to prevent abuse:
- **Authentication endpoints**: 5 requests per minute
- **General API endpoints**: 100 requests per hour
- **Upload endpoints**: 10 requests per hour
- **Analysis endpoints**: 20 requests per hour

Rate limit information is included in response headers:
- `X-RateLimit-Limit`: Maximum requests allowed
- `X-RateLimit-Remaining`: Requests remaining in current window
- `X-RateLimit-Reset`: Time when the rate limit resets

## Versioning
The API uses URL-based versioning. The current version is `v1`.

Example: `/api/v1/projects`

## Error Handling
All errors follow a consistent format:

```json
{
  "error": "Error type",
  "message": "Human-readable error message",
  "details": {},
  "timestamp": "2025-10-05T18:00:00Z"
}
```

Common HTTP status codes:
- `200 OK`: Request succeeded
- `201 Created`: Resource created successfully
- `400 Bad Request`: Invalid request data
- `401 Unauthorized`: Authentication required
- `403 Forbidden`: Insufficient permissions
- `404 Not Found`: Resource not found
- `429 Too Many Requests`: Rate limit exceeded
- `500 Internal Server Error`: Server error

## Support
For support and questions, please contact the development team.
        """,
        "contact": {
            "name": "Aletheia AI Support",
            "email": "support@aletheia-ai.com"
        },
        "license": {
            "name": "MIT",
            "url": "https://opensource.org/licenses/MIT"
        }
    },
    servers=[
        {
            "url": "http://localhost:5000",
            "description": "Development server"
        },
        {
            "url": "https://api.aletheia-ai.com",
            "description": "Production server"
        }
    ],
    tags=[
        {
            "name": "Authentication",
            "description": "User authentication and authorization endpoints"
        },
        {
            "name": "Projects",
            "description": "Mining project management endpoints"
        },
        {
            "name": "Reports",
            "description": "Report upload and management endpoints"
        },
        {
            "name": "Compliance",
            "description": "Compliance analysis and checking endpoints"
        },
        {
            "name": "Rules",
            "description": "PARC rules and regulations management"
        },
        {
            "name": "Users",
            "description": "User management endpoints (Admin only)"
        },
        {
            "name": "Health",
            "description": "System health and monitoring endpoints"
        },
        {
            "name": "Metrics",
            "description": "Prometheus metrics endpoint"
        }
    ],
    plugins=[FlaskPlugin(), MarshmallowPlugin()],
)

# Security schemes
spec.components.security_scheme(
    "bearerAuth",
    {
        "type": "http",
        "scheme": "bearer",
        "bearerFormat": "JWT",
        "description": "JWT token obtained from /api/auth/login endpoint"
    }
)

# Common response schemas
spec.components.schema(
    "Error",
    {
        "type": "object",
        "properties": {
            "error": {"type": "string", "description": "Error type"},
            "message": {"type": "string", "description": "Human-readable error message"},
            "details": {"type": "object", "description": "Additional error details"},
            "timestamp": {"type": "string", "format": "date-time", "description": "Error timestamp"}
        }
    }
)

spec.components.schema(
    "Pagination",
    {
        "type": "object",
        "properties": {
            "page": {"type": "integer", "description": "Current page number"},
            "per_page": {"type": "integer", "description": "Items per page"},
            "total": {"type": "integer", "description": "Total number of items"},
            "pages": {"type": "integer", "description": "Total number of pages"},
            "has_prev": {"type": "boolean", "description": "Has previous page"},
            "has_next": {"type": "boolean", "description": "Has next page"}
        }
    }
)

def init_swagger(app):
    """Initialize Swagger UI for API documentation."""
    from flask_swagger_ui import get_swaggerui_blueprint
    
    # Swagger UI configuration
    SWAGGER_URL = '/api/docs'
    API_URL = '/api/openapi.json'
    
    swaggerui_blueprint = get_swaggerui_blueprint(
        SWAGGER_URL,
        API_URL,
        config={
            'app_name': "Aletheia AI API",
            'defaultModelsExpandDepth': 3,
            'defaultModelExpandDepth': 3,
            'docExpansion': 'list',
            'filter': True,
            'displayRequestDuration': True,
            'tryItOutEnabled': True,
            'persistAuthorization': True,
            'deepLinking': True,
        }
    )
    
    app.register_blueprint(swaggerui_blueprint, url_prefix=SWAGGER_URL)
    
    # Add route to serve OpenAPI spec
    @app.route('/api/openapi.json')
    def openapi_spec():
        """Serve OpenAPI specification."""
        return jsonify(spec.to_dict())
    
    @app.route('/api/openapi.yaml')
    def openapi_spec_yaml():
        """Serve OpenAPI specification in YAML format."""
        return yaml.dump(spec.to_dict(), default_flow_style=False), 200, {'Content-Type': 'text/yaml'}

def document_endpoint(path, method='get', **kwargs):
    """
    Decorator to document API endpoints.
    
    Usage:
        @document_endpoint('/api/projects', method='get',
            summary='List projects',
            description='Get a paginated list of projects',
            tags=['Projects'],
            responses={200: 'Success', 401: 'Unauthorized'}
        )
        def get_projects():
            pass
    """
    def decorator(f):
        # Add endpoint to spec
        operations = {method.lower(): kwargs}
        spec.path(path=path, operations=operations)
        return f
    return decorator

def register_schemas_from_app(app):
    """
    Automatically register schemas from Flask app routes.
    This function inspects registered routes and adds them to the OpenAPI spec.
    """
    with app.app_context():
        # Get all routes
        for rule in app.url_map.iter_rules():
            if rule.endpoint == 'static':
                continue
            
            # Skip non-API routes
            if not rule.rule.startswith('/api/'):
                continue
            
            # Skip Swagger UI routes
            if '/docs' in rule.rule or 'openapi' in rule.rule:
                continue
            
            # Get view function
            view_func = app.view_functions.get(rule.endpoint)
            if not view_func:
                continue
            
            # Extract documentation from docstring
            docstring = view_func.__doc__ or ""
            
            # Parse methods
            methods = [m for m in rule.methods if m not in ['HEAD', 'OPTIONS']]
            
            for method in methods:
                operation = {
                    'summary': docstring.split('\n')[0].strip() if docstring else rule.endpoint,
                    'description': docstring.strip() if docstring else "",
                    'operationId': f"{method.lower()}_{rule.endpoint}",
                }
                
                # Add tags based on URL path
                if '/auth/' in rule.rule:
                    operation['tags'] = ['Authentication']
                elif '/projects/' in rule.rule:
                    operation['tags'] = ['Projects']
                elif '/reports/' in rule.rule:
                    operation['tags'] = ['Reports']
                elif '/compliance/' in rule.rule:
                    operation['tags'] = ['Compliance']
                elif '/rules/' in rule.rule:
                    operation['tags'] = ['Rules']
                elif '/users/' in rule.rule:
                    operation['tags'] = ['Users']
                elif '/health' in rule.rule:
                    operation['tags'] = ['Health']
                
                # Add security requirement (except for public endpoints)
                if not any(x in rule.rule for x in ['/health', '/login', '/register', '/metrics', '/docs']):
                    operation['security'] = [{'bearerAuth': []}]
                
                # Add common responses
                operation['responses'] = {
                    '401': {
                        'description': 'Unauthorized - Invalid or missing authentication token',
                        'content': {
                            'application/json': {
                                'schema': {'$ref': '#/components/schemas/Error'}
                            }
                        }
                    },
                    '500': {
                        'description': 'Internal server error',
                        'content': {
                            'application/json': {
                                'schema': {'$ref': '#/components/schemas/Error'}
                            }
                        }
                    }
                }
                
                # Add path parameters
                parameters = []
                for arg in rule.arguments:
                    parameters.append({
                        'name': arg,
                        'in': 'path',
                        'required': True,
                        'schema': {'type': 'string'},
                        'description': f'{arg} identifier'
                    })
                
                if parameters:
                    operation['parameters'] = parameters
                
                # Add operation to spec
                try:
                    spec.path(path=rule.rule, operations={method.lower(): operation})
                except Exception as e:
                    # Skip if path already exists
                    pass

def save_openapi_spec(output_dir='docs'):
    """
    Save OpenAPI specification to files.
    
    Args:
        output_dir: Directory to save the spec files
    """
    os.makedirs(output_dir, exist_ok=True)
    
    # Save JSON format
    json_path = os.path.join(output_dir, 'openapi.json')
    with open(json_path, 'w') as f:
        f.write(spec.to_yaml())
    
    # Save YAML format
    yaml_path = os.path.join(output_dir, 'openapi.yaml')
    with open(yaml_path, 'w') as f:
        yaml.dump(spec.to_dict(), f, default_flow_style=False)
    
    return json_path, yaml_path
