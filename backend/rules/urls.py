"""Rules URLs."""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import PARCRuleViewSet

router = DefaultRouter()
router.register(r'', PARCRuleViewSet, basename='parc-rule')

urlpatterns = [
    path('', include(router.urls)),
]
