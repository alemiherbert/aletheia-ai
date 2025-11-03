"""Rules serializers."""
from rest_framework import serializers
from .models import PARCRule


class PARCRuleSerializer(serializers.ModelSerializer):
    """Serializer for PARCRule model."""
    
    class Meta:
        model = PARCRule
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at']
