# Aletheia AI Deployment Guide

This guide provides comprehensive instructions for deploying the Aletheia AI backend application.

## Table of Contents

- [Prerequisites](#prerequisites)
- [Environment Setup](#environment-setup)
- [Docker Deployment](#docker-deployment)
- [Manual Deployment](#manual-deployment)
- [Configuration](#configuration)
- [Monitoring](#monitoring)
- [Troubleshooting](#troubleshooting)

## Prerequisites

### System Requirements

- **Operating System**: Linux (Ubuntu 20.04+, CentOS 7+) or macOS
- **Python**: 3.11 or higher
- **Docker**: 20.10+ (for containerized deployment)
- **Docker Compose**: 2.0+ (for containerized deployment)
- **PostgreSQL**: 15+ (if not using Docker)
- **Redis**: 7+ (if not using Docker)

### External Services

- **Gemini API Key**: Required for AI-powered analysis
  - Obtain from Google Cloud Console
  - Set appropriate rate limits and quotas

## Environment Setup

### 1. Clone the Repository

```bash
git clone https://github.com/your-org/aletheia-ai.git
cd aletheia-ai/backend
```

### 2. Configure Environment Variables

Create a `.env` file in the backend directory:

```bash
cp .env.example .env
```

Edit `.env` with your configuration:

```bash
# Flask Configuration
FLASK_CONFIG=production
SECRET_KEY=your-secret-key-here-change-in-production
JWT_SECRET_KEY=your-jwt-secret-key-here

# Database Configuration
DATABASE_URL=postgresql://aletheia_user:password@localhost:5432/aletheia
POSTGRES_PASSWORD=your-postgres-password

# Redis Configuration
REDIS_URL=redis://localhost:6379/0

# Gemini API Configuration
GEMINI_API_KEY=your-gemini-api-key-here
GEMINI_MODEL=gemini-2.5-flash
GEMINI_MAX_TOKENS=8192
GEMINI_TEMPERATURE=0.1

# Logging
LOG_LEVEL=INFO
LOG_FORMAT=json

# CORS (comma-separated list)
CORS_ORIGINS=https://yourdomain.com,https://app.yourdomain.com

# File Upload
MAX_CONTENT_LENGTH=52428800  # 50MB in bytes

# Rate Limiting (optional overrides)
RATE_LIMIT_ENABLED=true
```

### 3. Generate Strong Secret Keys

```bash
# Generate SECRET_KEY
python -c "import secrets; print(secrets.token_hex(32))"

# Generate JWT_SECRET_KEY
python -c "import secrets; print(secrets.token_hex(32))"
```

## Docker Deployment

### Quick Start with Docker Compose

1. **Build and start all services**:

```bash
docker-compose up -d
```

2. **Initialize the database**:

```bash
docker-compose exec backend flask db upgrade
```

3. **Create an admin user** (optional):

```bash
docker-compose exec backend python -c "
from app import create_app, db
from app.models import User
app = create_app()
with app.app_context():
    admin = User(username='admin', email='admin@example.com', role='admin')
    admin.set_password('changeme')
    db.session.add(admin)
    db.session.commit()
    print('Admin user created')
"
```

4. **Verify deployment**:

```bash
curl http://localhost:5000/api/health
```

### Services Overview

The Docker Compose setup includes:

- **backend**: Flask API server (port 5000)
- **postgres**: PostgreSQL database (port 5432)
- **redis**: Redis cache and message broker (port 6379)
- **celery-worker**: Asynchronous task processor
- **celery-beat**: Scheduled task scheduler
- **flower**: Celery monitoring dashboard (port 5555)

### Service Management

```bash
# View logs
docker-compose logs -f backend

# Restart a service
docker-compose restart backend

# Stop all services
docker-compose down

# Stop and remove volumes
docker-compose down -v

# Scale workers
docker-compose up -d --scale celery-worker=4
```

## Manual Deployment

### 1. Install System Dependencies

**Ubuntu/Debian**:
```bash
sudo apt update
sudo apt install -y python3.11 python3.11-venv python3-pip \
  postgresql-15 postgresql-contrib redis-server \
  libpq-dev libmagic1 libmagic-dev
```

**CentOS/RHEL**:
```bash
sudo yum install -y python3.11 python3.11-devel postgresql15-server \
  redis libpq-devel file-devel
```

### 2. Setup Python Virtual Environment

```bash
python3.11 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Setup PostgreSQL

```bash
# Start PostgreSQL
sudo systemctl start postgresql
sudo systemctl enable postgresql

# Create database and user
sudo -u postgres psql << EOF
CREATE DATABASE aletheia;
CREATE USER aletheia_user WITH PASSWORD 'your-password';
GRANT ALL PRIVILEGES ON DATABASE aletheia TO aletheia_user;
\q
EOF
```

### 4. Setup Redis

```bash
# Start Redis
sudo systemctl start redis
sudo systemctl enable redis

# Verify Redis is running
redis-cli ping
```

### 5. Initialize Database

```bash
# Run migrations
flask db upgrade

# Verify tables
flask shell
>>> from app import db
>>> db.engine.table_names()
```

### 6. Start Application Services

**Terminal 1 - Flask API**:
```bash
gunicorn --bind 0.0.0.0:5000 --workers 4 --timeout 120 run:app
```

**Terminal 2 - Celery Worker**:
```bash
celery -A app.celery_config:celery worker --loglevel=info --concurrency=4
```

**Terminal 3 - Celery Beat**:
```bash
celery -A app.celery_config:celery beat --loglevel=info
```

### 7. Setup Systemd Services (Production)

Create service files in `/etc/systemd/system/`:

**aletheia-backend.service**:
```ini
[Unit]
Description=Aletheia AI Backend
After=network.target postgresql.service redis.service

[Service]
Type=notify
User=aletheia
WorkingDirectory=/home/aletheia/aletheia-ai/backend
Environment="PATH=/home/aletheia/aletheia-ai/backend/venv/bin"
ExecStart=/home/aletheia/aletheia-ai/backend/venv/bin/gunicorn --bind 0.0.0.0:5000 --workers 4 --timeout 120 run:app
Restart=always

[Install]
WantedBy=multi-user.target
```

**aletheia-celery-worker.service**:
```ini
[Unit]
Description=Aletheia AI Celery Worker
After=network.target redis.service

[Service]
Type=forking
User=aletheia
WorkingDirectory=/home/aletheia/aletheia-ai/backend
Environment="PATH=/home/aletheia/aletheia-ai/backend/venv/bin"
ExecStart=/home/aletheia/aletheia-ai/backend/venv/bin/celery -A app.celery_config:celery worker --loglevel=info --concurrency=4 --detach
Restart=always

[Install]
WantedBy=multi-user.target
```

Enable and start services:
```bash
sudo systemctl daemon-reload
sudo systemctl enable aletheia-backend aletheia-celery-worker
sudo systemctl start aletheia-backend aletheia-celery-worker
```

## Configuration

### Rate Limiting

Adjust rate limits in `app/utils/rate_limiter.py` or use environment variables:

```python
# Default limits
"200 per day"
"50 per hour"
"20 per minute"  # API endpoints
"10 per minute"  # Auth endpoints
"5 per minute"   # Upload endpoints
"10 per hour"    # Analysis endpoints
```

### Caching Strategy

Cache timeouts in `app/utils/caching.py`:

```python
cache_analysis_result(timeout=3600)      # 1 hour
cache_document_hash(timeout=86400)       # 24 hours
cache_parc_rules(timeout=86400)          # 24 hours
```

### Circuit Breaker Configuration

Configure circuit breakers in `app/utils/circuit_breaker.py`:

```python
CircuitBreaker(
    service_name='gemini_api',
    failure_threshold=5,      # Open after 5 failures
    recovery_timeout=60,      # Try recovery after 60 seconds
    success_threshold=2       # Close after 2 successes
)
```

## Monitoring

### Health Checks

```bash
# Basic health
curl http://localhost:5000/api/health

# Detailed health (all services)
curl http://localhost:5000/api/health/detailed

# Database health
curl http://localhost:5000/api/health/database

# Cache health
curl http://localhost:5000/api/health/cache

# Gemini API health
curl http://localhost:5000/api/health/gemini

# Celery workers health
curl http://localhost:5000/api/health/celery

# Kubernetes probes
curl http://localhost:5000/api/health/readiness
curl http://localhost:5000/api/health/liveness
```

### Prometheus Metrics

Access metrics at:
```bash
curl http://localhost:5000/metrics
```

Key metrics to monitor:
- `http_requests_total` - Total HTTP requests
- `http_request_duration_seconds` - Request latency
- `analysis_tasks_total` - Analysis task counts
- `analysis_duration_seconds` - Analysis duration
- `cache_hits_total` / `cache_misses_total` - Cache performance
- `circuit_breaker_state` - Circuit breaker status
- `ai_api_calls_total` - AI API usage

### Celery Monitoring

Access Flower dashboard:
```
http://localhost:5555
```

### Logging

Logs are available in JSON format for structured logging:

```bash
# View logs (Docker)
docker-compose logs -f backend

# View logs (systemd)
sudo journalctl -u aletheia-backend -f

# View log files
tail -f logs/aletheia.log
```

## Troubleshooting

### Common Issues

#### 1. Database Connection Errors

```bash
# Check PostgreSQL is running
sudo systemctl status postgresql

# Test connection
psql -U aletheia_user -d aletheia -h localhost

# Check DATABASE_URL in .env
```

#### 2. Redis Connection Errors

```bash
# Check Redis is running
sudo systemctl status redis

# Test connection
redis-cli ping

# Check REDIS_URL in .env
```

#### 3. Celery Workers Not Processing Tasks

```bash
# Check worker status
celery -A app.celery_config:celery inspect active

# Check queue length
celery -A app.celery_config:celery inspect stats

# Restart workers
docker-compose restart celery-worker
```

#### 4. Gemini API Errors

```bash
# Verify API key
echo $GEMINI_API_KEY

# Check circuit breaker status
curl http://localhost:5000/api/health/gemini

# Check logs for error details
docker-compose logs backend | grep -i gemini
```

#### 5. High Memory Usage

```bash
# Check Redis memory
redis-cli info memory

# Configure Redis maxmemory
redis-cli CONFIG SET maxmemory 512mb
redis-cli CONFIG SET maxmemory-policy allkeys-lru

# Scale down Celery workers
docker-compose up -d --scale celery-worker=2
```

### Performance Optimization

1. **Database**:
   - Enable connection pooling
   - Add database indices
   - Use read replicas for scaling

2. **Caching**:
   - Increase Redis memory allocation
   - Adjust cache timeouts
   - Use cache warming strategies

3. **Celery**:
   - Tune worker concurrency
   - Use task priorities
   - Implement result backend cleanup

4. **Rate Limiting**:
   - Adjust limits based on usage patterns
   - Implement user-based quotas
   - Use distributed rate limiting for scale

## Security Best Practices

1. **Secrets Management**:
   - Never commit `.env` files
   - Use secret management services (AWS Secrets Manager, HashiCorp Vault)
   - Rotate secrets regularly

2. **Network Security**:
   - Use HTTPS in production
   - Configure firewall rules
   - Implement API authentication

3. **Database Security**:
   - Use strong passwords
   - Limit database user privileges
   - Enable SSL connections

4. **Application Security**:
   - Keep dependencies updated
   - Run security scans regularly
   - Implement rate limiting
   - Use input validation

## Backup and Recovery

### Database Backup

```bash
# Manual backup
pg_dump -U aletheia_user aletheia > backup_$(date +%Y%m%d).sql

# Restore from backup
psql -U aletheia_user aletheia < backup_20250101.sql

# Automated backups (cron)
0 2 * * * /usr/bin/pg_dump -U aletheia_user aletheia > /backups/aletheia_$(date +\%Y\%m\%d).sql
```

### Redis Backup

Redis automatically saves to disk (appendonly.aof or dump.rdb).

```bash
# Manual save
redis-cli BGSAVE

# Copy backup files
cp /var/lib/redis/dump.rdb /backups/
```

## Support

For issues and questions:
- GitHub Issues: https://github.com/your-org/aletheia-ai/issues
- Documentation: https://docs.aletheia-ai.com
- Email: support@aletheia-ai.com
