"""
PARC Compliance Scoring Algorithm.

Implements the three-level scoring system:
1. Rule-level scoring (individual rule results)
2. Section-level scoring (batches/categories)
3. Overall compliance scoring with critical failure handling
"""
import logging
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


class ComplianceCategory(str, Enum):
    """Overall compliance categories."""
    FULLY_COMPLIANT = 'fully_compliant'
    SUBSTANTIALLY_COMPLIANT = 'substantially_compliant'
    PARTIALLY_COMPLIANT = 'partially_compliant'
    NON_COMPLIANT = 'non_compliant'


# PARC Batch Weights based on proposed architecture
DEFAULT_BATCH_WEIGHTS = {
    'Competent Person & Ethics': 0.20,  # Batch 1
    'Exploration Results': 0.20,         # Batch 2
    'Mineral Resources': 0.20,           # Batch 3
    'Ore Reserves': 0.15,                # Batch 4
    'Environmental & Social': 0.15,      # Batch 5
    'Legal & Governance': 0.10,          # Batch 6
}

# Batch mappings based on rule IDs
RULE_BATCH_MAPPING = {
    'PARC-COMP': 'Competent Person & Ethics',
    'PARC-ETH': 'Competent Person & Ethics',
    'PARC-SAMP': 'Exploration Results',
    'PARC-QAQC': 'Exploration Results',
    'PARC-LAB': 'Exploration Results',
    'PARC-CLASS': 'Mineral Resources',
    'PARC-EST': 'Mineral Resources',
    'PARC-VP': 'Ore Reserves',
    'PARC-ENV': 'Environmental & Social',
    'PARC-ASM': 'Environmental & Social',
    'PARC-LEGAL': 'Legal & Governance',
}


@dataclass
class RuleScore:
    """Individual rule scoring result."""
    rule_id: str
    status: str  # 'pass', 'warn', 'fail', 'na'
    raw_score: float
    weighted_score: float
    weight: float
    confidence: float
    is_critical: bool
    evidence: str
    failure_reason: str


@dataclass
class SectionScore:
    """Section (batch) level scoring result."""
    section_name: str
    score: float  # 0-100
    total_rules: int
    rules_passed: int
    rules_warned: int
    rules_failed: int
    critical_failures: int
    weight: float
    rule_scores: List[RuleScore]


@dataclass
class ComplianceScore:
    """Overall compliance scoring result."""
    overall_score: float  # 0-100
    compliance_category: ComplianceCategory
    section_scores: List[SectionScore]
    total_rules_checked: int
    rules_passed: int
    rules_warned: int
    rules_failed: int
    critical_failures: int
    critical_failure_cap_applied: bool
    confidence_adjusted: bool
    recommendations: List[str]


class ScoringEngine:
    """
    PARC compliance scoring engine implementing the three-level algorithm.
    """
    
    def __init__(self, batch_weights: Optional[Dict[str, float]] = None):
        """
        Initialize scoring engine.
        
        Args:
            batch_weights: Custom batch weights (defaults to PARC standard weights)
        """
        self.batch_weights = batch_weights or DEFAULT_BATCH_WEIGHTS
        
        # Validate weights sum to 1.0
        total_weight = sum(self.batch_weights.values())
        if abs(total_weight - 1.0) > 0.01:
            logger.warning(f"Batch weights sum to {total_weight}, normalizing to 1.0")
            # Normalize weights
            self.batch_weights = {
                k: v / total_weight for k, v in self.batch_weights.items()
            }
    
    def calculate_compliance_score(
        self,
        validation_results: List[Dict],
        rules_data: List[Dict]
    ) -> ComplianceScore:
        """
        Calculate overall compliance score from validation results.
        
        Args:
            validation_results: List of ValidationResult dictionaries
            rules_data: List of rule data dictionaries (for weights, criticality)
            
        Returns:
            ComplianceScore with complete scoring breakdown
        """
        # Step 1: Calculate rule-level scores
        rule_scores = self._calculate_rule_scores(validation_results, rules_data)
        
        # Step 2: Group rules by section (batch)
        sections = self._group_by_section(rule_scores)
        
        # Step 3: Calculate section-level scores
        section_scores = self._calculate_section_scores(sections)
        
        # Step 4: Calculate overall score
        overall_score, critical_failures = self._calculate_overall_score(section_scores)
        
        # Step 5: Apply critical failure policy
        critical_failure_cap = False
        if critical_failures > 0:
            if overall_score > 75.0:
                overall_score = 75.0
                critical_failure_cap = True
                logger.warning(f"Critical failures detected, capping score at 75%")
        
        # Step 6: Determine compliance category
        compliance_category = self._get_compliance_category(overall_score)
        
        # Step 7: Count statistics
        total_rules = len(rule_scores)
        rules_passed = sum(1 for r in rule_scores if r.status == 'pass')
        rules_warned = sum(1 for r in rule_scores if r.status == 'warn')
        rules_failed = sum(1 for r in rule_scores if r.status == 'fail')
        
        # Step 8: Generate recommendations
        recommendations = self._generate_recommendations(
            section_scores, critical_failures, overall_score
        )
        
        return ComplianceScore(
            overall_score=round(overall_score, 2),
            compliance_category=compliance_category,
            section_scores=section_scores,
            total_rules_checked=total_rules,
            rules_passed=rules_passed,
            rules_warned=rules_warned,
            rules_failed=rules_failed,
            critical_failures=critical_failures,
            critical_failure_cap_applied=critical_failure_cap,
            confidence_adjusted=False,  # TODO: Implement confidence adjustment
            recommendations=recommendations
        )
    
    def _calculate_rule_scores(
        self,
        validation_results: List[Dict],
        rules_data: List[Dict]
    ) -> List[RuleScore]:
        """Calculate individual rule scores."""
        rule_scores = []
        
        # Create lookup for rule data
        rules_lookup = {r['rule_id']: r for r in rules_data}
        
        for result in validation_results:
            rule_id = result.get('rule_id', '')
            rule_data = rules_lookup.get(rule_id, {})
            
            status = result.get('status', 'fail')
            confidence = result.get('confidence', 1.0)
            raw_score = result.get('score', 0.0)
            
            # Get rule weight (priority field in model)
            weight = float(rule_data.get('priority', 5))
            
            # Determine if critical
            requirements = rule_data.get('requirements', {})
            criticality = requirements.get('criticality', 'minor')
            is_critical = criticality.lower() == 'critical'
            
            # Apply status-based scoring
            if status == 'pass':
                weighted_score = weight * 1.0
            elif status == 'warn':
                weighted_score = weight * 0.5
            elif status == 'na':
                weighted_score = 0.0
                weight = 0.0  # Don't count N/A rules in denominator
            else:  # fail
                weighted_score = 0.0
            
            # Apply confidence factor
            if confidence < 0.6:
                weighted_score *= 0.0  # Flag for human review
            elif confidence < 0.8:
                weighted_score *= 0.9
            
            rule_scores.append(RuleScore(
                rule_id=rule_id,
                status=status,
                raw_score=raw_score,
                weighted_score=weighted_score,
                weight=weight,
                confidence=confidence,
                is_critical=is_critical,
                evidence=result.get('evidence', ''),
                failure_reason=result.get('failure_reason', '')
            ))
        
        return rule_scores
    
    def _group_by_section(self, rule_scores: List[RuleScore]) -> Dict[str, List[RuleScore]]:
        """Group rule scores by section/batch."""
        sections = {}
        
        for rule_score in rule_scores:
            # Determine section from rule ID prefix
            section_name = self._get_section_name(rule_score.rule_id)
            
            if section_name not in sections:
                sections[section_name] = []
            
            sections[section_name].append(rule_score)
        
        return sections
    
    def _get_section_name(self, rule_id: str) -> str:
        """Determine section name from rule ID."""
        # Extract prefix (e.g., PARC-COMP from PARC-COMP-001)
        parts = rule_id.split('-')
        if len(parts) >= 2:
            prefix = f"{parts[0]}-{parts[1]}"
            return RULE_BATCH_MAPPING.get(prefix, 'Other')
        
        return 'Other'
    
    def _calculate_section_scores(
        self,
        sections: Dict[str, List[RuleScore]]
    ) -> List[SectionScore]:
        """Calculate section-level scores."""
        section_scores = []
        
        for section_name, rule_scores in sections.items():
            if not rule_scores:
                continue
            
            # Calculate weighted average for section
            total_weight = sum(r.weight for r in rule_scores)
            total_score = sum(r.weighted_score for r in rule_scores)
            
            if total_weight > 0:
                section_score = (total_score / total_weight) * 100.0
            else:
                section_score = 0.0
            
            # Count statistics
            total_rules = len(rule_scores)
            rules_passed = sum(1 for r in rule_scores if r.status == 'pass')
            rules_warned = sum(1 for r in rule_scores if r.status == 'warn')
            rules_failed = sum(1 for r in rule_scores if r.status == 'fail')
            critical_failures = sum(1 for r in rule_scores if r.is_critical and r.status == 'fail')
            
            # Get section weight
            section_weight = self.batch_weights.get(section_name, 0.0)
            
            section_scores.append(SectionScore(
                section_name=section_name,
                score=round(section_score, 2),
                total_rules=total_rules,
                rules_passed=rules_passed,
                rules_warned=rules_warned,
                rules_failed=rules_failed,
                critical_failures=critical_failures,
                weight=section_weight,
                rule_scores=rule_scores
            ))
        
        return section_scores
    
    def _calculate_overall_score(
        self,
        section_scores: List[SectionScore]
    ) -> Tuple[float, int]:
        """
        Calculate overall weighted score.
        
        Returns:
            Tuple of (overall_score, critical_failures_count)
        """
        overall_score = 0.0
        total_critical_failures = 0
        
        for section in section_scores:
            # Weight section score by its batch weight
            weighted_contribution = section.score * section.weight
            overall_score += weighted_contribution
            total_critical_failures += section.critical_failures
        
        return overall_score, total_critical_failures
    
    def _get_compliance_category(self, score: float) -> ComplianceCategory:
        """Determine compliance category from score."""
        if score >= 90.0:
            return ComplianceCategory.FULLY_COMPLIANT
        elif score >= 75.0:
            return ComplianceCategory.SUBSTANTIALLY_COMPLIANT
        elif score >= 60.0:
            return ComplianceCategory.PARTIALLY_COMPLIANT
        else:
            return ComplianceCategory.NON_COMPLIANT
    
    def _generate_recommendations(
        self,
        section_scores: List[SectionScore],
        critical_failures: int,
        overall_score: float
    ) -> List[str]:
        """Generate prioritized recommendations."""
        recommendations = []
        
        # Critical failures first
        if critical_failures > 0:
            recommendations.append(
                f"⚠️ CRITICAL: Address {critical_failures} critical rule failure(s) immediately"
            )
        
        # Identify weakest sections
        sorted_sections = sorted(section_scores, key=lambda s: s.score)
        
        for section in sorted_sections[:3]:  # Top 3 weakest sections
            if section.score < 75.0:
                if section.rules_failed > 0:
                    recommendations.append(
                        f"Improve '{section.section_name}' section "
                        f"({section.score:.0f}%): {section.rules_failed} rule(s) failed"
                    )
        
        # Quick wins (warnings that can become passes)
        total_warnings = sum(s.rules_warned for s in section_scores)
        if total_warnings > 0:
            recommendations.append(
                f"Quick win: Address {total_warnings} warning(s) to improve score significantly"
            )
        
        # Overall guidance
        if overall_score < 60.0:
            recommendations.append(
                "Consider comprehensive review and remediation before submission"
            )
        elif overall_score < 75.0:
            recommendations.append(
                "Address major issues to reach substantial compliance (75%+)"
            )
        elif overall_score < 90.0:
            recommendations.append(
                "Minor improvements needed for full compliance (90%+)"
            )
        
        return recommendations[:7]  # Limit to 7 recommendations
