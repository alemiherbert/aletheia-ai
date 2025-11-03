"""
PARC Compliance Rule Engine.

This module provides the core rule validation engine that executes different
validation methods against mining exploration reports.
"""
import re
import logging
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


class ValidationStatus(str, Enum):
    """Rule validation status."""
    PASS = 'pass'
    WARN = 'warn'
    FAIL = 'fail'
    NA = 'na'  # Not applicable


class ValidationType(str, Enum):
    """Types of validation methods."""
    PRESENCE = 'presence'
    PRESENCE_METADATA = 'presence_metadata'
    CONTENT_VALIDATION = 'content_validation'
    REGEX = 'regex'
    NUMERIC = 'numeric'
    TABLE = 'table'
    METADATA = 'metadata'
    CONDITIONAL = 'conditional'
    CROSS_REFERENCE = 'cross_reference'
    MULTI_CHECK = 'multi_check'


@dataclass
class ValidationResult:
    """Result of a rule validation."""
    rule_id: str
    status: ValidationStatus
    score: float
    confidence: float
    evidence: str
    evidence_location: str
    failure_reason: str
    recommendations: str
    metadata: Dict[str, Any]

    def to_dict(self) -> Dict:
        """Convert to dictionary."""
        return {
            'rule_id': self.rule_id,
            'status': self.status.value,
            'score': self.score,
            'confidence': self.confidence,
            'evidence': self.evidence,
            'evidence_location': self.evidence_location,
            'failure_reason': self.failure_reason,
            'recommendations': self.recommendations,
            'metadata': self.metadata,
        }


class BaseValidator:
    """Base class for all validators."""
    
    def __init__(self, rule_data: Dict):
        """Initialize validator with rule data."""
        self.rule_data = rule_data
        self.rule_id = rule_data.get('rule_id', '')
        self.requirements = rule_data.get('requirements', {})
        self.priority = rule_data.get('priority', 5)
    
    def validate(self, document_text: str, document_metadata: Dict) -> ValidationResult:
        """
        Validate document against the rule.
        
        Args:
            document_text: Full text of the document
            document_metadata: Metadata extracted from document
            
        Returns:
            ValidationResult with outcome
        """
        raise NotImplementedError("Subclasses must implement validate()")
    
    def _create_result(
        self,
        status: ValidationStatus,
        confidence: float = 1.0,
        evidence: str = '',
        evidence_location: str = '',
        failure_reason: str = '',
        recommendations: str = '',
        metadata: Optional[Dict] = None
    ) -> ValidationResult:
        """Helper to create validation result."""
        # Calculate score based on status and priority
        if status == ValidationStatus.PASS:
            score = float(self.priority)
        elif status == ValidationStatus.WARN:
            score = float(self.priority) * 0.5
        elif status == ValidationStatus.NA:
            score = 0.0
        else:  # FAIL
            score = 0.0
        
        return ValidationResult(
            rule_id=self.rule_id,
            status=status,
            score=score,
            confidence=confidence,
            evidence=evidence,
            evidence_location=evidence_location,
            failure_reason=failure_reason,
            recommendations=recommendations,
            metadata=metadata or {}
        )


class PresenceValidator(BaseValidator):
    """Validates presence of required sections or keywords."""
    
    def validate(self, document_text: str, document_metadata: Dict) -> ValidationResult:
        """Check if required keywords/sections are present."""
        validation_method = self.requirements.get('validation_method', '')
        
        # Extract keywords to search for from validation method
        # e.g., "presence check for 'Competent Person', 'CP Declaration'"
        keywords = self._extract_keywords(validation_method)
        
        if not keywords:
            # Fallback: use rule description
            keywords = [self.rule_data.get('title', '')]
        
        found_keywords = []
        evidence_snippets = []
        
        for keyword in keywords:
            if keyword.lower() in document_text.lower():
                found_keywords.append(keyword)
                # Extract snippet around keyword
                snippet = self._extract_snippet(document_text, keyword)
                evidence_snippets.append(snippet)
        
        if found_keywords:
            status = ValidationStatus.PASS
            evidence = ' | '.join(evidence_snippets[:3])  # Limit to 3 snippets
            failure_reason = ''
            recommendations = ''
            confidence = len(found_keywords) / len(keywords) if keywords else 1.0
        else:
            status = ValidationStatus.FAIL
            evidence = ''
            failure_reason = f"Required sections/keywords not found: {', '.join(keywords[:5])}"
            recommendations = f"Add required section(s): {', '.join(keywords[:3])}"
            confidence = 0.9
        
        return self._create_result(
            status=status,
            confidence=confidence,
            evidence=evidence,
            failure_reason=failure_reason,
            recommendations=recommendations,
            metadata={'keywords_searched': keywords, 'keywords_found': found_keywords}
        )
    
    def _extract_keywords(self, validation_method: str) -> List[str]:
        """Extract keywords from validation method string."""
        # Look for quoted strings
        keywords = re.findall(r"['\"]([^'\"]+)['\"]", validation_method)
        
        # Also look for common section names
        common_sections = [
            'Competent Person', 'Sampling', 'QA/QC', 'QAQC', 
            'Geology', 'Drilling', 'Methodology', 'Classification',
            'Resource Estimation', 'Environmental', 'Legal'
        ]
        
        for section in common_sections:
            if section.lower() in validation_method.lower() and section not in keywords:
                keywords.append(section)
        
        return keywords
    
    def _extract_snippet(self, text: str, keyword: str, context_chars: int = 150) -> str:
        """Extract text snippet around keyword."""
        text_lower = text.lower()
        keyword_lower = keyword.lower()
        
        pos = text_lower.find(keyword_lower)
        if pos == -1:
            return ""
        
        start = max(0, pos - context_chars)
        end = min(len(text), pos + len(keyword) + context_chars)
        
        snippet = text[start:end].strip()
        if start > 0:
            snippet = "..." + snippet
        if end < len(text):
            snippet = snippet + "..."
        
        return snippet


class RegexValidator(BaseValidator):
    """Validates using regex patterns."""
    
    def validate(self, document_text: str, document_metadata: Dict) -> ValidationResult:
        """Check document against regex patterns."""
        validation_method = self.requirements.get('validation_method', '')
        
        # Extract regex patterns or create basic ones
        patterns = self._create_patterns(validation_method)
        
        matches = []
        evidence_snippets = []
        
        for pattern_dict in patterns:
            pattern = pattern_dict['pattern']
            description = pattern_dict['description']
            
            found_matches = re.finditer(pattern, document_text, re.IGNORECASE | re.MULTILINE)
            for match in found_matches:
                matches.append(match)
                snippet = self._extract_match_snippet(document_text, match)
                evidence_snippets.append(f"{description}: {snippet}")
        
        if matches:
            status = ValidationStatus.PASS
            evidence = ' | '.join(evidence_snippets[:3])
            confidence = min(1.0, len(matches) / len(patterns)) if patterns else 0.8
            failure_reason = ''
            recommendations = ''
        else:
            status = ValidationStatus.FAIL
            evidence = ''
            failure_reason = f"Required patterns not found"
            recommendations = self.requirements.get('example_pass', 'Ensure required format is present')
            confidence = 0.85
        
        return self._create_result(
            status=status,
            confidence=confidence,
            evidence=evidence,
            failure_reason=failure_reason,
            recommendations=recommendations,
            metadata={'patterns_used': len(patterns), 'matches_found': len(matches)}
        )
    
    def _create_patterns(self, validation_method: str) -> List[Dict]:
        """Create regex patterns based on validation method."""
        patterns = []
        
        # Common patterns for mining reports
        if 'name' in validation_method.lower():
            patterns.append({
                'pattern': r'(Dr\.|Mr\.|Ms\.|Mrs\.)\s+[A-Z][a-z]+\s+[A-Z][a-z]+',
                'description': 'Person name'
            })
        
        if 'date' in validation_method.lower():
            patterns.append({
                'pattern': r'\d{1,2}[-/]\d{1,2}[-/]\d{2,4}|\d{4}[-/]\d{1,2}[-/]\d{1,2}',
                'description': 'Date'
            })
        
        if 'numeric' in validation_method.lower() or 'years' in validation_method.lower():
            patterns.append({
                'pattern': r'\d+\s*years?',
                'description': 'Years of experience'
            })
        
        if 'email' in validation_method.lower():
            patterns.append({
                'pattern': r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}',
                'description': 'Email address'
            })
        
        # If no patterns created, add a generic pattern
        if not patterns:
            patterns.append({
                'pattern': r'.+',
                'description': 'Generic content'
            })
        
        return patterns
    
    def _extract_match_snippet(self, text: str, match: re.Match, context_chars: int = 100) -> str:
        """Extract snippet around regex match."""
        start = max(0, match.start() - context_chars)
        end = min(len(text), match.end() + context_chars)
        
        snippet = text[start:end].strip()
        if start > 0:
            snippet = "..." + snippet
        if end < len(text):
            snippet = snippet + "..."
        
        return snippet


class NumericExtractor(BaseValidator):
    """Extracts and validates numeric values."""
    
    def validate(self, document_text: str, document_metadata: Dict) -> ValidationResult:
        """Extract and validate numeric values."""
        validation_method = self.requirements.get('validation_method', '')
        
        # Look for numeric patterns
        numeric_patterns = [
            (r'(\d+(?:\.\d+)?)\s*years?', 'years'),
            (r'(\d+(?:\.\d+)?)\s*%', 'percentage'),
            (r'(\d+(?:\.\d+)?)\s*(?:tons?|tonnes?)', 'tonnage'),
            (r'(\d+(?:\.\d+)?)\s*(?:g/t|ppm)', 'grade'),
            (r'(\d+(?:\.\d+)?)\s*m(?:etres?)?', 'meters'),
        ]
        
        extracted_values = []
        evidence_snippets = []
        
        for pattern, unit_type in numeric_patterns:
            matches = re.finditer(pattern, document_text, re.IGNORECASE)
            for match in matches:
                value = match.group(1)
                extracted_values.append({
                    'value': float(value),
                    'type': unit_type,
                    'text': match.group(0)
                })
                snippet = self._extract_match_snippet(document_text, match)
                evidence_snippets.append(snippet)
        
        if extracted_values:
            status = ValidationStatus.PASS
            evidence = ' | '.join(evidence_snippets[:3])
            confidence = 0.8
            failure_reason = ''
            recommendations = ''
        else:
            status = ValidationStatus.WARN
            evidence = ''
            failure_reason = 'No numeric values extracted - may require manual review'
            recommendations = 'Ensure numeric values are clearly stated with units'
            confidence = 0.5
        
        return self._create_result(
            status=status,
            confidence=confidence,
            evidence=evidence,
            failure_reason=failure_reason,
            recommendations=recommendations,
            metadata={'extracted_values': extracted_values}
        )
    
    def _extract_match_snippet(self, text: str, match: re.Match, context_chars: int = 100) -> str:
        """Extract snippet around match."""
        start = max(0, match.start() - context_chars)
        end = min(len(text), match.end() + context_chars)
        return text[start:end].strip()


class TableDetector(BaseValidator):
    """Detects presence of tables in the document."""
    
    def validate(self, document_text: str, document_metadata: Dict) -> ValidationResult:
        """Detect tables in document."""
        # Simple heuristic: look for table-like patterns
        # Real implementation would use PDF table extraction
        
        table_indicators = [
            r'\|[^\|]+\|[^\|]+\|',  # Markdown-style tables
            r'[-+]{3,}',  # Table borders
            r'\t[^\t]+\t',  # Tab-separated
        ]
        
        table_count = 0
        evidence_snippets = []
        
        for pattern in table_indicators:
            matches = list(re.finditer(pattern, document_text))
            table_count += len(matches)
            
            for match in matches[:2]:  # Limit snippets
                snippet = self._extract_match_snippet(document_text, match)
                evidence_snippets.append(snippet)
        
        # Also check metadata for table information
        tables_in_metadata = document_metadata.get('tables', [])
        
        if table_count > 0 or tables_in_metadata:
            status = ValidationStatus.PASS
            evidence = f"Found {table_count + len(tables_in_metadata)} table(s)"
            confidence = 0.7
            failure_reason = ''
            recommendations = ''
        else:
            status = ValidationStatus.WARN
            evidence = ''
            failure_reason = 'No tables detected'
            recommendations = 'Include required data in tabular format'
            confidence = 0.6
        
        return self._create_result(
            status=status,
            confidence=confidence,
            evidence=evidence,
            failure_reason=failure_reason,
            recommendations=recommendations,
            metadata={'table_count': table_count}
        )
    
    def _extract_match_snippet(self, text: str, match: re.Match, context_chars: int = 100) -> str:
        """Extract snippet around match."""
        start = max(0, match.start() - context_chars)
        end = min(len(text), match.end() + context_chars)
        return text[start:end].strip()


class MetadataValidator(BaseValidator):
    """Validates document metadata."""
    
    def validate(self, document_text: str, document_metadata: Dict) -> ValidationResult:
        """Validate metadata fields."""
        validation_method = self.requirements.get('validation_method', '')
        
        # Expected metadata fields
        expected_fields = self._extract_expected_fields(validation_method)
        
        found_fields = []
        missing_fields = []
        evidence_parts = []
        
        for field in expected_fields:
            if field in document_metadata and document_metadata[field]:
                found_fields.append(field)
                evidence_parts.append(f"{field}: {document_metadata[field]}")
            else:
                missing_fields.append(field)
        
        if not missing_fields:
            status = ValidationStatus.PASS
            evidence = ' | '.join(evidence_parts[:5])
            confidence = 0.9
            failure_reason = ''
            recommendations = ''
        elif found_fields:
            status = ValidationStatus.WARN
            evidence = ' | '.join(evidence_parts[:5])
            confidence = 0.6
            failure_reason = f"Missing metadata fields: {', '.join(missing_fields)}"
            recommendations = f"Add missing metadata: {', '.join(missing_fields)}"
        else:
            status = ValidationStatus.FAIL
            evidence = ''
            confidence = 0.8
            failure_reason = f"Required metadata not found: {', '.join(expected_fields)}"
            recommendations = f"Include required metadata: {', '.join(expected_fields)}"
        
        return self._create_result(
            status=status,
            confidence=confidence,
            evidence=evidence,
            failure_reason=failure_reason,
            recommendations=recommendations,
            metadata={'found_fields': found_fields, 'missing_fields': missing_fields}
        )
    
    def _extract_expected_fields(self, validation_method: str) -> List[str]:
        """Extract expected metadata fields from validation method."""
        fields = []
        
        common_fields = ['name', 'date', 'author', 'title', 'affiliation', 
                        'experience', 'qualification', 'rpo', 'version']
        
        for field in common_fields:
            if field in validation_method.lower():
                fields.append(field)
        
        if not fields:
            fields = ['author', 'date']  # Default minimum
        
        return fields


class RuleEngine:
    """
    Core rule engine that orchestrates validation of documents against PARC rules.
    """
    
    def __init__(self):
        """Initialize rule engine."""
        self.validators = {
            ValidationType.PRESENCE: PresenceValidator,
            ValidationType.PRESENCE_METADATA: PresenceValidator,
            ValidationType.REGEX: RegexValidator,
            ValidationType.NUMERIC: NumericExtractor,
            ValidationType.TABLE: TableDetector,
            ValidationType.METADATA: MetadataValidator,
            ValidationType.CONTENT_VALIDATION: PresenceValidator,  # Use AI for this
            ValidationType.MULTI_CHECK: PresenceValidator,  # Composite validator
        }
    
    def validate_rule(
        self, 
        rule_data: Dict, 
        document_text: str, 
        document_metadata: Dict
    ) -> ValidationResult:
        """
        Validate a single rule against the document.
        
        Args:
            rule_data: Rule information from database
            document_text: Full text of the document
            document_metadata: Metadata extracted from document
            
        Returns:
            ValidationResult with outcome
        """
        # Determine validation type
        requirements = rule_data.get('requirements', {})
        requirement_type = requirements.get('requirement_type', 'presence')
        
        # Map to ValidationType enum
        try:
            validation_type = ValidationType(requirement_type)
        except ValueError:
            # Default to presence check
            validation_type = ValidationType.PRESENCE
            logger.warning(f"Unknown requirement type '{requirement_type}', using PRESENCE")
        
        # Get appropriate validator
        validator_class = self.validators.get(validation_type, PresenceValidator)
        validator = validator_class(rule_data)
        
        # Execute validation
        try:
            result = validator.validate(document_text, document_metadata)
            logger.info(f"Rule {rule_data.get('rule_id')} validated: {result.status}")
            return result
        except Exception as e:
            logger.error(f"Error validating rule {rule_data.get('rule_id')}: {str(e)}")
            # Return failure result
            return ValidationResult(
                rule_id=rule_data.get('rule_id', 'unknown'),
                status=ValidationStatus.FAIL,
                score=0.0,
                confidence=0.0,
                evidence='',
                evidence_location='',
                failure_reason=f"Validation error: {str(e)}",
                recommendations='Manual review required',
                metadata={'error': str(e)}
            )
    
    def validate_all_rules(
        self,
        rules: List[Dict],
        document_text: str,
        document_metadata: Dict
    ) -> List[ValidationResult]:
        """
        Validate all rules against the document.
        
        Args:
            rules: List of rule data dictionaries
            document_text: Full text of the document
            document_metadata: Metadata extracted from document
            
        Returns:
            List of ValidationResults
        """
        results = []
        
        for rule in rules:
            result = self.validate_rule(rule, document_text, document_metadata)
            results.append(result)
        
        return results
