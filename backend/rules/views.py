"""Rules views."""
from rest_framework import viewsets, permissions
from .models import PARCRule
from .serializers import PARCRuleSerializer


class PARCRuleViewSet(viewsets.ModelViewSet):
    """ViewSet for PARCRule model."""
    
    queryset = PARCRule.objects.filter(is_active=True)
    serializer_class = PARCRuleSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_permissions(self):
        """Only admins and compliance officers can modify rules."""
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [permissions.IsAdminUser()]
        return super().get_permissions()
