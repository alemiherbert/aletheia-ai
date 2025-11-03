"""Compliance serializers."""
from rest_framework import serializers
from .models import ComplianceResult, RuleResult, ComplianceLevel, Criticality


class RuleResultSerializer(serializers.ModelSerializer):
    """Serializer for individual rule results."""
    
    class Meta:
        model = RuleResult
        fields = [
            'id', 'rule_id', 'rule_description', 'passed', 'score',
            'weight', 'criticality', 'evidence_found', 'evidence_location',
            'ai_confidence', 'failure_reason', 'recommendations',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class ComplianceResultSerializer(serializers.ModelSerializer):
    """Serializer for compliance analysis results."""
    
    analyzer_name = serializers.CharField(source='analyzed_by.full_name', read_only=True)
    pass_rate = serializers.ReadOnlyField()
    rule_results = RuleResultSerializer(many=True, read_only=True)
    
    class Meta:
        model = ComplianceResult
        fields = [
            'id', 'project', 'report', 'parc_version', 'overall_score',
            'compliance_level', 'total_rules_checked', 'rules_passed',
            'rules_failed', 'critical_failures', 'analysis_duration',
            'ai_model_version', 'analyzed_by', 'analyzer_name',
            'detailed_results', 'recommendations', 'task_id', 'pass_rate',
            'rule_results', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'overall_score', 'compliance_level', 'total_rules_checked',
            'rules_passed', 'rules_failed', 'critical_failures',
            'analysis_duration', 'ai_model_version', 'analyzed_by',
            'detailed_results', 'recommendations', 'task_id',
            'created_at', 'updated_at'
        ]


class ComplianceResultListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing compliance results."""
    
    analyzer_name = serializers.CharField(source='analyzed_by.full_name', read_only=True)
    report_title = serializers.CharField(source='report.title', read_only=True)
    project_name = serializers.CharField(source='project.name', read_only=True)
    
    class Meta:
        model = ComplianceResult
        fields = [
            'id', 'project', 'project_name', 'report', 'report_title',
            'parc_version', 'overall_score', 'compliance_level',
            'total_rules_checked', 'rules_passed', 'rules_failed',
            'critical_failures', 'analyzer_name', 'created_at'
        ]
