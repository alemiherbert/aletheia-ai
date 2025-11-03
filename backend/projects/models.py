"""Project models."""
import uuid
from django.db import models
from django.core.validators import RegexValidator
from core.models import TimestampedModel


class ProjectStatus(models.TextChoices):
    """Project status choices."""
    DRAFT = 'draft', 'Draft'
    ACTIVE = 'active', 'Active'
    UNDER_REVIEW = 'under_review', 'Under Review'
    COMPLETED = 'completed', 'Completed'
    ARCHIVED = 'archived', 'Archived'


class Project(TimestampedModel):
    """Mining exploration project model."""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200, db_index=True)
    description = models.TextField(blank=True)
    project_code = models.CharField(
        max_length=50,
        unique=True,
        null=True,
        blank=True,
        db_index=True,
        validators=[
            RegexValidator(
                regex=r'^[A-Z0-9-]+$',
                message='Project code must contain only uppercase letters, numbers, and hyphens'
            )
        ],
        help_text='Unique project identifier (e.g., MN-2023-001)'
    )
    owner = models.ForeignKey(
        'authentication.User',
        on_delete=models.CASCADE,
        related_name='projects'
    )
    status = models.CharField(
        max_length=20,
        choices=ProjectStatus.choices,
        default=ProjectStatus.DRAFT,
        db_index=True
    )
    location = models.CharField(max_length=255, blank=True)
    mineral_type = models.CharField(max_length=100, blank=True, db_index=True)
    metadata = models.JSONField(default=dict, blank=True)
    
    class Meta:
        ordering = ['-updated_at', '-created_at']
        indexes = [
            models.Index(fields=['owner', '-created_at']),
            models.Index(fields=['status', '-created_at']),
            models.Index(fields=['owner', 'status']),
        ]
        verbose_name = 'project'
        verbose_name_plural = 'projects'
    
    def __str__(self):
        return f"{self.project_code} - {self.name}"
    
    @property
    def report_count(self):
        """Get the total number of reports for this project."""
        return self.reports.count()
    
    @property
    def latest_compliance_status(self):
        """Get the latest compliance result for this project."""
        from compliance.models import ComplianceResult
        latest = ComplianceResult.objects.filter(
            project=self
        ).order_by('-created_at').first()
        
        if latest:
            return {
                'level': latest.compliance_level,
                'score': latest.overall_score,
                'date': latest.created_at.isoformat()
            }
        return None
