# Aletheia AI - Django Backend

**Mining Exploration Report Compliance Checker for PARC Standard**

A modern, scalable Django REST Framework backend for analyzing mining exploration reports against PARC (Public Accountability and Regulatory Compliance) standards using AI.

## 🚀 Features

### Core Functionality
- **User Management**: Role-based access control (Admin, Compliance Officer, Project Manager, Auditor, Viewer)
- **Project Management**: Create and manage mining exploration projects
- **Report Upload**: Upload PDF/DOC/DOCX mining reports
- **AI-Powered Analysis**: Automated compliance checking using Google Gemini AI
- **Detailed Results**: Rule-by-rule compliance analysis with evidence
- **Audit Trail**: Comprehensive logging of all system activities

### Technical Features
- **RESTful API**: Clean, well-documented API with Swagger/ReDoc
- **Async Processing**: Celery task queue for long-running operations
- **Caching**: Redis-based caching for improved performance
- **Security**: JWT authentication, rate limiting, CORS support
- **File Management**: Automatic file hashing, validation, and metadata extraction
- **Database**: PostgreSQL with optimized queries and indexes
- **Monitoring**: Built-in health checks and audit logging

## 📋 Requirements

- Python 3.10+
- PostgreSQL 13+
- Redis 6+
- Google Gemini API key (for AI analysis)

## 🛠️ Installation

### 1. Clone the Repository

```bash
git clone https://github.com/alemiherbert/aletheia-ai.git
cd aletheia-ai/backend_django
```

### 2. Create Virtual Environment

```bash
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Environment Configuration

Create a `.env` file:

```env
# Django
SECRET_KEY=your-secret-key-here
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

# Database
DATABASE_URL=postgresql://user:password@localhost:5432/aletheia

# Redis
REDIS_URL=redis://localhost:6379/0

# Celery
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0

# Gemini AI
GEMINI_API_KEY=your-gemini-api-key
GEMINI_MODEL=gemini-2.0-flash-exp

# CORS
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://localhost:5173

# JWT
JWT_ACCESS_TOKEN_LIFETIME=1  # hours
JWT_REFRESH_TOKEN_LIFETIME=30  # days
```

### 5. Database Setup

```bash
# Create database
createdb aletheia

# Run migrations
python manage.py migrate

# Create superuser
python manage.py createsuperuser
```

### 6. Load PARC Rules (Optional)

```bash
python manage.py load_parc_rules
```

## 🚀 Running the Application

### Development Mode

```bash
# Terminal 1: Django development server
python manage.py runserver

# Terminal 2: Celery worker
celery -A aletheia worker -l info

# Terminal 3: Celery beat (scheduled tasks)
celery -A aletheia beat -l info
```

Access the application:
- API: http://localhost:8000/api/
- Admin: http://localhost:8000/admin/
- API Docs: http://localhost:8000/api/docs/

### Production Mode

```bash
# Collect static files
python manage.py collectstatic --noinput

# Run with Gunicorn
gunicorn aletheia.wsgi:application --bind 0.0.0.0:8000 --workers 4

# Run Celery with supervisor or systemd
celery -A aletheia worker -l info --concurrency 4
celery -A aletheia beat -l info
```

## 📚 API Documentation

### Authentication Endpoints

#### Register
```http
POST /api/auth/register/
Content-Type: application/json

{
  "email": "user@example.com",
  "username": "username",
  "password": "SecurePass123!",
  "password_confirm": "SecurePass123!",
  "first_name": "John",
  "last_name": "Doe",
  "role": "project_manager"
}
```

#### Login
```http
POST /api/auth/login/
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "SecurePass123!"
}
```

#### Logout
```http
POST /api/auth/logout/
Authorization: Bearer {access_token}
Content-Type: application/json

{
  "refresh": "{refresh_token}"
}
```

### Project Endpoints

#### List Projects
```http
GET /api/projects/
Authorization: Bearer {access_token}
```

#### Create Project
```http
POST /api/projects/
Authorization: Bearer {access_token}
Content-Type: application/json

{
  "name": "Gold Exploration Project",
  "project_code": "GP-2025-001",
  "description": "Gold exploration in Northern Territory",
  "location": "Northern Territory",
  "mineral_type": "gold",
  "status": "active"
}
```

#### Get Project Details
```http
GET /api/projects/{project_id}/
Authorization: Bearer {access_token}
```

### Report Endpoints

#### Upload Report
```http
POST /api/reports/upload/
Authorization: Bearer {access_token}
Content-Type: multipart/form-data

project: {project_id}
title: "Q1 2025 Exploration Report"
file: {file_upload}
```

#### List Reports
```http
GET /api/reports/?project_id={project_id}
Authorization: Bearer {access_token}
```

### Compliance Endpoints

#### Run Compliance Check
```http
POST /api/compliance/check/
Authorization: Bearer {access_token}
Content-Type: application/json

{
  "report_id": "{report_id}",
  "parc_version": "2023",
  "force_reanalyze": false
}
```

#### Get Compliance Results
```http
GET /api/compliance/results/{result_id}/
Authorization: Bearer {access_token}
```

## 🏗️ Project Structure

```
backend_django/
├── aletheia/              # Main project settings
│   ├── settings.py        # Django settings
│   ├── urls.py            # URL routing
│   ├── celery.py          # Celery configuration
│   └── wsgi.py            # WSGI entry point
├── authentication/        # User authentication
│   ├── models.py          # User model
│   ├── serializers.py     # DRF serializers
│   ├── views.py           # API views
│   └── urls.py            # URL routes
├── projects/              # Project management
│   ├── models.py          # Project model
│   ├── serializers.py     # Serializers
│   ├── views.py           # ViewSets
│   └── urls.py            # Routes
├── reports/               # Report management
│   ├── models.py          # Report model
│   ├── serializers.py     # Serializers
│   ├── views.py           # ViewSets
│   ├── tasks.py           # Celery tasks
│   └── urls.py            # Routes
├── compliance/            # Compliance checking
│   ├── models.py          # Compliance models
│   ├── serializers.py     # Serializers
│   ├── views.py           # ViewSets
│   ├── tasks.py           # Celery tasks
│   ├── services/
│   │   ├── analyzer.py    # PARC analyzer
│   │   └── gemini_service.py  # AI integration
│   └── urls.py            # Routes
├── rules/                 # PARC rules management
│   ├── models.py
│   ├── views.py
│   └── urls.py
└── core/                  # Core utilities
    ├── models.py          # AuditLog
    ├── permissions.py     # Custom permissions
    ├── middleware.py      # Custom middleware
    └── utils/
        └── validators.py  # Validation functions
```

## 🧪 Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=. --cov-report=html

# Run specific test file
pytest authentication/tests/test_views.py

# Run specific test
pytest authentication/tests/test_views.py::TestUserRegistration::test_register_success
```

## 🔐 Security Features

- **JWT Authentication**: Secure token-based authentication
- **Password Validation**: Strong password requirements with history tracking
- **Rate Limiting**: Prevent brute force attacks
- **CORS**: Configurable cross-origin resource sharing
- **SQL Injection Prevention**: Django ORM protection
- **XSS Protection**: Template auto-escaping
- **CSRF Protection**: Built-in CSRF middleware
- **Audit Logging**: Complete activity tracking

## 📈 Performance Optimizations

- **Database Indexing**: Optimized indexes for common queries
- **Query Optimization**: select_related and prefetch_related
- **Redis Caching**: Cached frequently accessed data
- **Connection Pooling**: Efficient database connections
- **Async Tasks**: Background processing with Celery
- **File Chunking**: Efficient large file handling

## 🔧 Configuration

### Database Settings

For production, use PostgreSQL with connection pooling:

```python
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'aletheia',
        'USER': 'aletheia_user',
        'PASSWORD': 'secure_password',
        'HOST': 'localhost',
        'PORT': '5432',
        'CONN_MAX_AGE': 600,
        'OPTIONS': {
            'connect_timeout': 10,
        }
    }
}
```

### Celery Settings

Configure Celery for production:

```python
CELERY_BROKER_URL = 'redis://localhost:6379/0'
CELERY_RESULT_BACKEND = 'redis://localhost:6379/0'
CELERY_TASK_TIME_LIMIT = 30 * 60  # 30 minutes
CELERY_WORKER_PREFETCH_MULTIPLIER = 4
CELERY_WORKER_MAX_TASKS_PER_CHILD = 1000
```

## 📊 Monitoring

### Health Checks

```http
GET /api/health/
```

Returns:
- Database connectivity
- Cache connectivity
- Storage availability

### Logging

Logs are stored in:
- Console (development)
- File: `logs/django.log`
- Sentry (production, if configured)

## 🚢 Deployment

### Docker Deployment

```bash
# Build image
docker build -t aletheia-django .

# Run container
docker-compose up -d
```

### Manual Deployment

1. Set up PostgreSQL and Redis
2. Install dependencies: `pip install -r requirements.txt`
3. Configure environment variables
4. Run migrations: `python manage.py migrate`
5. Collect static files: `python manage.py collectstatic`
6. Start Gunicorn: `gunicorn aletheia.wsgi:application`
7. Start Celery workers
8. Configure Nginx as reverse proxy

## 📝 License

[Your License Here]

## 👥 Contributors

- Herbert Alemi - Initial work

## 🙏 Acknowledgments

- Google Gemini AI for compliance analysis
- Django and DRF communities
- PARC standards organization

## 📞 Support

For issues and questions:
- GitHub Issues: https://github.com/alemiherbert/aletheia-ai/issues
- Email: herbert.alemi@example.com

---

**Built with ❤️ using Django REST Framework**
