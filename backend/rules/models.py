"""PARC Rules models."""
from django.db import models
from core.models import TimestampedModel


class PARCRule(TimestampedModel):
    """PARC compliance rule model."""
    
    rule_id = models.CharField(max_length=20, unique=True, db_index=True)
    section = models.CharField(max_length=100)
    title = models.CharField(max_length=255)
    description = models.TextField()
    requirements = models.JSONField(default=list)
    priority = models.IntegerField(default=1)
    is_active = models.BooleanField(default=True)
    parc_version = models.CharField(max_length=10, default='2023')
    
    class Meta:
        ordering = ['rule_id']
        indexes = [
            models.Index(fields=['rule_id']),
            models.Index(fields=['section']),
        ]
    
    def __str__(self):
        return f"{self.rule_id} - {self.title}"
