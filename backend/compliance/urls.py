"""Compliance URLs."""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import ComplianceResultViewSet

router = DefaultRouter()
router.register(r'results', ComplianceResultViewSet, basename='compliance-result')

urlpatterns = [
    path('', include(router.urls)),
]
