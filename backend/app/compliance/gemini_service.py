"""
Gemini AI Service for PARC Compliance Analysis.

This module provides AI-powered document analysis using Google's Gemini 2.5 Flash model
for intelligent PARC compliance checking of mining reports.
"""
import logging
import requests
import json
import time
from typing import Dict, List, Any, Optional, Union
from pathlib import Path
from enum import Enum
from pydantic import BaseModel, Field
from requests.exceptions import ConnectionError, Timeout, HTTPError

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
    compliance_level: str = Field(description="Level of compliance")
    confidence_score: float = Field(ge=0, le=1, description="AI confidence in the analysis (0-1)")
    evidence_found: Optional[str] = Field(description="Text evidence supporting the finding")
    failure_reason: Optional[str] = Field(description="Reason for failure if rule didn't pass")
    recommendations: List[str] = Field(description="Specific recommendations for improvement")
    score: float = Field(ge=0, le=100, description="Numerical score for this rule (0-100)")


class DocumentAnalysisResult(BaseModel):
    """Structured output for complete document analysis."""
    overall_score: float = Field(ge=0, le=100, description="Overall compliance score (0-100)")
    compliance_level: str = Field(description="Overall compliance level")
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
    
    This service uses the Gemini REST API for document analysis including:
    - Text-based compliance evaluation
    - Evidence extraction and reasoning
    - Confidence scoring and recommendations
    """
    
    def __init__(self, config: Config, model_name: str = None, max_retries: int = 3, timeout: int = 30):
        """
        Initialize the Gemini compliance service.
        
        Args:
            config: Application configuration containing Gemini API settings
            model_name: Optional custom model name
            max_retries: Maximum number of retry attempts for API calls
            timeout: Request timeout in seconds
        """
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Validate API key
        if not config.GEMINI_API_KEY or config.GEMINI_API_KEY.strip() == "":
            raise ValueError("Gemini API key not configured")
        
        self.api_key = config.GEMINI_API_KEY
        self.base_url = "https://generativelanguage.googleapis.com"
        self.model_name = model_name or config.GEMINI_MODEL or "gemini-2.5-flash"
        self.max_retries = max_retries
        self.timeout = timeout
        
        self.logger.info(f"Initialized Gemini service with model: {self.model_name}")
    
    def _construct_prompt(self, requirement_text: str, document_text: str) -> str:
        """
        Construct an analysis prompt for Gemini.
        
        Args:
            requirement_text: The PARC requirement to check
            document_text: The document text to analyze
            
        Returns:
            Formatted prompt string
        """
        prompt = f"""You are an expert mining compliance analyst specializing in PARC (Pan African Public Reporting Standard) compliance evaluation.

Analyze the following document text against the specified PARC requirement and provide a structured compliance assessment.

PARC REQUIREMENT:
{requirement_text}

DOCUMENT TEXT:
{document_text}

ANALYSIS INSTRUCTIONS:
1. Carefully evaluate if the document meets the stated requirement
2. Search for relevant evidence in the document text
3. Determine compliance status: "compliant", "partially_compliant", or "non_compliant"
4. Provide a confidence score between 0 and 1 based on evidence clarity
5. Extract specific text quotes that support your finding
6. Provide detailed analysis explaining your determination
7. Suggest specific improvements if not fully compliant

Respond with a JSON object in this exact format:
{{
    "compliance_status": "compliant" | "partially_compliant" | "non_compliant",
    "confidence_score": 0.0-1.0,
    "evidence_found": "specific text quote from document or null if not found",
    "detailed_analysis": "explanation of your determination",
    "suggested_improvements": ["list", "of", "specific", "improvements"] or []
}}

Provide ONLY the JSON object, no additional text."""
        
        return prompt
    
    def analyze_compliance(self, requirement_text: str, document_text: str) -> Dict[str, Any]:
        """
        Analyze document text for compliance with a specific requirement.
        
        Args:
            requirement_text: The PARC requirement to check
            document_text: The document text to analyze
            
        Returns:
            Dictionary containing compliance analysis results
            
        Raises:
            Exception: If API call fails or returns invalid response
        """
        prompt = self._construct_prompt(requirement_text, document_text)
        
        url = f"{self.base_url}/v1beta/models/{self.model_name}:generateContent"
        
        headers = {
            "Content-Type": "application/json"
        }
        
        payload = {
            "contents": [{
                "parts": [{
                    "text": prompt
                }]
            }],
            "generationConfig": {
                "temperature": self.config.GEMINI_TEMPERATURE,
                "maxOutputTokens": self.config.GEMINI_MAX_TOKENS,
                "responseMimeType": "application/json"
            }
        }
        
        # Add API key to URL
        url = f"{url}?key={self.api_key}"
        
        # Retry logic
        last_exception = None
        for attempt in range(self.max_retries):
            try:
                response = requests.post(
                    url,
                    headers=headers,
                    json=payload,
                    timeout=self.timeout
                )
                
                # Check for HTTP errors
                if response.status_code == 401:
                    raise Exception("Gemini API error: Authentication failed - invalid API key")
                elif response.status_code == 500:
                    if attempt < self.max_retries - 1:
                        time.sleep(2 ** attempt)  # Exponential backoff
                        continue
                    raise Exception(f"Gemini API error: Server error (500)")
                elif response.status_code >= 400:
                    response.raise_for_status()
                
                # Parse response
                response_data = response.json()
                
                # Check for empty or malformed response
                if not response_data:
                    raise Exception("Empty response from Gemini API")
                
                candidates = response_data.get('candidates')
                if candidates is None:
                    raise Exception("Invalid response format: Missing candidates field")
                
                if not candidates or len(candidates) == 0:
                    raise Exception("Empty response from Gemini API")
                
                # Extract text from response
                try:
                    text_content = response_data['candidates'][0]['content']['parts'][0]['text']
                except (KeyError, IndexError) as e:
                    raise Exception(f"Invalid response format from Gemini API: {str(e)}")
                
                # Parse JSON response
                try:
                    result = json.loads(text_content)
                except json.JSONDecodeError as e:
                    raise Exception(f"Invalid response format: Could not parse JSON - {str(e)}")
                
                # Validate required fields
                required_fields = ['compliance_status', 'confidence_score']
                missing_fields = [f for f in required_fields if f not in result]
                if missing_fields:
                    raise Exception(f"Invalid response format: Missing fields {missing_fields}")
                
                return result
                
            except ConnectionError as e:
                last_exception = Exception(f"Network error: Could not connect to Gemini API - {str(e)}")
                if attempt < self.max_retries - 1:
                    time.sleep(2 ** attempt)
                    continue
            except Timeout as e:
                last_exception = Exception(f"Request timeout: Gemini API did not respond within {self.timeout}s")
                if attempt < self.max_retries - 1:
                    time.sleep(2 ** attempt)
                    continue
            except HTTPError as e:
                raise Exception(f"Gemini API error: HTTP {e.response.status_code}")
            except Exception as e:
                # Don't retry on parsing or validation errors
                if "Invalid response format" in str(e) or "Empty response" in str(e):
                    raise
                last_exception = e
                if attempt < self.max_retries - 1:
                    time.sleep(2 ** attempt)
                    continue
                raise
        
        # If all retries failed, raise the last exception
        if last_exception:
            raise last_exception
