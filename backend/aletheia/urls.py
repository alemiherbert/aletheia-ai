"""
URL Configuration for Aletheia AI.
"""

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from rest_framework import permissions
from drf_yasg.views import get_schema_view
from drf_yasg import openapi

# API Documentation
schema_view = get_schema_view(
    openapi.Info(
        title="Aletheia AI API",
        default_version='v1',
        description="AI-powered compliance checker for mining exploration reports against PARC Standard",
        terms_of_service="https://www.yoursite.com/terms/",
        contact=openapi.Contact(email="contact@aletheia.local"),
        license=openapi.License(name="MIT License"),
    ),
    public=True,
    permission_classes=(permissions.AllowAny,),
)

urlpatterns = [
    # Admin
    path('admin/', admin.site.urls),
    
    # API Documentation
    path('swagger/', schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),
    path('redoc/', schema_view.with_ui('redoc', cache_timeout=0), name='schema-redoc'),
    path('swagger.json', schema_view.without_ui(cache_timeout=0), name='schema-json'),
    
    # Health Check
    path('health/', include('health_check.urls')),
    
    # API v1
    path('api/v1/auth/', include('authentication.urls')),
    path('api/v1/projects/', include('projects.urls')),
    path('api/v1/reports/', include('reports.urls')),
    path('api/v1/compliance/', include('compliance.urls')),
    path('api/v1/rules/', include('rules.urls')),
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
