"""
Core models for Aletheia AI.
"""

import uuid
from django.db import models


class TimestampedModel(models.Model):
    """Abstract base model with timestamps."""
    
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        abstract = True


class AuditLog(models.Model):
    """Audit log for tracking system activities and user actions."""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        'authentication.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_logs'
    )
    action = models.CharField(
        max_length=100,
        db_index=True,
        help_text='Action performed (e.g., user_login, upload_report, run_compliance_check)'
    )
    resource_type = models.CharField(
        max_length=50,
        blank=True,
        db_index=True,
        help_text='Type of resource affected (e.g., project, report, user)'
    )
    resource_id = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        help_text='ID of the affected resource'
    )
    details = models.JSONField(
        default=dict,
        blank=True,
        help_text='Additional details about the action'
    )
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = 'audit log'
        verbose_name_plural = 'audit logs'
        indexes = [
            models.Index(fields=['-created_at']),
            models.Index(fields=['user', '-created_at']),
            models.Index(fields=['action', '-created_at']),
            models.Index(fields=['resource_type', 'resource_id']),
        ]
    
    def __str__(self):
        username = self.user.username if self.user else 'System'
        return f"{self.action} by {username} at {self.created_at}"
