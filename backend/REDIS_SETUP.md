# Redis Setup Guide

Redis is used in Aletheia AI for:
- **Rate Limiting**: Preventing API abuse with Flask-Limiter
- **Caching**: Improving performance for frequently accessed data
- **Celery Broker**: Background task processing (future enhancement)

## Quick Start

### Option 1: Using Docker Compose (Recommended)

The easiest way to run Redis with the application:

```bash
# Start Redis along with the full application stack
cd /home/alemi/aletheia-ai/backend
docker-compose up -d redis

# Verify Redis is running
docker-compose ps redis

# Check Redis logs
docker-compose logs redis

# Test Redis connection
docker exec -it aletheia-redis redis-cli ping
# Should respond: PONG
```

### Option 2: Local Redis Installation

#### On Ubuntu/Debian:
```bash
# Install Redis
sudo apt update
sudo apt install redis-server

# Start Redis service
sudo systemctl start redis-server

# Enable Redis to start on boot
sudo systemctl enable redis-server

# Check status
sudo systemctl status redis-server

# Test connection
redis-cli ping
# Should respond: PONG
```

#### On macOS:
```bash
# Install using Homebrew
brew install redis

# Start Redis service
brew services start redis

# Test connection
redis-cli ping
# Should respond: PONG
```

#### On Windows:
```bash
# Install using WSL or download from:
# https://github.com/microsoftarchive/redis/releases

# Or use Docker Desktop with docker-compose
```

## Configuration

### Environment Variables

Add to your `.env` file:

```bash
# Redis connection URL
REDIS_URL=redis://localhost:6379/0

# For Redis with password:
# REDIS_URL=redis://:password@localhost:6379/0

# For Redis in Docker:
# REDIS_URL=redis://aletheia-redis:6379/0

# Rate limiting
RATE_LIMIT_ENABLED=true

# Caching
CACHE_ENABLED=true
CACHE_DEFAULT_TIMEOUT=3600  # 1 hour in seconds
```

### Rate Limiting Configuration

Rate limits are configured in `app/auth/routes.py`:

- **Registration**: 5 per minute, 20 per hour
- **Login**: 10 per minute
- **Token Refresh**: 10 per minute
- **Password Change**: 3 per minute, 10 per hour

### Caching Configuration

Cache settings in `app/config.py`:

- **Type**: Redis (falls back to simple in-memory if Redis unavailable)
- **Default Timeout**: 1 hour (3600 seconds)
- **Key Prefix**: `aletheia:`

## Testing Redis Connection

### From Python:
```python
import redis

# Test connection
r = redis.from_url('redis://localhost:6379/0')
r.ping()  # Should return True

# Set and get a value
r.set('test', 'hello')
print(r.get('test'))  # Should return b'hello'
```

### From Command Line:
```bash
# Connect to Redis CLI
redis-cli

# Basic commands
127.0.0.1:6379> PING
PONG
127.0.0.1:6379> SET test "hello"
OK
127.0.0.1:6379> GET test
"hello"
127.0.0.1:6379> DEL test
(integer) 1
127.0.0.1:6379> KEYS aletheia:*
(empty list or set)
127.0.0.1:6379> QUIT
```

## Running Tests with Redis

### With Redis Running:
```bash
# All tests will pass including rate limiting tests
cd /home/alemi/aletheia-ai/backend
pytest tests/test_security_fixes.py -v
```

### Without Redis:
```bash
# Rate limiting tests will be skipped
# Application continues to work with swallow_errors=True
pytest tests/test_security_fixes.py -v
```

The application is configured with `swallow_errors=True` in the rate limiter, so it will continue to function even if Redis is unavailable (though rate limiting will be disabled).

## Monitoring Redis

### Check Memory Usage:
```bash
redis-cli INFO memory
```

### Check Connected Clients:
```bash
redis-cli INFO clients
```

### Monitor Commands in Real-Time:
```bash
redis-cli MONITOR
```

### Check All Keys (Development Only):
```bash
redis-cli KEYS '*'
```

### Flush All Data (Use with Caution):
```bash
# Flush current database
redis-cli FLUSHDB

# Flush all databases
redis-cli FLUSHALL
```

## Docker Compose Configuration

The `docker-compose.yml` already includes Redis:

```yaml
redis:
  image: redis:7-alpine
  container_name: aletheia-redis
  command: redis-server --appendonly yes --maxmemory 512mb --maxmemory-policy allkeys-lru
  volumes:
    - redis_data:/data
  ports:
    - "6379:6379"
  healthcheck:
    test: ["CMD", "redis-cli", "ping"]
    interval: 10s
    timeout: 5s
    retries: 5
  networks:
    - aletheia-network
```

**Configuration Details:**
- **appendonly yes**: Enables AOF persistence for data durability
- **maxmemory 512mb**: Limits memory usage to 512MB
- **maxmemory-policy allkeys-lru**: Evicts least recently used keys when memory limit reached
- **Health Check**: Ensures Redis is responsive before dependent services start

## Troubleshooting

### Redis Not Starting:
```bash
# Check if port 6379 is already in use
sudo netstat -tlnp | grep 6379

# Or on macOS:
lsof -i :6379

# Kill existing Redis process if needed
sudo pkill redis-server
```

### Connection Refused:
```bash
# Check if Redis is running
sudo systemctl status redis-server  # Linux
brew services list | grep redis      # macOS

# Check Redis logs
sudo journalctl -u redis-server -f  # Linux
tail -f /usr/local/var/log/redis.log # macOS

# Check Redis configuration
redis-cli CONFIG GET bind
redis-cli CONFIG GET protected-mode
```

### Permission Denied:
```bash
# Fix Redis directory permissions
sudo chown -R redis:redis /var/lib/redis
sudo chmod 750 /var/lib/redis
```

### Application Can't Connect to Redis:
```bash
# Verify REDIS_URL in .env
cat .env | grep REDIS_URL

# Test connection with Python
python3 -c "import redis; r = redis.from_url('redis://localhost:6379/0'); print(r.ping())"

# Check if Redis is bound to localhost only
redis-cli CONFIG GET bind
# Should show: 1) "bind" 2) "127.0.0.1 ::1"
```

## Performance Tuning

### For Development:
```bash
# Use default settings - works well for local testing
```

### For Production:
```yaml
# docker-compose.yml adjustments:
redis:
  command: |
    redis-server 
    --appendonly yes 
    --maxmemory 2gb 
    --maxmemory-policy allkeys-lru
    --tcp-backlog 511
    --timeout 300
    --tcp-keepalive 300
```

### Redis Configuration File:
```bash
# Edit /etc/redis/redis.conf
maxmemory 2gb
maxmemory-policy allkeys-lru
save 900 1
save 300 10
save 60 10000
appendonly yes
appendfsync everysec
```

## Security Best Practices

### 1. Use Password Authentication:
```bash
# In redis.conf or docker-compose command:
requirepass your-strong-password-here

# Update REDIS_URL:
REDIS_URL=redis://:your-strong-password-here@localhost:6379/0
```

### 2. Bind to Localhost Only:
```bash
# In redis.conf:
bind 127.0.0.1 ::1
```

### 3. Disable Dangerous Commands:
```bash
# In redis.conf:
rename-command FLUSHDB ""
rename-command FLUSHALL ""
rename-command CONFIG ""
```

### 4. Use Firewall Rules:
```bash
# Only allow specific IPs
sudo ufw allow from 192.168.1.0/24 to any port 6379
```

## Integration with Aletheia AI

### Rate Limiter Integration:
File: `app/utils/rate_limiter.py`
```python
limiter = Limiter(
    key_func=get_user_identifier,
    storage_uri=os.environ.get('REDIS_URL', 'redis://localhost:6379/0'),
    strategy="fixed-window",
    swallow_errors=True,  # Graceful degradation
)
```

### Cache Integration:
File: `app/utils/caching.py`
```python
cache = Cache(config={
    'CACHE_TYPE': 'redis',
    'CACHE_REDIS_URL': app.config['REDIS_URL'],
    'CACHE_KEY_PREFIX': 'aletheia:',
})
```

## Next Steps

1. **Start Redis**: Choose Docker Compose or local installation
2. **Verify Connection**: Run `redis-cli ping`
3. **Update .env**: Configure `REDIS_URL` if needed
4. **Run Tests**: `pytest tests/test_security_fixes.py -v`
5. **Monitor**: Use `redis-cli MONITOR` to watch requests

## Additional Resources

- [Redis Documentation](https://redis.io/docs/)
- [Flask-Limiter Documentation](https://flask-limiter.readthedocs.io/)
- [Redis Best Practices](https://redis.io/docs/manual/patterns/)
- [Docker Compose Redis](https://hub.docker.com/_/redis)
