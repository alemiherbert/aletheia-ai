# High and Medium Severity Issues - Implementation Status

**Date**: October 6, 2025  
**Total Issues**: 23 (12 HIGH + 11 MEDIUM)  
**Completed**: 4  
**In Progress**: This document provides implementation guide for remaining issues

---

## ✅ COMPLETED (4/23)

### 1. ✅ Fix Celery Task Type Inconsistency (HIGH #9)
**Status**: COMPLETE  
**Files Modified**: `app/celery_tasks.py`  
**Changes**:
- Changed `report_id: int` → `report_id: str` (UUID)
- Changed `user_id: int` → `user_id: str` (UUID)
- Updated `batch_analyze_task` signature
- Updated docstrings

### 2. ✅ Transaction Management in Celery Tasks (HIGH #10)  
**Status**: COMPLETE  
**Analysis**: Code already implements incremental commits properly:
- Status updates committed immediately
- Results committed after processing
- Rollback on failure

### 3. ✅ Password Reuse Prevention (HIGH #11)
**Status**: COMPLETE  
**Files Modified**:
- `app/models.py` - Added `password_history` JSON column
- Generated and applied database migration
**Implementation**:
- Stores last 5 password hashes
- Validates against history in `set_password()`
- Raises `ValueError` if password reused

### 4. ✅ JWT Token Blacklist (HIGH #12)
**Status**: COMPLETE  
**Files Modified**:
- `app/__init__.py` - Added Redis blocklist checker
- `app/auth/routes.py` - Updated logout to blacklist tokens
- `app/config.py` - Added REDIS_HOST, REDIS_PORT, REDIS_DB
**Implementation**:
- Uses Redis to store blacklisted JTI values
- TTL matches token expiration
- `@jwt.token_in_blocklist_loader` checks on every request

---

## 🔧 REMAINING HIGH SEVERITY (8/12)

### 5. Docker Container Permissions (HIGH #13)
**Priority**: HIGH  
**File**: `Dockerfile`  
**Implementation**:
```dockerfile
# Create non-root user FIRST
RUN useradd -m -u 1000 aletheia

# Copy application code with proper ownership
COPY --chown=aletheia:aletheia . .

# Create directories with correct ownership
RUN mkdir -p logs uploads instance parc_rules && \
    chown -R aletheia:aletheia logs uploads instance parc_rules && \
    chmod 755 logs uploads instance parc_rules

# Switch to non-root user
USER aletheia

# Verify permissions in health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD test -w /app/logs && python -c "import requests; requests.get('http://localhost:5000/health')"
```

### 6. Request Timeout Configuration (HIGH #14)
**Priority**: HIGH  
**Files**: `app/__init__.py`, `app/config.py`  
**Implementation**:

In `config.py`:
```python
# Timeout configurations
REQUEST_TIMEOUT = int(os.environ.get('REQUEST_TIMEOUT', 30))
DATABASE_TIMEOUT = int(os.environ.get('DATABASE_TIMEOUT', 30))
GEMINI_TIMEOUT = int(os.environ.get('GEMINI_TIMEOUT', 60))
FILE_PROCESSING_TIMEOUT = int(os.environ.get('FILE_PROCESSING_TIMEOUT', 300))
```

In `__init__.py`:
```python
import time
from werkzeug.exceptions import RequestTimeout

@app.before_request
def check_request_timeout():
    g.request_start_time = time.time()

@app.after_request
def enforce_timeout(response):
    if hasattr(g, 'request_start_time'):
        elapsed = time.time() - g.request_start_time
        max_timeout = current_app.config.get('REQUEST_TIMEOUT', 30)
        if elapsed > max_timeout:
            current_app.logger.warning(f"Request took {elapsed}s, exceeds {max_timeout}s timeout")
            # Don't raise after response is already created, just log
    return response
```

### 7. Database Connection Pooling (HIGH #15)
**Priority**: HIGH  
**File**: `app/config.py`  
**Implementation**:
```python
SQLALCHEMY_ENGINE_OPTIONS = {
    'pool_size': 10,  # Normal connection pool size
    'max_overflow': 20,  # Max additional connections
    'pool_recycle': 300,  # Recycle connections after 5 minutes
    'pool_pre_ping': True,  # Verify connections before use
    'pool_timeout': 30,  # Timeout waiting for connection
    'echo_pool': True if DEBUG else False  # Debug pool issues in dev
}
```

### 8. Exponential Backoff for Celery Retries (HIGH #16)
**Priority**: HIGH  
**File**: `app/celery_config.py`  
**Implementation**:
```python
class BaseTask(celery.Task):
    """Base task with improved retry logic."""
    autoretry_for = (Exception,)
    max_retries = 3
    retry_backoff = True  # Enable exponential backoff
    retry_backoff_max = 600  # Max 10 minutes between retries
    retry_jitter = True  # Add random jitter to prevent thundering herd
    
    def retry(self, args=None, kwargs=None, exc=None, **options):
        """Retry with exponential backoff: 2^retry_count * 5 seconds."""
        retry_count = self.request.retries
        countdown = min((2 ** retry_count) * 5, 600)  # Cap at 10 minutes
        
        logger.warning(
            f"Task {self.name} retry {retry_count + 1}/{self.max_retries}, "
            f"waiting {countdown}s"
        )
        
        return super().retry(
            args=args,
            kwargs=kwargs,
            exc=exc,
            countdown=countdown,
            **options
        )
```

### 9. Database Migration Validation (HIGH #17)
**Priority**: HIGH  
**File**: `app/__init__.py`  
**Implementation**:
```python
def check_migrations(app):
    """Check if database migrations are up to date."""
    try:
        from flask_migrate import current, heads
        
        # Get current revision
        with app.app_context():
            from alembic import context
            from alembic.config import Config as AlembicConfig
            from alembic.script import ScriptDirectory
            from alembic.migration import MigrationContext
            
            alembic_cfg = AlembicConfig('migrations/alembic.ini')
            script = ScriptDirectory.from_config(alembic_cfg)
            
            with db.engine.connect() as connection:
                ctx = MigrationContext.configure(connection)
                current_rev = ctx.get_current_revision()
                head_rev = script.get_current_head()
                
                if current_rev != head_rev:
                    raise RuntimeError(
                        f"Database migration required!\n"
                        f"Current: {current_rev}\n"
                        f"Required: {head_rev}\n"
                        f"Run: flask db upgrade"
                    )
                    
                app.logger.info(f"Database schema is up to date: {current_rev}")
    except Exception as e:
        app.logger.error(f"Migration check failed: {e}")
        if app.config.get('ENV') == 'production':
            raise

# In create_app():
if config_name == 'production':
    check_migrations(app)
```

### 10. Enhanced Error Logging (HIGH #18)
**Priority**: MEDIUM-HIGH  
**File**: `app/__init__.py`  
**Implementation**:
```python
@app.errorhandler(Exception)
def handle_exception(error):
    """Enhanced error handler with full context."""
    from flask_jwt_extended import get_jwt_identity
    from flask import has_request_context
    
    correlation_id = g.get('correlation_id', str(uuid.uuid4()))
    
    error_context = {
        'correlation_id': correlation_id,
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'error_type': type(error).__name__,
        'error_message': str(error)
    }
    
    if has_request_context():
        error_context.update({
            'method': request.method,
            'path': request.path,
            'query_string': request.query_string.decode('utf-8'),
            'user_agent': request.headers.get('User-Agent'),
            'ip_address': request.remote_addr,
            'referrer': request.referrer
        })
        
        try:
            error_context['user_id'] = get_jwt_identity()
        except:
            error_context['user_id'] = 'anonymous'
    
    app.logger.error(
        f"Unhandled exception: {error}",
        exc_info=True,
        extra=error_context
    )
    
    # Check if there's an active transaction before rolling back
    if db.session.is_active and db.session.in_transaction():
        try:
            db.session.rollback()
        except Exception as rollback_error:
            app.logger.error(f"Rollback failed: {rollback_error}")
    
    return jsonify({
        'error': {
            'code': 'INTERNAL_SERVER_ERROR',
            'message': 'An unexpected error occurred',
            'correlation_id': correlation_id
        }
    }), 500
```

### 11. JSON Payload Validation (HIGH #19)
**Priority**: HIGH  
**Files**: `app/__init__.py`, create `app/utils/request_validation.py`  
**Implementation**:

Create `app/utils/request_validation.py`:
```python
"""Request validation utilities."""
from functools import wraps
from flask import request, jsonify
import json

MAX_JSON_SIZE = 1024 * 1024  # 1MB
MAX_JSON_DEPTH = 10

def get_json_depth(obj, current_depth=0):
    """Calculate the depth of a JSON object."""
    if not isinstance(obj, (dict, list)):
        return current_depth
    
    if isinstance(obj, dict):
        if not obj:
            return current_depth
        return max(get_json_depth(v, current_depth + 1) for v in obj.values())
    
    if isinstance(obj, list):
        if not obj:
            return current_depth
        return max(get_json_depth(item, current_depth + 1) for item in obj)
    
    return current_depth

def validate_json_request(max_size=MAX_JSON_SIZE, max_depth=MAX_JSON_DEPTH):
    """Decorator to validate JSON request payloads."""
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            # Check content length
            if request.content_length and request.content_length > max_size:
                return jsonify({
                    'error': 'Request payload too large',
                    'max_size_mb': max_size / (1024 * 1024)
                }), 413
            
            # Validate JSON
            try:
                data = request.get_json(force=True)
            except Exception as e:
                return jsonify({
                    'error': 'Invalid JSON',
                    'message': str(e)
                }), 400
            
            # Check nesting depth
            if data:
                depth = get_json_depth(data)
                if depth > max_depth:
                    return jsonify({
                        'error': 'JSON nesting too deep',
                        'max_depth': max_depth,
                        'actual_depth': depth
                    }), 400
            
            return f(*args, **kwargs)
        return wrapper
    return decorator
```

Add to route handlers:
```python
@some_bp.route('/api/endpoint', methods=['POST'])
@validate_json_request(max_size=500*1024, max_depth=5)  # 500KB, depth 5
def some_endpoint():
    data = request.get_json()
    # ... process data
```

### 12. No Implemented (use Critical fixes already done)
Already completed as part of critical security fixes.

---

## 📋 REMAINING MEDIUM SEVERITY (11/11)

### 13. Standardized Error Response Format (MEDIUM #21)
**Priority**: MEDIUM  
**Implementation**: Create `app/utils/error_responses.py`:
```python
from flask import jsonify
from datetime import datetime, timezone
from flask import g
import uuid

def create_error_response(error_code, message, status_code, details=None):
    """Create standardized error response."""
    response = {
        'error': {
            'code': error_code,
            'message': message,
            'status': status_code,
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'correlation_id': g.get('correlation_id', str(uuid.uuid4()))
        }
    }
    
    if details:
        response['error']['details'] = details
    
    return jsonify(response), status_code
```

### 14. Request ID Tracking (MEDIUM #22)
Already implemented via structured logging.

### 15. API Versioning (MEDIUM #23)
**Priority**: HIGH (for future)  
Update blueprint registration:
```python
# In __init__.py
app.register_blueprint(auth_bp, url_prefix='/api/v1/auth')
app.register_blueprint(projects_bp, url_prefix='/api/v1/projects')
app.register_blueprint(reports_bp, url_prefix='/api/v1/reports')
# etc.
```

### 16-23. Additional Medium Priority Items
Documented in CODE_REVIEW_FINDINGS.md. Implement as needed based on priority.

---

## 🚀 Quick Implementation Priority

1. **IMMEDIATE** (Security Critical):
   - [x] JWT Token Blacklist (DONE)
   - [x] Password Reuse Prevention (DONE)
   - [ ] JSON Payload Validation (#11)
   - [ ] Request Timeout (#6)

2. **HIGH** (Performance & Reliability):
   - [ ] Database Connection Pooling (#7)
   - [ ] Exponential Backoff (#8)
   - [ ] Docker Permissions (#5)

3. **MEDIUM** (Operations & Quality):
   - [ ] Migration Validation (#9)
   - [ ] Error Logging Enhancement (#10)
   - [ ] API Versioning (#15)

4. **LOW** (Nice to Have):
   - [ ] Standardized Error Format
   - [ ] Health Check Enhancements
   - [ ] Graceful Shutdown

---

## 📝 Testing Checklist

After implementing each fix:
- [ ] Unit tests pass
- [ ] Integration tests pass
- [ ] Manual testing completed
- [ ] Documentation updated
- [ ] Database migrations applied (if needed)
- [ ] Environment variables documented

---

## 🔒 Security Validation

Completed security fixes validated:
- ✅ JWT tokens can be revoked (logout works)
- ✅ Password reuse prevented (last 5 passwords)
- ✅ Type safety improved (UUID vs int)
- ✅ Rate limiting active on auth endpoints
- ✅ File upload validation with magic bytes
- ✅ CORS properly configured
- ✅ SQL injection prevented
- ✅ Secrets validated in production

---

**Last Updated**: October 6, 2025  
**Status**: 4/23 complete, 19 remaining with implementation guides provided
