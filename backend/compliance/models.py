"""Compliance models."""
import uuid
from django.db import models
from core.models import TimestampedModel


class ComplianceLevel(models.TextChoices):
    """Compliance level choices."""
    COMPLIANT = 'compliant', 'Compliant'
    PARTIALLY_COMPLIANT = 'partially_compliant', 'Partially Compliant'
    NON_COMPLIANT = 'non_compliant', 'Non-Compliant'
    PENDING = 'pending', 'Pending'


class Criticality(models.TextChoices):
    """Rule criticality levels."""
    CRITICAL = 'critical', 'Critical'
    MAJOR = 'major', 'Major'
    MINOR = 'minor', 'Minor'


class ComplianceResult(TimestampedModel):
    """Compliance analysis results model - renamed from ComplianceAnalysis."""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        'projects.Project',
        on_delete=models.CASCADE,
        related_name='compliance_results'
    )
    report = models.ForeignKey(
        'reports.Report',
        on_delete=models.CASCADE,
        related_name='compliance_analyses'
    )
    parc_version = models.CharField(max_length=10, default='2023', db_index=True)
    
    # Overall compliance metrics
    overall_score = models.FloatField(default=0.0, help_text='Overall compliance score (0-100)')
    compliance_level = models.CharField(
        max_length=20,
        choices=ComplianceLevel.choices,
        default=ComplianceLevel.PENDING,
        db_index=True
    )
    total_rules_checked = models.IntegerField(default=0)
    rules_passed = models.IntegerField(default=0)
    rules_failed = models.IntegerField(default=0)
    critical_failures = models.IntegerField(default=0)
    
    # Analysis metadata
    analysis_duration = models.FloatField(
        null=True,
        blank=True,
        help_text='Analysis duration in seconds'
    )
    ai_model_version = models.CharField(max_length=50, blank=True)
    analyzed_by = models.ForeignKey(
        'authentication.User',
        on_delete=models.SET_NULL,
        null=True,
        related_name='compliance_analyses_performed'
    )
    
    # Detailed results (JSON)
    detailed_results = models.JSONField(default=dict, blank=True)
    recommendations = models.JSONField(default=list, blank=True)
    
    # Task tracking
    task_id = models.CharField(max_length=100, blank=True, null=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = 'compliance result'
        verbose_name_plural = 'compliance results'
        indexes = [
            models.Index(fields=['report', '-created_at']),
            models.Index(fields=['project', '-created_at']),
            models.Index(fields=['compliance_level']),
            models.Index(fields=['parc_version', '-created_at']),
        ]
    
    def __str__(self):
        return f"Analysis for {self.report.title} - {self.compliance_level}"
    
    @property
    def pass_rate(self):
        """Calculate the pass rate percentage."""
        if self.total_rules_checked == 0:
            return 0.0
        return (self.rules_passed / self.total_rules_checked) * 100


class RuleResult(TimestampedModel):
    """Individual PARC rule compliance results."""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    compliance_result = models.ForeignKey(
        'ComplianceResult',
        on_delete=models.CASCADE,
        related_name='rule_results'
    )
    rule_id = models.CharField(
        max_length=50,
        db_index=True,
        help_text='PARC rule identifier (e.g., PARC-COMP-001)'
    )
    rule_description = models.TextField()
    
    # Rule evaluation results
    passed = models.BooleanField(default=False, db_index=True)
    score = models.FloatField(default=0.0, help_text='Individual rule score (0-100)')
    weight = models.IntegerField(default=1, help_text='Rule importance weight')
    criticality = models.CharField(
        max_length=20,
        choices=Criticality.choices,
        default=Criticality.MINOR
    )
    
    # Evidence and analysis
    evidence_found = models.TextField(
        blank=True,
        help_text='Text snippets that support/contradict compliance'
    )
    evidence_location = models.CharField(
        max_length=200,
        blank=True,
        help_text='Page/section where evidence was found'
    )
    ai_confidence = models.FloatField(
        null=True,
        blank=True,
        help_text='AI confidence in the result (0-1)'
    )
    failure_reason = models.TextField(
        blank=True,
        help_text='Why the rule failed (if it did)'
    )
    recommendations = models.TextField(
        blank=True,
        help_text='Specific recommendations for this rule'
    )
    
    class Meta:
        ordering = ['-criticality', 'rule_id']
        verbose_name = 'rule result'
        verbose_name_plural = 'rule results'
        indexes = [
            models.Index(fields=['compliance_result', 'rule_id']),
            models.Index(fields=['passed']),
            models.Index(fields=['criticality']),
        ]
    
    def __str__(self):
        status = "PASS" if self.passed else "FAIL"
        return f"{self.rule_id}: {status}"
