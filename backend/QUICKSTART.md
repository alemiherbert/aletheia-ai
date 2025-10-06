# Aletheia AI - Quick Start Guide

Get the Aletheia AI backend up and running in minutes!

## Prerequisites

- Docker and Docker Compose installed
- Git installed
- Gemini API key from Google Cloud

## Quick Start with Docker (Recommended)

### 1. Clone and Setup

```bash
# Clone repository
git clone https://github.com/your-org/aletheia-ai.git
cd aletheia-ai/backend

# Copy environment template
cp .env.example .env
```

### 2. Configure Environment

Edit `.env` and add your Gemini API key:

```bash
# Required: Add your Gemini API key
GEMINI_API_KEY=your-actual-api-key-here

# Optional: Set production passwords (recommended)
SECRET_KEY=$(python3 -c "import secrets; print(secrets.token_hex(32))")
JWT_SECRET_KEY=$(python3 -c "import secrets; print(secrets.token_hex(32))")
POSTGRES_PASSWORD=your-secure-postgres-password
```

### 3. Start Services

```bash
# Build and start all services
docker-compose up -d

# Watch logs
docker-compose logs -f
```

### 4. Initialize Database

```bash
# Run database migrations
docker-compose exec backend flask db upgrade

# Create admin user (optional)
docker-compose exec backend python -c "
from app import create_app, db
from app.models import User
app = create_app()
with app.app_context():
    admin = User(username='admin', email='admin@example.com', role='admin')
    admin.set_password('changeme123')
    db.session.add(admin)
    db.session.commit()
    print('✅ Admin user created: admin / changeme123')
"
```

### 5. Verify Installation

```bash
# Check health
curl http://localhost:5000/api/health

# Expected response:
# {"status": "healthy", "timestamp": "...", "service": "Aletheia AI"}

# Check detailed health
curl http://localhost:5000/api/health/detailed

# Access Flower (Celery monitoring)
open http://localhost:5555

# View metrics
curl http://localhost:5000/metrics
```

## What's Running?

After `docker-compose up -d`, you have:

| Service | Port | Description |
|---------|------|-------------|
| Backend API | 5000 | Flask REST API |
| PostgreSQL | 5432 | Database |
| Redis | 6379 | Cache & Message Broker |
| Celery Worker | - | Async Task Processing |
| Celery Beat | - | Scheduled Tasks |
| Flower | 5555 | Task Monitoring UI |

## Quick Test

### 1. Register a User

```bash
curl -X POST http://localhost:5000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "username": "testuser",
    "email": "test@example.com",
    "password": "Test123!",
    "role": "compliance_officer"
  }'
```

### 2. Login

```bash
curl -X POST http://localhost:5000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "username": "testuser",
    "password": "Test123!"
  }'

# Save the access_token from response
export TOKEN="your-access-token-here"
```

### 3. Create a Project

```bash
curl -X POST http://localhost:5000/api/projects \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Gold Exploration Project",
    "project_code": "GOLD-2025-001",
    "mineral_type": "gold",
    "location": "Ghana"
  }'
```

### 4. Upload and Analyze Report

```bash
# Upload a PDF report
curl -X POST http://localhost:5000/api/reports \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@/path/to/your/report.pdf" \
  -F "project_id=1" \
  -F "report_type=exploration"

# Get the report_id from response
export REPORT_ID=1

# Start async analysis
curl -X POST http://localhost:5000/api/compliance/analyze/$REPORT_ID \
  -H "Authorization: Bearer $TOKEN"

# Check analysis status
curl http://localhost:5000/api/reports/$REPORT_ID \
  -H "Authorization: Bearer $TOKEN"
```

## Development Mode

For local development without Docker:

### 1. Install Dependencies

```bash
# Create virtual environment
python3.11 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install packages
pip install -r requirements.txt
```

### 2. Start Required Services

```bash
# Start PostgreSQL (if not using Docker)
sudo systemctl start postgresql

# Start Redis
sudo systemctl start redis

# Or use Docker for just these services:
docker run -d -p 5432:5432 -e POSTGRES_PASSWORD=postgres postgres:15
docker run -d -p 6379:6379 redis:7-alpine
```

### 3. Run Application

```bash
# Terminal 1: Flask API
flask run --port 5000

# Terminal 2: Celery Worker
celery -A app.celery_config:celery worker --loglevel=info

# Terminal 3: Celery Beat
celery -A app.celery_config:celery beat --loglevel=info

# Terminal 4: Flower (optional)
celery -A app.celery_config:celery flower --port=5555
```

## Troubleshooting

### Services Won't Start

```bash
# Check if ports are already in use
sudo lsof -i :5000  # Backend
sudo lsof -i :5432  # PostgreSQL
sudo lsof -i :6379  # Redis

# Stop conflicting services
docker-compose down
sudo systemctl stop postgresql redis
```

### Database Connection Error

```bash
# Check PostgreSQL is running
docker-compose ps postgres

# View PostgreSQL logs
docker-compose logs postgres

# Reset database
docker-compose down -v
docker-compose up -d postgres
docker-compose exec backend flask db upgrade
```

### Redis Connection Error

```bash
# Check Redis is running
docker-compose ps redis

# Test Redis connection
docker-compose exec redis redis-cli ping
# Expected: PONG

# Restart Redis
docker-compose restart redis
```

### Celery Workers Not Processing

```bash
# Check worker status
docker-compose logs celery-worker

# Restart workers
docker-compose restart celery-worker celery-beat

# Check worker is registered
docker-compose exec backend celery -A app.celery_config:celery inspect active
```

### Missing Gemini API Key

```bash
# Verify API key is set
docker-compose exec backend printenv | grep GEMINI

# Update .env and restart
docker-compose restart backend celery-worker
```

## Monitoring & Logs

```bash
# View all logs
docker-compose logs -f

# View specific service logs
docker-compose logs -f backend
docker-compose logs -f celery-worker

# Check health status
curl http://localhost:5000/api/health/detailed | jq

# View metrics
curl http://localhost:5000/metrics

# Access Flower dashboard
open http://localhost:5555
```

## Stopping Services

```bash
# Stop all services
docker-compose down

# Stop and remove volumes (⚠️ deletes data)
docker-compose down -v

# Stop specific service
docker-compose stop backend
```

## Next Steps

1. **Explore the API**:
   - Check `README.md` for full API documentation
   - View `FEATURES.md` for detailed feature descriptions

2. **Configure for Production**:
   - Read `DEPLOYMENT.md` for production setup
   - Set secure passwords and API keys
   - Configure CORS and rate limits

3. **Monitor Performance**:
   - Set up Prometheus/Grafana for metrics
   - Configure log aggregation (ELK stack)
   - Set up alerts for health checks

4. **Scale as Needed**:
   ```bash
   # Scale Celery workers
   docker-compose up -d --scale celery-worker=4
   ```

## Getting Help

- **Health Checks**: http://localhost:5000/api/health/detailed
- **Logs**: `docker-compose logs -f backend`
- **Documentation**: `README.md`, `FEATURES.md`, `DEPLOYMENT.md`
- **Issues**: GitHub Issues page

## API Documentation

Coming soon: Swagger UI at http://localhost:5000/api/docs

For now, see `README.md` for endpoint descriptions.

---

**You're all set! 🎉**

Your Aletheia AI backend is now running with:
- ✅ Async task processing
- ✅ Redis caching
- ✅ Rate limiting
- ✅ Health monitoring
- ✅ Prometheus metrics
- ✅ Structured logging
- ✅ Circuit breakers
- ✅ Production-ready Docker deployment
