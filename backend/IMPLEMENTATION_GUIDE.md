# Django Backend Implementation Guide

## Quick Start

This guide helps you complete the Django backend porting from Flask while making it better and more efficient.

## What's Already Done ✓

### 1. Enhanced Models
- **Projects**: Added UUID keys, project_code validation, better indexes
- **Reports**: Added file hashing, size tracking, text extraction fields
- **Compliance**: Split into ComplianceResult and RuleResult models
- **Core**: Enhanced AuditLog for comprehensive tracking
- **Authentication**: Robust User model with RBAC

### 2. Core Utilities
- **Validators** (`core/utils/validators.py`): Email, password, file, PARC rule validation
- **Permissions** (`core/permissions.py`): Role-based permissions for DRF
- **Gemini Service** (`compliance/services/gemini_service.py`): AI analysis integration

## Step-by-Step Completion Guide

### Step 1: Update Django Settings

Edit `aletheia/settings.py` and add:

```python
# At the top
import os
from datetime import timedelta

# Add to INSTALLED_APPS
INSTALLED_APPS = [
    # ...existing apps...
    'django_celery_beat',
    'django_celery_results',
]

# JWT Settings
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(hours=1),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=30),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': True,
    'ALGORITHM': 'HS256',
    'SIGNING_KEY': SECRET_KEY,
    'AUTH_HEADER_TYPES': ('Bearer',),
}

# File Upload Settings
MAX_UPLOAD_SIZE = 50 * 1024 * 1024  # 50MB
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024  # 5MB
ALLOWED_UPLOAD_EXTENSIONS = ['pdf', 'doc', 'docx']

# Gemini AI Configuration
GEMINI_API_KEY = env('GEMINI_API_KEY', default='')
GEMINI_MODEL = env('GEMINI_MODEL', default='gemini-2.0-flash-exp')
GEMINI_MAX_TOKENS = env.int('GEMINI_MAX_TOKENS', default=8192)
GEMINI_TEMPERATURE = env.float('GEMINI_TEMPERATURE', default=0.1)
GEMINI_THINKING_BUDGET = env.int('GEMINI_THINKING_BUDGET', default=10000)

# PARC Rules Configuration
PARC_RULES_PATH = os.path.join(BASE_DIR.parent, 'backend', 'parc_rules')
PARC_VERSION = '2023'

# Celery Configuration
CELERY_BROKER_URL = env('CELERY_BROKER_URL', default='redis://localhost:6379/0')
CELERY_RESULT_BACKEND = env('CELERY_RESULT_BACKEND', default='redis://localhost:6379/0')
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 30 * 60  # 30 minutes

# Caching
CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': env('REDIS_URL', default='redis://localhost:6379/1'),
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
        },
        'KEY_PREFIX': 'aletheia',
        'TIMEOUT': 3600,  # 1 hour
    }
}

# Update MIDDLEWARE - add our custom middleware
MIDDLEWARE = [
    # ...existing middleware...
    'core.middleware.RequestLoggingMiddleware',
    'core.middleware.AuditLogMiddleware',
    'core.middleware.SecurityHeadersMiddleware',
]

# REST Framework Throttling
REST_FRAMEWORK['DEFAULT_THROTTLE_CLASSES'] = [
    'rest_framework.throttling.AnonRateThrottle',
    'rest_framework.throttling.UserRateThrottle',
]
REST_FRAMEWORK['DEFAULT_THROTTLE_RATES'] = {
    'anon': '100/hour',
    'user': '1000/hour',
    'login': '5/minute',
    'register': '3/hour',
}
```

### Step 2: Create Celery Configuration

Create `aletheia/celery.py`:

```python
import os
from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'aletheia.settings')

app = Celery('aletheia')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()
```

Update `aletheia/__init__.py`:

```python
from .celery import app as celery_app

__all__ = ('celery_app',)
```

### Step 3: Create Celery Tasks

Create `compliance/tasks.py`:

```python
from celery import shared_task
from django.utils import timezone
import logging

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3)
def analyze_report_compliance(self, report_id, parc_version='2023', user_id=None):
    \"\"\"
    Async task to analyze report compliance with PARC standards.
    \"\"\"
    from reports.models import Report, ReportStatus
    from compliance.services.analyzer import PARCComplianceAnalyzer
    
    try:
        report = Report.objects.get(id=report_id)
        report.status = ReportStatus.PROCESSING
        report.save()
        
        analyzer = PARCComplianceAnalyzer(parc_version=parc_version)
        result = analyzer.analyze_report(report, user_id=user_id)
        
        report.status = ReportStatus.ANALYZED
        report.processed_at = timezone.now()
        report.save()
        
        return {'success': True, 'result_id': str(result.id)}
        
    except Exception as e:
        logger.error(f"Compliance analysis failed for report {report_id}: {e}")
        report.status = ReportStatus.FAILED
        report.processing_notes = str(e)
        report.save()
        
        # Retry with exponential backoff
        raise self.retry(exc=e, countdown=60 * (2 ** self.request.retries))
```

### Step 4: Create Main API ViewSets

Create `projects/views.py`:

```python
from rest_framework import viewsets, filters, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from core.permissions import IsOwnerOrComplianceOfficer, CanManageProjects
from .models import Project
from .serializers import ProjectSerializer, ProjectDetailSerializer


class ProjectViewSet(viewsets.ModelViewSet):
    \"\"\"ViewSet for managing mining exploration projects.\"\"\"
    
    queryset = Project.objects.all().select_related('owner')
    permission_classes = [IsOwnerOrComplianceOfficer]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['status', 'mineral_type', 'owner']
    search_fields = ['name', 'project_code', 'description', 'location']
    ordering_fields = ['created_at', 'updated_at', 'name']
    ordering = ['-updated_at']
    
    def get_serializer_class(self):
        if self.action == 'retrieve':
            return ProjectDetailSerializer
        return ProjectSerializer
    
    def get_queryset(self):
        user = self.request.user
        if user.can_manage_projects():
            return self.queryset
        return self.queryset.filter(owner=user)
    
    @action(detail=True, methods=['get'])
    def reports(self, request, pk=None):
        \"\"\"Get all reports for a project.\"\"\"
        project = self.get_object()
        reports = project.reports.all()
        
        from reports.serializers import ReportSerializer
        serializer = ReportSerializer(reports, many=True, context={'request': request})
        return Response(serializer.data)
```

### Step 5: Create Authentication Views

Create `authentication/views.py`:

```python
from rest_framework import status, generics
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.tokens import RefreshToken
from .serializers import (
    UserSerializer, UserCreateSerializer,
    PasswordChangeSerializer, LoginSerializer
)


class RegisterView(generics.CreateAPIView):
    \"\"\"User registration endpoint.\"\"\"
    serializer_class = UserCreateSerializer
    permission_classes = [AllowAny]
    throttle_scope = 'register'


class LoginView(TokenObtainPairView):
    \"\"\"User login endpoint.\"\"\"
    serializer_class = LoginSerializer
    permission_classes = [AllowAny]
    throttle_scope = 'login'
    
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        user = serializer.validated_data['user']
        user.update_last_login()
        
        refresh = RefreshToken.for_user(user)
        
        return Response({
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'user': UserSerializer(user).data
        })


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def logout_view(request):
    \"\"\"Logout endpoint - blacklist refresh token.\"\"\"
    try:
        refresh_token = request.data.get('refresh')
        token = RefreshToken(refresh_token)
        token.blacklist()
        return Response({'detail': 'Successfully logged out'})
    except Exception:
        return Response(
            {'detail': 'Invalid token'},
            status=status.HTTP_400_BAD_REQUEST
        )
```

### Step 6: Configure URLs

Update `aletheia/urls.py`:

```python
from django.contrib import admin
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from drf_yasg.views import get_schema_view
from drf_yasg import openapi

# API Documentation
schema_view = get_schema_view(
    openapi.Info(
        title="Aletheia AI API",
        default_version='v1',
        description="Mining Exploration Report Compliance Checker",
    ),
    public=True,
)

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/auth/', include('authentication.urls')),
    path('api/', include('projects.urls')),
    path('api/', include('reports.urls')),
    path('api/', include('compliance.urls')),
    path('api/', include('rules.urls')),
    
    # API Documentation
    path('api/docs/', schema_view.with_ui('swagger', cache_timeout=0)),
    path('api/redoc/', schema_view.with_ui('redoc', cache_timeout=0)),
]
```

### Step 7: Create Migrations

```bash
cd backend_django
python manage.py makemigrations
python manage.py migrate
```

### Step 8: Create Superuser

```bash
python manage.py createsuperuser
```

### Step 9: Run Development Server

```bash
# Terminal 1: Django server
python manage.py runserver

# Terminal 2: Celery worker
celery -A aletheia worker -l info

# Terminal 3: Celery beat (for scheduled tasks)
celery -A aletheia beat -l info
```

## Testing the API

### 1. Register a User
```bash
curl -X POST http://localhost:8000/api/auth/register/ \
  -H "Content-Type: application/json" \
  -d '{
    "email": "test@example.com",
    "username": "testuser",
    "password": "SecurePass123!",
    "password_confirm": "SecurePass123!",
    "first_name": "Test",
    "last_name": "User",
    "role": "project_manager"
  }'
```

### 2. Login
```bash
curl -X POST http://localhost:8000/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{
    "email": "test@example.com",
    "password": "SecurePass123!"
  }'
```

### 3. Create a Project
```bash
curl -X POST http://localhost:8000/api/projects/ \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Gold Exploration Project",
    "project_code": "GP-2025-001",
    "description": "Gold exploration in Northern Region",
    "location": "Northern Territory",
    "mineral_type": "gold",
    "status": "active"
  }'
```

## Next Steps

1. **Implement remaining ViewSets** (reports, compliance)
2. **Add more Celery tasks** (PDF processing, email notifications)
3. **Write comprehensive tests**
4. **Set up CI/CD pipeline**
5. **Configure production settings**
6. **Set up monitoring (Sentry, Prometheus)**

## Benefits Over Flask Version

1. **Better ORM**: Django ORM is more intuitive than SQLAlchemy
2. **Admin Interface**: Built-in admin for data management
3. **Cleaner Code**: Less boilerplate with Django/DRF
4. **Better Testing**: Django's test framework is more robust
5. **Async Support**: Native async views and middleware
6. **Ecosystem**: Larger package ecosystem
7. **Security**: More security features out of the box
8. **Documentation**: Auto-generated API docs with Swagger
9. **Scalability**: Better support for horizontal scaling
10. **Maintainability**: Clearer separation of concerns

## Resources

- [Django Documentation](https://docs.djangoproject.com/)
- [Django REST Framework](https://www.django-rest-framework.org/)
- [Celery Documentation](https://docs.celeryproject.org/)
- [PostgreSQL Best Practices](https://wiki.postgresql.org/wiki/Don't_Do_This)
