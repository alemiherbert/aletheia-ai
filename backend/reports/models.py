"""Report models."""
import uuid
import hashlib
from django.db import models
from django.core.validators import FileExtensionValidator
from core.models import TimestampedModel


class ReportStatus(models.TextChoices):
    """Report status choices."""
    UPLOADED = 'uploaded', 'Uploaded'
    PROCESSING = 'processing', 'Processing'
    ANALYZED = 'analyzed', 'Analyzed'
    FAILED = 'failed', 'Failed'


def report_upload_path(instance, filename):
    """Generate upload path for reports."""
    return f'reports/{instance.project.id}/{filename}'


class Report(TimestampedModel):
    """Mining exploration report model."""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        'projects.Project',
        on_delete=models.CASCADE,
        related_name='reports'
    )
    title = models.CharField(max_length=255, db_index=True)
    file = models.FileField(
        upload_to=report_upload_path,
        validators=[FileExtensionValidator(
            allowed_extensions=['pdf', 'doc', 'docx']
        )],
        max_length=500
    )
    filename = models.CharField(max_length=255, blank=True, default='')
    file_size = models.BigIntegerField(null=True, blank=True, help_text='File size in bytes')
    file_hash = models.CharField(max_length=64, blank=True, db_index=True)
    mime_type = models.CharField(max_length=100, blank=True)
    
    status = models.CharField(
        max_length=20,
        choices=ReportStatus.choices,
        default=ReportStatus.UPLOADED,
        db_index=True
    )
    uploaded_by = models.ForeignKey(
        'authentication.User',
        on_delete=models.SET_NULL,
        null=True,
        related_name='uploaded_reports'
    )
    
    # Text extraction and processing
    extracted_text = models.TextField(blank=True)
    page_count = models.IntegerField(null=True, blank=True)
    processing_notes = models.TextField(blank=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    
    metadata = models.JSONField(default=dict, blank=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['project', '-created_at']),
            models.Index(fields=['status', '-created_at']),
            models.Index(fields=['project', 'status']),
        ]
        verbose_name = 'report'
        verbose_name_plural = 'reports'
    
    def __str__(self):
        return self.title
    
    def save(self, *args, **kwargs):
        """Override save to compute file hash and extract metadata."""
        if self.file and not self.file_hash:
            # Compute SHA-256 hash of the file
            hasher = hashlib.sha256()
            for chunk in self.file.chunks():
                hasher.update(chunk)
            self.file_hash = hasher.hexdigest()
            
            # Set file size
            self.file_size = self.file.size
            
            # Set filename if not set
            if not self.filename:
                self.filename = self.file.name
        
        super().save(*args, **kwargs)
    
    @property
    def latest_compliance(self):
        """Get the latest compliance result for this report."""
        latest = self.compliance_analyses.order_by('-created_at').first()
        if latest:
            return {
                'level': latest.compliance_level,
                'score': latest.overall_score,
                'date': latest.created_at.isoformat()
            }
        return None
