"""Compliance views."""
import logging
from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from reports.models import Report
from .models import ComplianceResult, RuleResult
from .serializers import ComplianceResultSerializer, ComplianceResultListSerializer, RuleResultSerializer
from .services import ComplianceAnalyzer

logger = logging.getLogger(__name__)


class ComplianceResultViewSet(viewsets.ModelViewSet):
    """ViewSet for ComplianceResult model."""
    
    serializer_class = ComplianceResultSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_serializer_class(self):
        """Use list serializer for list action."""
        if self.action == 'list':
            return ComplianceResultListSerializer
        return ComplianceResultSerializer
    
    def get_queryset(self):
        """Filter analyses based on user access."""
        user = self.request.user
        queryset = ComplianceResult.objects.select_related(
            'project', 'report', 'analyzed_by'
        ).prefetch_related('rule_results')
        
        if user.is_admin() or user.can_manage_projects():
            return queryset
        return queryset.filter(report__project__owner=user)
    
    def perform_create(self, serializer):
        """Set analyzed_by to current user."""
        serializer.save(analyzed_by=self.request.user)
    
    @action(detail=True, methods=['get'])
    def rule_results(self, request, pk=None):
        """Get detailed rule results for a compliance analysis."""
        compliance_result = self.get_object()
        rule_results = compliance_result.rule_results.all()
        serializer = RuleResultSerializer(rule_results, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['post'])
    def analyze_report(self, request):
        """
        Trigger compliance analysis for a report.
        
        Request body:
        {
            "report_id": "uuid",
            "parc_version": "2023",  // optional
            "use_ai": true  // optional, default true
        }
        """
        report_id = request.data.get('report_id')
        parc_version = request.data.get('parc_version', '2023')
        use_ai = request.data.get('use_ai', True)
        
        if not report_id:
            return Response(
                {'error': 'report_id is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            # Get report
            report = Report.objects.select_related('project').get(id=report_id)
            
            # Check permissions
            if not (request.user.is_admin() or 
                    request.user.can_manage_projects() or
                    report.project.owner == request.user):
                return Response(
                    {'error': 'You do not have permission to analyze this report'},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            # Check if report has a file
            if not report.file:
                return Response(
                    {'error': 'Report has no file attached'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            logger.info(f"Starting compliance analysis for report {report_id} by user {request.user.email}")
            
            # Initialize analyzer
            analyzer = ComplianceAnalyzer(
                use_ai=use_ai,
                parc_version=parc_version
            )
            
            # Run analysis
            try:
                compliance_score = analyzer.analyze_report(
                    report_instance=report,
                    save_results=True,
                    analyzed_by_user=request.user
                )
                
                # Get the saved result
                compliance_result = ComplianceResult.objects.filter(
                    report=report
                ).order_by('-created_at').first()
                
                if compliance_result:
                    serializer = ComplianceResultSerializer(compliance_result)
                    return Response({
                        'status': 'success',
                        'message': 'Compliance analysis completed',
                        'result': serializer.data,
                        'summary': {
                            'overall_score': compliance_score.overall_score,
                            'compliance_category': compliance_score.compliance_category.value,
                            'total_rules_checked': compliance_score.total_rules_checked,
                            'rules_passed': compliance_score.rules_passed,
                            'rules_failed': compliance_score.rules_failed,
                            'critical_failures': compliance_score.critical_failures,
                            'recommendations': compliance_score.recommendations,
                        }
                    }, status=status.HTTP_200_OK)
                else:
                    return Response({
                        'status': 'success',
                        'message': 'Analysis completed but results not found',
                    }, status=status.HTTP_200_OK)
            
            except Exception as e:
                logger.error(f"Analysis failed: {str(e)}", exc_info=True)
                return Response(
                    {'error': f'Analysis failed: {str(e)}'},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )
        
        except Report.DoesNotExist:
            return Response(
                {'error': 'Report not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            logger.error(f"Unexpected error: {str(e)}", exc_info=True)
            return Response(
                {'error': f'Unexpected error: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=True, methods=['get'])
    def detailed_report(self, request, pk=None):
        """Get detailed compliance report with all breakdowns."""
        compliance_result = self.get_object()
        
        # Generate detailed report
        from .services import ComplianceAnalyzer, ScoringEngine
        
        # Reconstruct compliance score from saved data
        # (In production, you might want to cache this)
        
        rule_results = compliance_result.rule_results.all()
        
        detailed_report = {
            'summary': {
                'overall_score': compliance_result.overall_score,
                'compliance_level': compliance_result.compliance_level,
                'total_rules_checked': compliance_result.total_rules_checked,
                'rules_passed': compliance_result.rules_passed,
                'rules_failed': compliance_result.rules_failed,
                'critical_failures': compliance_result.critical_failures,
            },
            'sections': [
                {
                    'name': section_name,
                    'score': section_score
                }
                for section_name, section_score in compliance_result.section_scores.items()
            ],
            'recommendations': compliance_result.recommendations,
            'failed_rules': [
                {
                    'rule_id': rr.rule_id,
                    'status': rr.status,
                    'evidence': rr.evidence,
                    'failure_reason': rr.failure_reason,
                    'recommendations': rr.recommendations,
                    'confidence': rr.confidence,
                }
                for rr in rule_results if rr.status == 'fail'
            ],
            'critical_issues': [
                {
                    'rule_id': rr.rule_id,
                    'failure_reason': rr.failure_reason,
                }
                for rr in rule_results 
                if rr.status == 'fail' and rr.validation_metadata.get('is_critical', False)
            ],
            'ai_model_version': compliance_result.ai_model_version,
            'analyzed_at': compliance_result.created_at,
            'analyzed_by': compliance_result.analyzed_by.email if compliance_result.analyzed_by else None,
        }
        
        return Response(detailed_report)
