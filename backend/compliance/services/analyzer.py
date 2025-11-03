"""
Comprehensive PARC Compliance Analyzer.

Orchestrates the complete compliance analysis workflow:
1. Document processing
2. Rule loading
3. Fast rule validation
4. AI-powered semantic validation
5. Scoring
6. Evidence extraction
"""
import logging
from typing import Dict, List, Optional, Tuple
from django.db import transaction
from rules.models import PARCRule
from compliance.models import ComplianceResult, RuleResult
from .document_processor import DocumentProcessor
from .rule_engine import RuleEngine, ValidationStatus
from .scoring import ScoringEngine, ComplianceScore
from .gemini_service import GeminiService

logger = logging.getLogger(__name__)


class ComplianceAnalyzer:
    """
    Main compliance analyzer that orchestrates the complete workflow.
    
    Implements the hybrid approach:
    - Fast rule checks (70-80%): presence, regex, numeric, metadata
    - AI semantic checks (20-30%): content quality, methodology validation
    - Evidence extraction with page numbers
    - Three-level scoring algorithm
    """
    
    def __init__(
        self,
        use_ai: bool = True,
        parc_version: str = '2023'
    ):
        """
        Initialize compliance analyzer.
        
        Args:
            use_ai: Whether to use AI for semantic validation
            parc_version: PARC version to validate against
        """
        self.document_processor = DocumentProcessor()
        self.rule_engine = RuleEngine()
        self.scoring_engine = ScoringEngine()
        self.gemini_service = GeminiService() if use_ai else None
        self.parc_version = parc_version
        self.use_ai = use_ai and self.gemini_service and self.gemini_service.is_available()
    
    def analyze_report(
        self,
        report_instance,
        save_results: bool = True,
        analyzed_by_user=None
    ) -> ComplianceScore:
        """
        Analyze a report for PARC compliance.
        
        Args:
            report_instance: Report model instance
            save_results: Whether to save results to database
            analyzed_by_user: User performing the analysis
            
        Returns:
            ComplianceScore with complete analysis
        """
        logger.info(f"Starting compliance analysis for report: {report_instance.id}")
        
        # Step 1: Process document
        logger.info("Step 1: Processing document...")
        try:
            full_text, metadata = self.document_processor.process_document(
                file_path=report_instance.file.path,
                extract_tables=True,
                detect_sections=True
            )
            logger.info(f"Document processed: {metadata.word_count} words, {metadata.total_pages} pages")
        except Exception as e:
            logger.error(f"Document processing failed: {str(e)}")
            raise
        
        # Step 2: Load applicable PARC rules
        logger.info("Step 2: Loading PARC rules...")
        rules = self._load_rules()
        logger.info(f"Loaded {len(rules)} rules for version {self.parc_version}")
        
        # Step 3: Execute fast rule validation
        logger.info("Step 3: Executing fast rule validation...")
        validation_results = self._execute_fast_validation(
            rules=rules,
            document_text=full_text,
            document_metadata=self._metadata_to_dict(metadata)
        )
        logger.info(f"Fast validation complete: {len(validation_results)} rules checked")
        
        # Step 4: Execute AI validation for content rules (if enabled)
        if self.use_ai:
            logger.info("Step 4: Executing AI semantic validation...")
            validation_results = self._execute_ai_validation(
                validation_results=validation_results,
                rules=rules,
                document_text=full_text
            )
            logger.info("AI validation complete")
        else:
            logger.info("Step 4: Skipping AI validation (disabled or unavailable)")
        
        # Step 5: Calculate scores
        logger.info("Step 5: Calculating compliance scores...")
        compliance_score = self.scoring_engine.calculate_compliance_score(
            validation_results=validation_results,
            rules_data=rules
        )
        logger.info(
            f"Scoring complete: {compliance_score.overall_score}% "
            f"({compliance_score.compliance_category.value})"
        )
        
        # Step 6: Save results to database
        if save_results:
            logger.info("Step 6: Saving results to database...")
            self._save_results(
                report_instance=report_instance,
                compliance_score=compliance_score,
                validation_results=validation_results,
                analyzed_by_user=analyzed_by_user
            )
            logger.info("Results saved successfully")
        
        logger.info(f"Analysis complete for report: {report_instance.id}")
        
        return compliance_score
    
    def _load_rules(self) -> List[Dict]:
        """Load PARC rules from database."""
        rules_qs = PARCRule.objects.filter(
            parc_version=self.parc_version,
            is_active=True
        ).order_by('section', 'rule_id')
        
        rules = []
        for rule in rules_qs:
            rules.append({
                'rule_id': rule.rule_id,
                'section': rule.section,
                'title': rule.title,
                'description': rule.description,
                'requirements': rule.requirements,
                'priority': rule.priority,
            })
        
        return rules
    
    def _metadata_to_dict(self, metadata) -> Dict:
        """Convert metadata object to dictionary."""
        return {
            'title': metadata.title,
            'author': metadata.author,
            'date': metadata.date,
            'competent_person': metadata.competent_person,
            'project_name': metadata.project_name,
            'location': metadata.location,
            'mineral_type': metadata.mineral_type,
            'total_pages': metadata.total_pages,
            'word_count': metadata.word_count,
            'has_tables': metadata.has_tables,
            'table_count': metadata.table_count,
            'has_figures': metadata.has_figures,
            'figure_count': metadata.figure_count,
            'sections': metadata.sections,
        }
    
    def _execute_fast_validation(
        self,
        rules: List[Dict],
        document_text: str,
        document_metadata: Dict
    ) -> List[Dict]:
        """Execute fast rule validation (presence, regex, numeric, etc.)."""
        validation_results = []
        
        # Categorize rules by validation type
        fast_validation_types = [
            'presence', 'presence_metadata', 'regex', 'numeric',
            'table', 'metadata', 'multi_check'
        ]
        
        for rule in rules:
            requirements = rule.get('requirements', {})
            requirement_type = requirements.get('requirement_type', 'presence')
            
            # Execute fast validation for applicable rules
            if requirement_type in fast_validation_types:
                result = self.rule_engine.validate_rule(
                    rule_data=rule,
                    document_text=document_text,
                    document_metadata=document_metadata
                )
                validation_results.append(result.to_dict())
            else:
                # Placeholder for AI validation
                validation_results.append({
                    'rule_id': rule['rule_id'],
                    'status': 'pending',  # Will be filled by AI
                    'score': 0.0,
                    'confidence': 0.0,
                    'evidence': '',
                    'evidence_location': '',
                    'failure_reason': '',
                    'recommendations': '',
                    'metadata': {}
                })
        
        return validation_results
    
    def _execute_ai_validation(
        self,
        validation_results: List[Dict],
        rules: List[Dict],
        document_text: str
    ) -> List[Dict]:
        """Execute AI validation for content-based rules."""
        if not self.gemini_service:
            logger.warning("AI validation requested but Gemini service not available")
            return validation_results
        
        # Create lookup for rules
        rules_lookup = {r['rule_id']: r for r in rules}
        
        # Process pending (AI-required) validations
        for i, result in enumerate(validation_results):
            if result.get('status') == 'pending':
                rule_id = result['rule_id']
                rule = rules_lookup.get(rule_id)
                
                if not rule:
                    continue
                
                logger.info(f"AI validation for rule: {rule_id}")
                
                # Execute AI analysis
                try:
                    ai_result = self.gemini_service.analyze_rule_compliance(
                        rule_id=rule_id,
                        rule_description=rule['description'],
                        document_text=document_text,
                        context=rule.get('requirements', {})
                    )
                    
                    # Update result with AI analysis
                    validation_results[i] = {
                        'rule_id': rule_id,
                        'status': 'pass' if ai_result.get('passed') else 'fail',
                        'score': float(rule.get('priority', 5)) if ai_result.get('passed') else 0.0,
                        'confidence': ai_result.get('confidence', 0.5),
                        'evidence': ai_result.get('evidence', ''),
                        'evidence_location': ai_result.get('evidence_location', ''),
                        'failure_reason': ai_result.get('failure_reason', ''),
                        'recommendations': ai_result.get('recommendations', ''),
                        'metadata': {'ai_validated': True}
                    }
                    
                except Exception as e:
                    logger.error(f"AI validation failed for {rule_id}: {str(e)}")
                    # Mark as failed with error
                    validation_results[i]['status'] = 'fail'
                    validation_results[i]['failure_reason'] = f"AI validation error: {str(e)}"
                    validation_results[i]['confidence'] = 0.0
        
        return validation_results
    
    @transaction.atomic
    def _save_results(
        self,
        report_instance,
        compliance_score: ComplianceScore,
        validation_results: List[Dict],
        analyzed_by_user=None
    ):
        """Save compliance results to database."""
        # Create ComplianceResult
        compliance_result = ComplianceResult.objects.create(
            project=report_instance.project,
            report=report_instance,
            parc_version=self.parc_version,
            overall_score=compliance_score.overall_score,
            compliance_level=self._map_compliance_category(compliance_score.compliance_category),
            total_rules_checked=compliance_score.total_rules_checked,
            rules_passed=compliance_score.rules_passed,
            rules_failed=compliance_score.rules_failed,
            critical_failures=compliance_score.critical_failures,
            section_scores={
                section.section_name: section.score
                for section in compliance_score.section_scores
            },
            recommendations=compliance_score.recommendations,
            ai_model_version=self.gemini_service.model_name if self.gemini_service else 'rule-engine-only',
            analyzed_by=analyzed_by_user,
            analysis_notes=f"Analysis completed using {'hybrid AI + rules' if self.use_ai else 'rules only'} approach"
        )
        
        # Create RuleResult entries
        rule_results = []
        for result in validation_results:
            if result.get('status') == 'pending':
                continue  # Skip unprocessed
            
            rule_result = RuleResult(
                compliance_result=compliance_result,
                rule_id=result['rule_id'],
                status=result['status'],
                score=result['score'],
                confidence=result['confidence'],
                evidence=result['evidence'][:1000] if result['evidence'] else '',  # Limit length
                evidence_location=result['evidence_location'][:500] if result['evidence_location'] else '',
                failure_reason=result['failure_reason'][:1000] if result['failure_reason'] else '',
                recommendations=result['recommendations'][:1000] if result['recommendations'] else '',
                validation_metadata=result.get('metadata', {})
            )
            rule_results.append(rule_result)
        
        # Bulk create for efficiency
        RuleResult.objects.bulk_create(rule_results, batch_size=100)
        
        logger.info(f"Saved {len(rule_results)} rule results for compliance analysis {compliance_result.id}")
    
    def _map_compliance_category(self, category) -> str:
        """Map ComplianceCategory enum to model choice."""
        from compliance.models import ComplianceLevel
        
        mapping = {
            'fully_compliant': ComplianceLevel.COMPLIANT,
            'substantially_compliant': ComplianceLevel.PARTIALLY_COMPLIANT,
            'partially_compliant': ComplianceLevel.PARTIALLY_COMPLIANT,
            'non_compliant': ComplianceLevel.NON_COMPLIANT,
        }
        
        return mapping.get(category.value, ComplianceLevel.PENDING)
    
    def generate_detailed_report(
        self,
        compliance_score: ComplianceScore
    ) -> Dict:
        """
        Generate a detailed analysis report.
        
        Returns:
            Dictionary with formatted report data
        """
        report = {
            'summary': {
                'overall_score': compliance_score.overall_score,
                'compliance_category': compliance_score.compliance_category.value,
                'total_rules_checked': compliance_score.total_rules_checked,
                'rules_passed': compliance_score.rules_passed,
                'rules_warned': compliance_score.rules_warned,
                'rules_failed': compliance_score.rules_failed,
                'critical_failures': compliance_score.critical_failures,
            },
            'sections': [],
            'recommendations': compliance_score.recommendations,
            'critical_issues': [],
        }
        
        # Add section breakdowns
        for section in compliance_score.section_scores:
            section_data = {
                'name': section.section_name,
                'score': section.score,
                'weight': section.weight,
                'total_rules': section.total_rules,
                'passed': section.rules_passed,
                'warned': section.rules_warned,
                'failed': section.rules_failed,
                'critical_failures': section.critical_failures,
                'failed_rules': [
                    {
                        'rule_id': r.rule_id,
                        'failure_reason': r.failure_reason,
                        'recommendations': ''
                    }
                    for r in section.rule_scores
                    if r.status == 'fail'
                ]
            }
            report['sections'].append(section_data)
            
            # Collect critical issues
            for rule in section.rule_scores:
                if rule.is_critical and rule.status == 'fail':
                    report['critical_issues'].append({
                        'section': section.section_name,
                        'rule_id': rule.rule_id,
                        'failure_reason': rule.failure_reason,
                    })
        
        return report
