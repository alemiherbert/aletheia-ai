"""
Gemini AI Service for PARC Compliance Analysis.

This module provides AI-powered document analysis using Google's Gemini 2.5 Flash model
for intelligent PARC compliance checking of mining reports.
"""
import logging
from typing import Dict, List, Any, Optional, Union
from pathlib import Path
import json
from enum import Enum
from pydantic import BaseModel, Field
from datetime import datetime, timezone

from google import genai
from google.genai import types

from ..config import Config


class ComplianceLevel(str, Enum):
    """Compliance levels for rule evaluation."""
    COMPLIANT = "compliant"
    PARTIALLY_COMPLIANT = "partially_compliant"
    NON_COMPLIANT = "non_compliant"
    INSUFFICIENT_INFO = "insufficient_info"


class RuleAnalysisResult(BaseModel):
    """Structured output for individual rule analysis."""
    rule_id: str = Field(description="PARC rule identifier")
    passed: bool = Field(description="Whether the rule passed compliance check")
    compliance_level: ComplianceLevel = Field(description="Level of compliance")
    confidence_score: float = Field(ge=0, le=1, description="AI confidence in the analysis (0-1)")
    evidence_found: Optional[str] = Field(description="Text evidence supporting the finding")
    failure_reason: Optional[str] = Field(description="Reason for failure if rule didn't pass")
    recommendations: List[str] = Field(description="Specific recommendations for improvement")
    score: float = Field(ge=0, le=100, description="Numerical score for this rule (0-100)")


class DocumentAnalysisResult(BaseModel):
    """Structured output for complete document analysis."""
    overall_score: float = Field(ge=0, le=100, description="Overall compliance score (0-100)")
    compliance_level: ComplianceLevel = Field(description="Overall compliance level")
    total_rules_checked: int = Field(description="Number of rules analyzed")
    rules_passed: int = Field(description="Number of rules that passed")
    critical_failures: int = Field(description="Number of critical rule failures")
    rule_results: List[RuleAnalysisResult] = Field(description="Individual rule analysis results")
    key_findings: List[str] = Field(description="Key compliance findings")
    recommendations: List[str] = Field(description="Priority recommendations")
    analysis_metadata: Dict[str, Any] = Field(description="Analysis metadata and statistics")


class GeminiComplianceService:
    """
    Service class for AI-powered PARC compliance analysis using Gemini 2.5 Flash.
    
    This service provides intelligent document analysis capabilities including:
    - PDF document processing and understanding
    - Structured rule-based compliance evaluation
    - Evidence extraction and reasoning
    - Confidence scoring and recommendations
    """
    
    def __init__(self, config: Config):
        """
        Initialize the Gemini compliance service.
        
        Args:
            config: Application configuration containing Gemini API settings
        """
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Initialize Gemini client
        if not config.GEMINI_API_KEY:
            raise ValueError("GEMINI_API_KEY not found in configuration")
            
        self.client = genai.Client(api_key=config.GEMINI_API_KEY)
        self.model = config.GEMINI_MODEL
        
        self.logger.info(f"Initialized Gemini service with model: {self.model}")
    
    async def analyze_document_compliance(
        self,
        pdf_path: Union[str, Path],
        parc_rules: List[Dict[str, Any]],
        rules_subset: Optional[List[str]] = None
    ) -> DocumentAnalysisResult:
        """
        Analyze a PDF document for PARC compliance using Gemini AI.
        
        Args:
            pdf_path: Path to the PDF document
            parc_rules: List of PARC rules to check against
            rules_subset: Optional list of specific rule IDs to check
            
        Returns:
            Structured analysis result with compliance scores and recommendations
        """
        try:
            # Filter rules if subset specified
            rules_to_check = parc_rules
            if rules_subset:
                rules_to_check = [r for r in parc_rules if r['id'] in rules_subset]
            
            self.logger.info(f"Analyzing document {pdf_path} against {len(rules_to_check)} PARC rules")
            
            # Upload PDF to Gemini Files API for processing
            pdf_file = await self._upload_pdf_to_gemini(pdf_path)
            
            # Analyze rules in batches for better performance
            rule_results = []
            batch_size = 5  # Process 5 rules at a time
            
            for i in range(0, len(rules_to_check), batch_size):
                batch = rules_to_check[i:i + batch_size]
                batch_results = await self._analyze_rule_batch(pdf_file, batch)
                rule_results.extend(batch_results)
                
                self.logger.debug(f"Completed batch {i//batch_size + 1}/{(len(rules_to_check) + batch_size - 1)//batch_size}")
            
            # Calculate overall metrics
            overall_result = self._calculate_overall_metrics(rule_results, rules_to_check)
            
            # Generate final recommendations
            recommendations = self._generate_priority_recommendations(rule_results)
            
            # Create structured result
            result = DocumentAnalysisResult(
                overall_score=overall_result['overall_score'],
                compliance_level=overall_result['compliance_level'],
                total_rules_checked=len(rule_results),
                rules_passed=sum(1 for r in rule_results if r.passed),
                critical_failures=sum(1 for r in rule_results if not r.passed and 
                                    any(rule['criticality'] == 'critical' for rule in rules_to_check if rule['id'] == r.rule_id)),
                rule_results=rule_results,
                key_findings=overall_result['key_findings'],
                recommendations=recommendations,
                analysis_metadata={
                    'model_version': self.model,
                    'analysis_timestamp': datetime.now(timezone.utc).isoformat(),
                    'document_pages': overall_result.get('document_pages', 0),
                    'processing_time_seconds': overall_result.get('processing_time', 0)
                }
            )
            
            self.logger.info(f"Document analysis completed. Overall score: {result.overall_score:.1f}%")
            return result
            
        except Exception as e:
            self.logger.error(f"Document analysis failed: {str(e)}")
            raise
    
    async def _upload_pdf_to_gemini(self, pdf_path: Union[str, Path]) -> types.File:
        """
        Upload PDF to Gemini Files API for processing.
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            Gemini file object for use in analysis
        """
        try:
            pdf_path = Path(pdf_path)
            
            if not pdf_path.exists():
                raise FileNotFoundError(f"PDF file not found: {pdf_path}")
            
            self.logger.debug(f"Uploading PDF to Gemini Files API: {pdf_path.name}")
            
            # Upload file using Gemini Files API
            uploaded_file = self.client.files.upload(
                file=pdf_path,
                config=dict(mime_type='application/pdf')
            )
            
            self.logger.debug(f"PDF uploaded successfully with ID: {uploaded_file.name}")
            return uploaded_file
            
        except Exception as e:
            self.logger.error(f"PDF upload failed: {str(e)}")
            raise
    
    async def _analyze_rule_batch(
        self, 
        pdf_file: types.File, 
        rules_batch: List[Dict[str, Any]]
    ) -> List[RuleAnalysisResult]:
        """
        Analyze a batch of PARC rules against the document.
        
        Args:
            pdf_file: Uploaded PDF file object
            rules_batch: List of rules to analyze
            
        Returns:
            List of rule analysis results
        """
        try:
            # Create structured analysis prompt
            prompt = self._create_batch_analysis_prompt(rules_batch)
            
            # Generate content with structured output
            response = self.client.models.generate_content(
                model=self.model,
                contents=[pdf_file, prompt],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=List[RuleAnalysisResult],
                    temperature=self.config.GEMINI_TEMPERATURE,
                    thinking_config=types.ThinkingConfig(
                        thinking_budget=self.config.GEMINI_THINKING_BUDGET
                    )
                )
            )
            
            # Parse structured response
            analysis_results = response.parsed
            
            if not analysis_results:
                # Fallback if parsing fails
                self.logger.warning("Structured parsing failed, attempting manual parsing")
                analysis_results = self._parse_response_manually(response.text, rules_batch)
            
            return analysis_results
            
        except Exception as e:
            self.logger.error(f"Rule batch analysis failed: {str(e)}")
            # Return default results for failed analysis
            return [self._create_default_result(rule) for rule in rules_batch]
    
    def _create_batch_analysis_prompt(self, rules_batch: List[Dict[str, Any]]) -> str:
        """
        Create a comprehensive analysis prompt for a batch of PARC rules.
        
        Args:
            rules_batch: List of PARC rules to analyze
            
        Returns:
            Structured prompt for Gemini analysis
        """
        prompt = """You are an expert mining compliance analyst specializing in PARC (Pan African Public Reporting Standard) compliance evaluation. 

Analyze this mining report PDF against the following PARC rules and provide a structured compliance assessment.

ANALYSIS INSTRUCTIONS:
1. Carefully read and understand the document content
2. For each rule, search for relevant evidence in the document
3. Evaluate compliance level based on the evidence found
4. Provide confidence scores based on the clarity and completeness of evidence
5. Extract specific text quotes that support your findings
6. Suggest specific improvements for non-compliant areas

PARC RULES TO ANALYZE:

"""
        
        for i, rule in enumerate(rules_batch, 1):
            prompt += f"""
Rule {i}: {rule['id']}
- Section: {rule.get('parc_section', 'N/A')}
- Requirement: {rule['requirement_text']}
- Type: {rule.get('requirement_type', 'N/A')}
- Criticality: {rule.get('criticality', 'N/A')}
- Weight: {rule.get('weight', 1)}
- Validation Method: {rule.get('validation_method', 'N/A')}
- Example Pass: {rule.get('example_pass', 'N/A')}
- Example Fail: {rule.get('example_fail', 'N/A')}

"""
        
        prompt += """
IMPORTANT ANALYSIS GUIDELINES:
- Look for explicit statements, signatures, credentials, dates, and specific technical information
- Consider both direct statements and implied information in context
- For "presence" rules: Evidence must be explicitly stated in the document
- For "content validation" rules: Evaluate the substance and quality of information provided
- For "signature/metadata" rules: Look for formal sign-offs, credentials, and authorship details
- Assign confidence scores based on evidence clarity: 0.9+ (explicit), 0.7-0.9 (strong inference), 0.5-0.7 (weak inference), <0.5 (insufficient)

Provide detailed analysis for each rule with specific evidence quotes and actionable recommendations."""
        
        return prompt
    
    def _parse_response_manually(self, response_text: str, rules_batch: List[Dict[str, Any]]) -> List[RuleAnalysisResult]:
        """
        Manually parse Gemini response if structured parsing fails.
        
        Args:
            response_text: Raw response text from Gemini
            rules_batch: Original rules batch for fallback
            
        Returns:
            List of parsed rule analysis results
        """
        try:
            # Attempt to parse JSON from response
            json_data = json.loads(response_text)
            
            results = []
            for item in json_data:
                result = RuleAnalysisResult(
                    rule_id=item.get('rule_id', ''),
                    passed=item.get('passed', False),
                    compliance_level=item.get('compliance_level', ComplianceLevel.INSUFFICIENT_INFO),
                    confidence_score=item.get('confidence_score', 0.0),
                    evidence_found=item.get('evidence_found'),
                    failure_reason=item.get('failure_reason'),
                    recommendations=item.get('recommendations', []),
                    score=item.get('score', 0.0)
                )
                results.append(result)
            
            return results
            
        except Exception as e:
            self.logger.error(f"Manual parsing failed: {str(e)}")
            # Return default results
            return [self._create_default_result(rule) for rule in rules_batch]
    
    def _create_default_result(self, rule: Dict[str, Any]) -> RuleAnalysisResult:
        """
        Create a default result for failed analysis.
        
        Args:
            rule: PARC rule dictionary
            
        Returns:
            Default rule analysis result
        """
        return RuleAnalysisResult(
            rule_id=rule['id'],
            passed=False,
            compliance_level=ComplianceLevel.INSUFFICIENT_INFO,
            confidence_score=0.0,
            evidence_found=None,
            failure_reason="Analysis failed - unable to process rule",
            recommendations=["Manual review required", "Reprocess document", "Check document quality"],
            score=0.0
        )
    
    def _calculate_overall_metrics(self, rule_results: List[RuleAnalysisResult], rules: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Calculate overall compliance metrics from individual rule results.
        
        Args:
            rule_results: List of individual rule analysis results
            rules: Original PARC rules for weight calculation
            
        Returns:
            Dictionary with overall metrics
        """
        if not rule_results:
            return {
                'overall_score': 0.0,
                'compliance_level': ComplianceLevel.NON_COMPLIANT,
                'key_findings': ['No rules analyzed']
            }
        
        # Calculate weighted score
        total_score = 0
        total_weight = 0
        critical_failures = 0
        
        rule_weights = {rule['id']: rule.get('weight', 1) for rule in rules}
        
        for result in rule_results:
            weight = rule_weights.get(result.rule_id, 1)
            total_score += result.score * weight
            total_weight += weight
            
            # Count critical failures
            rule_info = next((r for r in rules if r['id'] == result.rule_id), {})
            if not result.passed and rule_info.get('criticality') == 'critical':
                critical_failures += 1
        
        overall_score = (total_score / total_weight) if total_weight > 0 else 0
        
        # Determine overall compliance level
        if overall_score >= 85 and critical_failures == 0:
            compliance_level = ComplianceLevel.COMPLIANT
        elif overall_score >= 60 and critical_failures <= 2:
            compliance_level = ComplianceLevel.PARTIALLY_COMPLIANT
        else:
            compliance_level = ComplianceLevel.NON_COMPLIANT
        
        # Generate key findings
        passed_rules = sum(1 for r in rule_results if r.passed)
        failed_rules = len(rule_results) - passed_rules
        high_confidence_results = sum(1 for r in rule_results if r.confidence_score >= 0.8)
        
        key_findings = [
            f"Overall compliance score: {overall_score:.1f}%",
            f"Rules passed: {passed_rules}/{len(rule_results)}",
            f"Critical failures: {critical_failures}",
            f"High-confidence analyses: {high_confidence_results}/{len(rule_results)}"
        ]
        
        if failed_rules > 0:
            key_findings.append(f"Failed rules require attention: {failed_rules}")
        
        return {
            'overall_score': overall_score,
            'compliance_level': compliance_level,
            'key_findings': key_findings,
            'critical_failures': critical_failures
        }
    
    def _generate_priority_recommendations(self, rule_results: List[RuleAnalysisResult]) -> List[str]:
        """
        Generate priority recommendations based on rule analysis results.
        
        Args:
            rule_results: List of rule analysis results
            
        Returns:
            List of priority recommendations
        """
        recommendations = []
        
        # Critical failures first
        critical_issues = [r for r in rule_results if not r.passed and r.confidence_score >= 0.7]
        if critical_issues:
            recommendations.append(f"Address {len(critical_issues)} high-confidence compliance failures immediately")
        
        # Low confidence areas
        low_confidence = [r for r in rule_results if r.confidence_score < 0.6]
        if low_confidence:
            recommendations.append(f"Clarify {len(low_confidence)} areas with insufficient information")
        
        # Collect specific recommendations
        all_specific_recs = []
        for result in rule_results:
            if result.recommendations:
                all_specific_recs.extend(result.recommendations)
        
        # Add most common specific recommendations
        from collections import Counter
        common_recs = Counter(all_specific_recs).most_common(3)
        for rec, count in common_recs:
            if count > 1:
                recommendations.append(f"{rec} (applies to {count} rules)")
        
        return recommendations[:10]  # Limit to top 10 recommendations