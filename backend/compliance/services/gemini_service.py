"""
Gemini AI service for PARC compliance analysis.
"""
import logging
import google.generativeai as genai
from typing import Dict, List, Optional
from django.conf import settings

logger = logging.getLogger(__name__)


class GeminiService:
    """
    Service for interacting with Google's Gemini AI API for compliance analysis.
    """
    
    def __init__(self):
        """Initialize Gemini service with API configuration."""
        self.api_key = getattr(settings, 'GEMINI_API_KEY', None)
        self.model_name = getattr(settings, 'GEMINI_MODEL', 'gemini-2.0-flash-exp')
        self.max_tokens = getattr(settings, 'GEMINI_MAX_TOKENS', 8192)
        self.temperature = getattr(settings, 'GEMINI_TEMPERATURE', 0.1)
        self.thinking_budget = getattr(settings, 'GEMINI_THINKING_BUDGET', 10000)
        
        if not self.api_key:
            logger.warning("GEMINI_API_KEY not configured")
            self.model = None
            return
        
        try:
            genai.configure(api_key=self.api_key)
            self.model = genai.GenerativeModel(
                model_name=self.model_name,
                generation_config={
                    'temperature': self.temperature,
                    'max_output_tokens': self.max_tokens,
                }
            )
            logger.info(f"Gemini service initialized with model: {self.model_name}")
        except Exception as e:
            logger.error(f"Failed to initialize Gemini service: {e}")
            self.model = None
    
    def is_available(self) -> bool:
        """Check if Gemini service is available."""
        return self.model is not None
    
    def analyze_rule_compliance(
        self,
        rule_id: str,
        rule_description: str,
        document_text: str,
        context: Optional[Dict] = None
    ) -> Dict:
        """
        Analyze compliance with a specific PARC rule using AI.
        
        Args:
            rule_id: PARC rule identifier (e.g., PARC-COMP-001)
            rule_description: Full description of the rule requirements
            document_text: Extracted text from the mining report
            context: Optional additional context
            
        Returns:
            dict: {
                'passed': bool,
                'confidence': float (0-1),
                'evidence': str,
                'evidence_location': str,
                'failure_reason': str (if failed),
                'recommendations': str
            }
        """
        if not self.is_available():
            logger.warning("Gemini service not available, returning default response")
            return self._get_default_response()
        
        prompt = self._build_rule_analysis_prompt(
            rule_id, rule_description, document_text, context
        )
        
        try:
            response = self.model.generate_content(prompt)
            result = self._parse_rule_analysis_response(response.text)
            return result
        except Exception as e:
            logger.error(f"Gemini API error for rule {rule_id}: {e}")
            return self._get_default_response()
    
    def generate_overall_recommendations(
        self,
        rule_results: List[Dict],
        document_text: str,
        project_info: Optional[Dict] = None
    ) -> List[str]:
        """
        Generate overall recommendations based on all rule results.
        
        Args:
            rule_results: List of individual rule analysis results
            document_text: Original document text
            project_info: Optional project information
            
        Returns:
            list: List of recommendation strings
        """
        if not self.is_available():
            return self._get_default_recommendations(rule_results)
        
        prompt = self._build_recommendations_prompt(
            rule_results, document_text, project_info
        )
        
        try:
            response = self.model.generate_content(prompt)
            recommendations = self._parse_recommendations_response(response.text)
            return recommendations
        except Exception as e:
            logger.error(f"Gemini API error for recommendations: {e}")
            return self._get_default_recommendations(rule_results)
    
    def extract_key_information(
        self,
        document_text: str,
        info_type: str = 'general'
    ) -> Dict:
        """
        Extract key information from document using AI.
        
        Args:
            document_text: Document text to analyze
            info_type: Type of information to extract ('general', 'technical', 'environmental')
            
        Returns:
            dict: Extracted information
        """
        if not self.is_available():
            return {}
        
        prompt = self._build_extraction_prompt(document_text, info_type)
        
        try:
            response = self.model.generate_content(prompt)
            return self._parse_extraction_response(response.text)
        except Exception as e:
            logger.error(f"Gemini API error for extraction: {e}")
            return {}
    
    def _build_rule_analysis_prompt(
        self,
        rule_id: str,
        rule_description: str,
        document_text: str,
        context: Optional[Dict] = None
    ) -> str:
        """Build prompt for rule compliance analysis."""
        # Truncate document text if too long
        max_text_length = 50000
        if len(document_text) > max_text_length:
            document_text = document_text[:max_text_length] + "... [truncated]"
        
        prompt = f"""You are an expert in analyzing mining exploration reports for compliance with PARC (Public Accountability and Regulatory Compliance) standards.

**Rule to Analyze:**
- Rule ID: {rule_id}
- Rule Description: {rule_description}

**Document Text:**
{document_text}

**Your Task:**
Analyze whether the document complies with this specific PARC rule. Provide your analysis in the following JSON format:

{{
    "passed": true/false,
    "confidence": 0.0-1.0,
    "evidence": "Specific text from document that supports your conclusion",
    "evidence_location": "Section/page where evidence was found",
    "failure_reason": "Why the rule failed (if it did)",
    "recommendations": "Specific recommendations to achieve compliance"
}}

Be thorough, objective, and base your analysis strictly on the document content."""

        if context:
            prompt += f"\n\n**Additional Context:**\n{context}"
        
        return prompt
    
    def _build_recommendations_prompt(
        self,
        rule_results: List[Dict],
        document_text: str,
        project_info: Optional[Dict] = None
    ) -> str:
        """Build prompt for overall recommendations."""
        failed_rules = [r for r in rule_results if not r.get('passed', False)]
        
        prompt = f"""You are an expert consultant for mining exploration report compliance.

**Compliance Analysis Summary:**
- Total rules checked: {len(rule_results)}
- Rules failed: {len(failed_rules)}

**Failed Rules:**
"""
        for rule in failed_rules[:10]:  # Limit to top 10
            prompt += f"\n- {rule.get('rule_id')}: {rule.get('failure_reason', 'N/A')}"
        
        prompt += """

**Your Task:**
Provide 5-7 actionable, prioritized recommendations to improve compliance. Focus on:
1. Critical failures that need immediate attention
2. Quick wins that can improve the score significantly
3. Long-term improvements for full compliance

Format your response as a JSON array of strings:
["Recommendation 1", "Recommendation 2", ...]

Be specific, practical, and prioritize by impact."""
        
        return prompt
    
    def _build_extraction_prompt(self, document_text: str, info_type: str) -> str:
        """Build prompt for information extraction."""
        max_text_length = 50000
        if len(document_text) > max_text_length:
            document_text = document_text[:max_text_length] + "... [truncated]"
        
        prompt = f"""Extract key information from this mining exploration report.

**Document Text:**
{document_text}

**Extract:**
- Project name and location
- Mineral type(s) being explored
- Exploration methods used
- Key findings and results
- Environmental considerations
- Dates and timeline

Provide the information in JSON format."""
        
        return prompt
    
    def _parse_rule_analysis_response(self, response_text: str) -> Dict:
        """Parse AI response for rule analysis."""
        import json
        import re
        
        try:
            # Try to extract JSON from response
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
                return {
                    'passed': bool(result.get('passed', False)),
                    'confidence': float(result.get('confidence', 0.5)),
                    'evidence': str(result.get('evidence', '')),
                    'evidence_location': str(result.get('evidence_location', '')),
                    'failure_reason': str(result.get('failure_reason', '')),
                    'recommendations': str(result.get('recommendations', ''))
                }
        except Exception as e:
            logger.error(f"Failed to parse Gemini response: {e}")
        
        return self._get_default_response()
    
    def _parse_recommendations_response(self, response_text: str) -> List[str]:
        """Parse AI response for recommendations."""
        import json
        import re
        
        try:
            # Try to extract JSON array from response
            json_match = re.search(r'\[.*\]', response_text, re.DOTALL)
            if json_match:
                recommendations = json.loads(json_match.group())
                if isinstance(recommendations, list):
                    return [str(r) for r in recommendations]
        except Exception as e:
            logger.error(f"Failed to parse recommendations: {e}")
        
        # Fallback: split by newlines
        lines = [l.strip() for l in response_text.split('\n') if l.strip()]
        return lines[:7]  # Return up to 7 recommendations
    
    def _parse_extraction_response(self, response_text: str) -> Dict:
        """Parse AI response for information extraction."""
        import json
        import re
        
        try:
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
        except Exception as e:
            logger.error(f"Failed to parse extraction response: {e}")
        
        return {}
    
    def _get_default_response(self) -> Dict:
        """Get default response when AI is unavailable."""
        return {
            'passed': False,
            'confidence': 0.0,
            'evidence': '',
            'evidence_location': '',
            'failure_reason': 'Unable to analyze - AI service unavailable',
            'recommendations': 'Manual review required'
        }
    
    def _get_default_recommendations(self, rule_results: List[Dict]) -> List[str]:
        """Get default recommendations when AI is unavailable."""
        failed_rules = [r for r in rule_results if not r.get('passed', False)]
        
        recommendations = [
            "Conduct manual review of failed compliance rules",
            f"Address {len(failed_rules)} failed rule(s) identified in the analysis",
            "Ensure all required documentation is included in the report",
            "Review environmental impact assessments for completeness",
            "Verify that all regulatory requirements are met"
        ]
        
        return recommendations
