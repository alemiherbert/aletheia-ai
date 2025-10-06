# Quick Reference Guide - New Utilities

## 🛡️ Request Validation

### Import
```python
from app.utils.request_validation import validate_json_request
```

### Usage
```python
@blueprint.route('/api/v1/endpoint', methods=['POST'])
@validate_json_request(max_size=1024*1024, max_depth=10)  # 1MB, depth 10
def create_resource():
    data = request.get_json()
    # data is validated, within size/depth limits
    return jsonify({'status': 'success'})
```

### Defaults
- `max_size`: 1MB (1024 * 1024 bytes)
- `max_depth`: 10 levels of nesting

### Error Response
```json
{
  "error": {
    "code": "PAYLOAD_TOO_LARGE",
    "message": "Request payload too large",
    "max_size_mb": 1.0,
    "actual_size_mb": 2.5
  }
}
```

---

## 📋 Standardized Error Responses

### Import
```python
from app.utils.error_responses import (
    validation_error,
    not_found_error,
    unauthorized_error,
    forbidden_error,
    conflict_error,
    rate_limit_error,
    internal_error,
    service_unavailable_error,
    bad_request_error,
    create_error_response
)
```

### Usage Examples

#### Validation Error
```python
if not data.get('email'):
    return validation_error('Email is required', field='email')
```

#### Not Found Error
```python
project = Project.query.get(project_id)
if not project:
    return not_found_error('project', project_id)
```

#### Unauthorized Error
```python
if not current_user:
    return unauthorized_error('Please login to access this resource')
```

#### Forbidden Error
```python
if project.owner_id != current_user.id:
    return forbidden_error("You don't have permission to modify this project")
```

#### Conflict Error
```python
if Project.query.filter_by(project_code=code).first():
    return conflict_error('Project code already exists', resource_type='project')
```

#### Custom Error
```python
return create_error_response(
    'CUSTOM_ERROR_CODE',
    'Something specific happened',
    400,
    details={'field': 'value', 'reason': 'explanation'}
)
```

### Error Response Format
All errors follow this standardized format:
```json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "Project not found",
    "status": 404,
    "timestamp": "2025-10-06T00:13:21.445027+00:00",
    "correlation_id": "71c4282a-70ab-4a6f-8098-7b02624350ea",
    "details": {
      "resource_type": "project",
      "resource_id": "abc-123"
    }
  }
}
```

---

## 🔗 API Versioning

### Endpoint URLs
All API endpoints now use `/api/v1/` prefix:

```
# Authentication
POST   /api/v1/auth/login
POST   /api/v1/auth/logout
POST   /api/v1/auth/register

# Projects
GET    /api/v1/projects
POST   /api/v1/projects
GET    /api/v1/projects/<id>
PUT    /api/v1/projects/<id>
DELETE /api/v1/projects/<id>

# Reports
GET    /api/v1/reports
POST   /api/v1/reports
GET    /api/v1/reports/<id>

# Compliance
GET    /api/v1/compliance
POST   /api/v1/compliance/analyze

# Rules
GET    /api/v1/rules
POST   /api/v1/rules

# Users
GET    /api/v1/users
GET    /api/v1/users/<id>
PUT    /api/v1/users/<id>

# Admin
GET    /api/v1/admin/users
GET    /api/v1/admin/stats
```

### Health Endpoints (No Version)
```
GET /api/health
GET /api/health/detailed
GET /api/health/readiness
GET /api/health/liveness
```

### Version Headers
The API automatically adds version headers to responses:
```
X-API-Version: v1
```

For deprecated versions (when applicable):
```
X-API-Deprecated: true
X-API-Sunset: Check documentation for sunset date
```

---

## ⏱️ Request Timeout Monitoring

### Configuration
Set in environment variables or `.env`:
```bash
REQUEST_TIMEOUT=30  # seconds
```

### Behavior
- Tracks request start time
- Logs warning if request exceeds timeout
- Does not terminate request (just monitors)
- Helps identify slow endpoints

### Log Output
```json
{
  "level": "WARNING",
  "message": "Request took 35.20s, exceeds 30s timeout",
  "path": "/api/v1/reports",
  "method": "POST",
  "elapsed_time": 35.20
}
```

---

## 🔍 Database Migration Validation

### Behavior
- Automatically runs on production startup
- Compares current database revision with required revision
- Raises `RuntimeError` if migrations are pending
- Provides clear instructions for operators

### Error Message
```
RuntimeError: Database migration required!
Current revision: abc123
Required revision: def456
Run: flask db upgrade
```

### Configuration
- Only runs in production (`FLASK_CONFIG=production`)
- Can be tested in other environments by setting `ENV=production`

---

## 📊 Enhanced Error Logging

### What's Logged
Every unhandled exception now includes:
- Correlation ID for request tracing
- Request method and path
- Query string parameters
- User agent and IP address
- Authenticated user ID (or 'anonymous')
- Full stack trace

### Log Format
```json
{
  "timestamp": "2025-10-06T00:13:21.445027+00:00",
  "level": "ERROR",
  "message": "Unhandled exception: division by zero",
  "correlation_id": "71c4282a-70ab-4a6f-8098-7b02624350ea",
  "error_type": "ZeroDivisionError",
  "method": "POST",
  "path": "/api/v1/projects",
  "user_id": "user-123",
  "ip_address": "192.168.1.1",
  "user_agent": "Mozilla/5.0..."
}
```

### Correlation ID
Use the correlation ID to trace requests across services:
1. Error occurs → logs with correlation_id
2. Error response includes correlation_id
3. Search logs by correlation_id to find full request flow

---

## 🔒 Security Best Practices

### 1. Always Validate JSON Input
```python
@validate_json_request(max_size=500*1024, max_depth=5)
```

### 2. Use Standardized Error Responses
```python
# ❌ Don't expose internal details
return jsonify({'error': str(exception)}), 500

# ✅ Use standardized responses
return internal_error("An unexpected error occurred")
```

### 3. Check User Permissions
```python
from app.utils.error_responses import forbidden_error

if resource.owner_id != current_user.id:
    return forbidden_error()
```

### 4. Validate Resource Existence
```python
from app.utils.error_responses import not_found_error

resource = Resource.query.get(resource_id)
if not resource:
    return not_found_error('resource', resource_id)
```

---

## 🧪 Testing Examples

### Test Request Validation
```bash
# Test size limit
curl -X POST http://localhost:5000/api/v1/endpoint \
  -H "Content-Type: application/json" \
  -d "$(python3 -c 'import json; print(json.dumps({"data": "x" * 2000000}))')"

# Expected: 413 Payload Too Large
```

### Test Error Responses
```bash
# Test not found
curl http://localhost:5000/api/v1/projects/nonexistent-id

# Expected:
# {
#   "error": {
#     "code": "NOT_FOUND",
#     "message": "Project not found",
#     "status": 404,
#     "correlation_id": "..."
#   }
# }
```

### Test API Versioning
```bash
# Test versioned endpoint
curl http://localhost:5000/api/v1/projects

# Check response headers
curl -I http://localhost:5000/api/v1/projects | grep X-API-Version
# Expected: X-API-Version: v1
```

---

## 📖 Migration Checklist

When updating existing endpoints:

- [ ] Add `@validate_json_request` decorator to POST/PUT endpoints
- [ ] Replace custom error responses with standardized utilities
- [ ] Update endpoint URLs to use `/api/v1/` prefix
- [ ] Update client code to use versioned endpoints
- [ ] Update API documentation
- [ ] Test with validation limits
- [ ] Test error responses
- [ ] Monitor logs for timeout warnings

---

## 🚀 Performance Tips

### 1. Set Appropriate Validation Limits
```python
# For small metadata
@validate_json_request(max_size=10*1024, max_depth=3)  # 10KB, depth 3

# For file uploads (handled separately)
@validate_json_request(max_size=100*1024, max_depth=5)  # 100KB, depth 5

# For bulk operations
@validate_json_request(max_size=5*1024*1024, max_depth=10)  # 5MB, depth 10
```

### 2. Monitor Request Timeouts
```bash
# Watch for slow requests
tail -f logs/aletheia.log | grep "exceeds.*timeout"
```

### 3. Use Database Indexes
Indexes are already configured on:
- `projects.status + created_at`
- `projects.owner_id + status`
- `reports.project_id + status`
- `reports.created_at`
- `reports.status + created_at`

---

## 📞 Support

For issues or questions:
1. Check logs for correlation ID
2. Search logs with correlation ID
3. Review error code and details
4. Check API version compatibility

---

**Last Updated**: October 6, 2025  
**Version**: 1.0.0
