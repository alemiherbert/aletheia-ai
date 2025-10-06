# Redis Setup Guide for Aletheia AI

## Overview

Redis is used for:
- **Rate Limiting**: Preventing brute force attacks on authentication endpoints
- **Caching**: Improving performance of repeated queries (future feature)
- **Session Storage**: Distributed session management (future feature)

## Current Status

✅ **Redis is installed and running**
```bash
$ redis-cli ping
PONG
```

## Quick Start

### Check Redis Status
```bash
# Check if Redis is running
pgrep -f redis-server

# Test connection
redis-cli ping
```

### Start Redis Manually
```bash
# Start Redis server
redis-server

# Or start in background
redis-server --daemonize yes
```

### Stop Redis
```bash
# Find Redis process
pgrep -f redis-server

# Stop gracefully
redis-cli shutdown

# Or kill process
pkill redis-server
```

## Configuration

### Application Configuration

Redis settings in `app/config.py`:

```python
# Redis URL (default: localhost:6379, database 0)
REDIS_URL = os.environ.get('REDIS_URL') or 'redis://localhost:6379/0'

# Enable/disable rate limiting
RATE_LIMIT_ENABLED = os.environ.get('RATE_LIMIT_ENABLED', 'true').lower() == 'true'

# Cache configuration
CACHE_TYPE = 'redis'
CACHE_REDIS_URL = REDIS_URL
CACHE_DEFAULT_TIMEOUT = 3600  # 1 hour
```

### Environment Variables

Add to `.env` file:

```bash
# Redis Configuration
REDIS_URL=redis://localhost:6379/0
RATE_LIMIT_ENABLED=true
CACHE_DEFAULT_TIMEOUT=3600
```

## Rate Limiting Configuration

Current rate limits configured in `app/auth/routes.py`:

| Endpoint | Rate Limit | Purpose |
|----------|------------|---------|
| `/api/auth/login` | 10/minute | Prevent brute force login attacks |
| `/api/auth/register` | 5/minute, 20/hour | Prevent account spam |
| `/api/auth/refresh` | 10/minute | Prevent token abuse |
| `/api/auth/change-password` | 3/minute, 10/hour | Prevent password guessing |

### Graceful Degradation

The rate limiter is configured with `swallow_errors=True`:
- If Redis is unavailable, requests are **allowed through** (fail-open)
- Logged as warnings for monitoring
- Production should ensure Redis high availability

## Testing with Redis

### Automatic Redis Detection

Tests automatically detect if Redis is available:

```python
def is_redis_available():
    """Check if Redis is available for testing."""
    try:
        import redis
        r = redis.from_url('redis://localhost:6379/0')
        r.ping()
        return True
    except:
        return False
```

### Run Rate Limiting Tests

```bash
# Ensure Redis is running
redis-cli ping

# Run rate limiting tests
cd backend
source .venv/bin/activate
pytest tests/test_security_fixes.py::TestRateLimiting -v
```

### Test Output

With Redis running:
```
tests/test_security_fixes.py::TestRateLimiting::test_login_rate_limit PASSED
tests/test_security_fixes.py::TestRateLimiting::test_register_rate_limit PASSED
```

Without Redis:
```
tests/test_security_fixes.py::TestRateLimiting::test_login_rate_limit SKIPPED (Requires Redis to be running)
tests/test_security_fixes.py::TestRateLimiting::test_register_rate_limit SKIPPED (Requires Redis to be running)
```

## Production Deployment

### Option 1: Docker Compose (Recommended)

Already configured in `docker-compose.yml`:

```yaml
redis:
  image: redis:7-alpine
  ports:
    - "6379:6379"
  volumes:
    - redis_data:/data
  command: redis-server --appendonly yes
  healthcheck:
    test: ["CMD", "redis-cli", "ping"]
    interval: 10s
    timeout: 3s
    retries: 3
```

Start Redis with Docker:
```bash
cd backend
docker-compose up redis -d
```

### Option 2: System Service (Ubuntu/Debian)

```bash
# Install Redis
sudo apt update
sudo apt install redis-server

# Enable Redis service
sudo systemctl enable redis-server

# Start Redis
sudo systemctl start redis-server

# Check status
sudo systemctl status redis-server
```

### Option 3: Managed Redis (Cloud)

For production, consider managed Redis services:
- **AWS ElastiCache**: Fully managed Redis with automatic failover
- **Azure Cache for Redis**: Managed Redis on Azure
- **Redis Cloud**: Official managed Redis service
- **Google Cloud Memorystore**: Managed Redis on GCP

Update `REDIS_URL` environment variable:
```bash
REDIS_URL=redis://your-redis-host:6379/0
# or with authentication
REDIS_URL=redis://:password@your-redis-host:6379/0
```

## Monitoring

### Check Redis Memory Usage

```bash
redis-cli info memory
```

### Monitor Redis Commands

```bash
# Monitor all commands in real-time
redis-cli monitor

# Check slow queries
redis-cli slowlog get 10
```

### View Rate Limit Keys

```bash
# List all rate limit keys
redis-cli keys "LIMITER/*"

# Check specific rate limit
redis-cli get "LIMITER/127.0.0.1/api/auth/login"
```

## Troubleshooting

### Redis Not Running

**Symptom**: Tests skip rate limiting tests

**Solution**:
```bash
# Check if Redis is running
pgrep -f redis-server

# If not running, start it
redis-server --daemonize yes

# Verify
redis-cli ping  # Should return PONG
```

### Connection Refused

**Symptom**: `redis.exceptions.ConnectionError: Error 111 connecting to localhost:6379. Connection refused.`

**Solution**:
```bash
# Check if Redis is listening on correct port
sudo netstat -tlnp | grep 6379

# Or using ss command
ss -tlnp | grep 6379

# Check Redis configuration
redis-cli config get bind
redis-cli config get port
```

### Permission Denied

**Symptom**: `redis.exceptions.ConnectionError: Error 13 connecting to localhost:6379. Permission denied.`

**Solution**:
```bash
# Check Redis socket permissions
ls -l /var/run/redis/

# Or check if protected mode is enabled
redis-cli config get protected-mode

# Disable protected mode (development only!)
redis-cli config set protected-mode no
```

### Out of Memory

**Symptom**: Rate limiting stops working, Redis logs show memory errors

**Solution**:
```bash
# Check memory usage
redis-cli info memory

# Set max memory policy
redis-cli config set maxmemory-policy allkeys-lru

# Flush old keys
redis-cli flushdb
```

## Performance Tuning

### Redis Configuration

Create `/etc/redis/redis.conf`:

```conf
# Memory management
maxmemory 256mb
maxmemory-policy allkeys-lru

# Persistence (optional for rate limiting)
save ""
appendonly no

# Network
bind 127.0.0.1
port 6379
timeout 300

# Performance
tcp-keepalive 60
```

### Application Tuning

Adjust rate limits based on traffic patterns in `app/auth/routes.py`:

```python
# More lenient for high-traffic sites
@limiter.limit("100 per minute")
def login():
    pass

# More strict for sensitive operations
@limiter.limit("1 per minute")
def change_password():
    pass
```

## Security Best Practices

1. **Bind to localhost only** (development):
   ```conf
   bind 127.0.0.1
   ```

2. **Enable authentication** (production):
   ```conf
   requirepass your-strong-password-here
   ```
   
   Update connection URL:
   ```bash
   REDIS_URL=redis://:your-strong-password-here@localhost:6379/0
   ```

3. **Use TLS/SSL** (production):
   ```bash
   REDIS_URL=rediss://your-redis-host:6380/0
   ```

4. **Isolate Redis** in production:
   - Use separate Redis instance for rate limiting vs. caching
   - Use different databases (0-15)
   - Use Redis ACLs for access control

5. **Monitor and Alert**:
   - Set up alerts for Redis downtime
   - Monitor memory usage
   - Track rate limit hit rates

## Useful Commands

```bash
# Redis CLI
redis-cli                          # Connect to Redis
redis-cli ping                     # Test connection
redis-cli info                     # Server information
redis-cli dbsize                   # Number of keys
redis-cli flushdb                  # Clear current database
redis-cli flushall                 # Clear all databases
redis-cli keys "*"                 # List all keys (use carefully in production!)

# Monitor rate limits
redis-cli keys "LIMITER/*"         # List all rate limit keys
redis-cli ttl "LIMITER/key"        # Check TTL of rate limit

# Performance
redis-cli --latency                # Check latency
redis-cli --stat                   # Real-time stats
redis-cli slowlog get 10           # View slow queries
```

## References

- [Redis Documentation](https://redis.io/documentation)
- [Flask-Limiter Documentation](https://flask-limiter.readthedocs.io/)
- [Redis Best Practices](https://redis.io/docs/management/optimization/)
- [Redis Security](https://redis.io/docs/management/security/)

---

**Status**: ✅ Redis configured and operational  
**Last Updated**: October 6, 2025
