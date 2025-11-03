# Quick Start Guide - Django Backend

## 🚀 Get Started in 5 Minutes

### Prerequisites
```bash
# Check versions
python --version  # Should be 3.10+
psql --version    # PostgreSQL 13+
redis-cli ping    # Should return PONG
```

### Installation

```bash
# 1. Navigate to Django backend
cd backend

# 2. Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Copy environment file
cp .env.example .env

# 5. Edit .env with your values
nano .env  # or use your favorite editor
```

### Database Setup

```bash
# Create database
createdb aletheia

# Run migrations
python manage.py migrate

# Create superuser
python manage.py createsuperuser
```

### Run Services

```bash
# Terminal 1: Django
python manage.py runserver

# Terminal 2: Celery Worker
celery -A aletheia worker -l info

# Terminal 3: Celery Beat (optional)
celery -A aletheia beat -l info
```

## 📝 Environment Variables

### Required
```env
SECRET_KEY=your-secret-key-here
DATABASE_URL=postgresql://user:password@localhost:5432/aletheia
GEMINI_API_KEY=your-gemini-api-key
```

### Optional
```env
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
REDIS_URL=redis://localhost:6379/0
CORS_ALLOWED_ORIGINS=http://localhost:3000
```

## 🔑 API Quick Reference

### Base URL
```
http://localhost:8000/api/
```

### Authentication

#### Register
```bash
curl -X POST http://localhost:8000/api/auth/register/ \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "username": "testuser",
    "password": "SecurePass123!",
    "password_confirm": "SecurePass123!",
    "first_name": "Test",
    "last_name": "User",
    "role": "project_manager"
  }'
```

#### Login
```bash
curl -X POST http://localhost:8000/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "password": "SecurePass123!"
  }'
# Response: {"access": "...", "refresh": "...", "user": {...}}
```

#### Use Token
```bash
# Add to all requests:
-H "Authorization: Bearer YOUR_ACCESS_TOKEN"
```

### Projects

#### Create Project
```bash
curl -X POST http://localhost:8000/api/projects/ \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Gold Project",
    "project_code": "GP-2025-001",
    "location": "Northern Territory",
    "mineral_type": "gold",
    "status": "active"
  }'
```

#### List Projects
```bash
curl -X GET http://localhost:8000/api/projects/ \
  -H "Authorization: Bearer TOKEN"
```

### Reports

#### Upload Report
```bash
curl -X POST http://localhost:8000/api/reports/upload/ \
  -H "Authorization: Bearer TOKEN" \
  -F "project=PROJECT_ID" \
  -F "title=Q1 2025 Report" \
  -F "file=@/path/to/report.pdf"
```

#### List Reports
```bash
curl -X GET http://localhost:8000/api/reports/ \
  -H "Authorization: Bearer TOKEN"
```

### Compliance

#### Run Analysis
```bash
curl -X POST http://localhost:8000/api/compliance/check/ \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "report_id": "REPORT_ID",
    "parc_version": "2023"
  }'
```

#### Get Results
```bash
curl -X GET http://localhost:8000/api/compliance/results/RESULT_ID/ \
  -H "Authorization: Bearer TOKEN"
```

## 🛠️ Common Commands

### Database
```bash
# Create migration
python manage.py makemigrations

# Apply migrations
python manage.py migrate

# Rollback migration
python manage.py migrate app_name migration_name

# Reset database
python manage.py flush

# Database shell
python manage.py dbshell
```

### Development
```bash
# Django shell
python manage.py shell

# Run tests
pytest

# Check for issues
python manage.py check

# Show URLs
python manage.py show_urls  # if django-extensions installed
```

### User Management
```bash
# Create superuser
python manage.py createsuperuser

# Change password
python manage.py changepassword username
```

### Static Files
```bash
# Collect static files
python manage.py collectstatic

# Clear cache
python manage.py clear_cache  # if available
```

## 📚 Documentation URLs

- API Docs: http://localhost:8000/api/docs/
- ReDoc: http://localhost:8000/api/redoc/
- Admin: http://localhost:8000/admin/

## 🐛 Troubleshooting

### Database Connection Error
```bash
# Check PostgreSQL is running
sudo systemctl status postgresql

# Check credentials in .env
echo $DATABASE_URL
```

### Redis Connection Error
```bash
# Check Redis is running
redis-cli ping

# Check Redis URL
echo $REDIS_URL
```

### Celery Not Working
```bash
# Check broker connection
celery -A aletheia inspect ping

# Check active workers
celery -A aletheia inspect active
```

### Import Errors
```bash
# Reinstall dependencies
pip install -r requirements.txt --force-reinstall

# Check Python version
python --version
```

### Migration Conflicts
```bash
# Show migrations
python manage.py showmigrations

# Fake a migration
python manage.py migrate --fake app_name migration_name

# Reset migrations (careful!)
python manage.py migrate app_name zero
```

## 📊 Health Checks

### Check Application Health
```bash
curl http://localhost:8000/api/health/
```

### Check Database
```bash
python manage.py check --database default
```

### Check Celery
```bash
celery -A aletheia inspect stats
```

## 🔒 Security Checklist

- [ ] Change `SECRET_KEY` in production
- [ ] Set `DEBUG=False` in production
- [ ] Configure `ALLOWED_HOSTS` properly
- [ ] Use HTTPS in production
- [ ] Set up firewall rules
- [ ] Enable rate limiting
- [ ] Configure CORS properly
- [ ] Use strong database passwords
- [ ] Keep dependencies updated
- [ ] Enable security middleware

## 📈 Performance Tips

1. **Use select_related/prefetch_related**
   ```python
   Project.objects.select_related('owner').all()
   ```

2. **Add database indexes**
   ```python
   class Meta:
       indexes = [models.Index(fields=['field_name'])]
   ```

3. **Use caching**
   ```python
   from django.core.cache import cache
   cache.set('key', 'value', 3600)
   ```

4. **Optimize queries**
   ```bash
   # Use Django Debug Toolbar
   pip install django-debug-toolbar
   ```

5. **Monitor with logging**
   ```python
   import logging
   logger = logging.getLogger(__name__)
   logger.info('Message')
   ```

## 🎯 Next Steps

1. Read `README.md` for comprehensive docs
2. Check `IMPLEMENTATION_GUIDE.md` for detailed setup
3. Review `MIGRATION_COMPLETE_SUMMARY.md` for architecture
4. Explore API at http://localhost:8000/api/docs/
5. Try example requests above
6. Build your first feature!

## 💡 Tips

- Use **Django Debug Toolbar** in development
- Install **django-extensions** for extra commands
- Use **ipython** for better shell experience
- Enable **django-silk** for query profiling
- Set up **pre-commit** hooks for code quality

## 📞 Getting Help

- Documentation: Check `/docs` folder
- API Docs: http://localhost:8000/api/docs/
- Django Docs: https://docs.djangoproject.com/
- DRF Docs: https://www.django-rest-framework.org/
- Stack Overflow: Tag with `django` and `django-rest-framework`

---

**Happy Coding! 🚀**
