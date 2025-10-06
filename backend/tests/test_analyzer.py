"""
Comprehensive unit tests for PARC compliance analyzer.
"""
import pytest
import json
import os
import tempfile
from unittest.mock import patch, MagicMock, mock_open
from pathlib import Path

from app.compliance.analyzer import ParcComplianceAnalyzer
from app.config import Config


@pytest.mark.unit
class TestParcComplianceAnalyzer:
    """Test cases for PARC compliance analyzer initialization and configuration."""
    
    def test_analyzer_initialization_default(self):
        """Test analyzer initialization with default parameters."""
        analyzer = ParcComplianceAnalyzer()
        
        assert analyzer.parc_version == "2023"
        assert analyzer.config is None
        assert analyzer.use_ai is False
        assert analyzer.gemini_service is None
        assert analyzer.nlp_model is None
        assert isinstance(analyzer.rules, list)
        
    def test_analyzer_initialization_with_config(self):
        """Test analyzer initialization with configuration."""
        config = Config()
        config.GEMINI_API_KEY = None  # No API key, should disable AI
        
        analyzer = ParcComplianceAnalyzer(parc_version="2023", config=config, use_ai=True)
        
        assert analyzer.parc_version == "2023"
        assert analyzer.config == config
        assert analyzer.use_ai is False  # Should be disabled due to missing API key
        assert analyzer.gemini_service is None
        
    def test_analyzer_initialization_with_ai_enabled(self):
        """Test analyzer initialization with AI enabled."""
        config = Config()
        config.GEMINI_API_KEY = "test-api-key"
        
        with patch('app.compliance.analyzer.GeminiComplianceService') as mock_service:
            mock_service.return_value = MagicMock()
            
            analyzer = ParcComplianceAnalyzer(parc_version="2023", config=config, use_ai=True)
            
            assert analyzer.parc_version == "2023"
            assert analyzer.config == config
            assert analyzer.use_ai is True
            assert analyzer.gemini_service is not None
            
    def test_analyzer_ai_initialization_failure(self):
        """Test analyzer handles AI service initialization failure."""
        config = Config()
        config.GEMINI_API_KEY = "test-api-key"
        
        with patch('app.compliance.analyzer.GeminiComplianceService') as mock_service:
            mock_service.side_effect = Exception("API initialization failed")
            
            analyzer = ParcComplianceAnalyzer(parc_version="2023", config=config, use_ai=True)
            
            # Should fall back to non-AI mode
            assert analyzer.use_ai is False
            assert analyzer.gemini_service is None


@pytest.mark.unit
class TestParcRuleLoading:
    """Test cases for PARC rule loading functionality."""
    
    def create_mock_rules_directory(self, temp_dir):
        """Create a mock PARC rules directory structure."""
        rules_dir = Path(temp_dir) / "parc_rules" / "2023"
        rules_dir.mkdir(parents=True, exist_ok=True)
        
        # Create mock rule files
        batch01_rules = [
            {
                "id": "PARC-COMP-001",
                "parc_section": "2.1",
                "requirement_text": "Report must state full name of Competent Person",
                "requirement_type": "presence_metadata",
                "criticality": "critical",
                "weight": 12,
                "validation_method": "presence + metadata extraction",
                "tags": ["CompetentPerson", "Authorship"],
                "parc_version": "2023"
            },
            {
                "id": "PARC-COMP-002", 
                "parc_section": "2.3",
                "requirement_text": "Competent Person must have minimum 5 years experience",
                "requirement_type": "content_validation",
                "criticality": "critical",
                "weight": 11,
                "validation_method": "nlp semantic extraction",
                "tags": ["CompetentPerson", "Experience"],
                "parc_version": "2023"
            }
        ]
        
        batch02_rules = [
            {
                "id": "PARC-GEOL-001",
                "parc_section": "3.1",
                "requirement_text": "Geological information must be clearly presented",
                "requirement_type": "content_validation", 
                "criticality": "major",
                "weight": 8,
                "validation_method": "structure analysis",
                "tags": ["Geology", "Presentation"],
                "parc_version": "2023"
            }
        ]
        
        # Write rule files
        with open(rules_dir / "batch01.json", 'w') as f:
            json.dump(batch01_rules, f)
            
        with open(rules_dir / "batch02.json", 'w') as f:
            json.dump(batch02_rules, f)
            
        return str(rules_dir.parent.parent)  # Return path to parc_rules directory
        
    def test_load_parc_rules_success(self):
        """Test successful PARC rules loading."""
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create mock rules directory
            rules_path = self.create_mock_rules_directory(temp_dir)
            
            # Change to temp directory for testing
            original_cwd = os.getcwd()
            try:
                os.chdir(temp_dir)
                
                analyzer = ParcComplianceAnalyzer(parc_version="2023")
                
                # Should have loaded all rules from both files
                assert len(analyzer.rules) == 3
                
                # Check specific rules
                rule_ids = [rule['id'] for rule in analyzer.rules]
                assert 'PARC-COMP-001' in rule_ids
                assert 'PARC-COMP-002' in rule_ids
                assert 'PARC-GEOL-001' in rule_ids
                
            finally:
                os.chdir(original_cwd)
                
    def test_load_parc_rules_missing_directory(self):
        """Test PARC rules loading with missing directory."""
        with tempfile.TemporaryDirectory() as temp_dir:
            original_cwd = os.getcwd()
            try:
                os.chdir(temp_dir)
                
                with pytest.raises(FileNotFoundError):
                    analyzer = ParcComplianceAnalyzer(parc_version="2023")
                    
            finally:
                os.chdir(original_cwd)
                
    def test_load_parc_rules_invalid_json(self):
        """Test PARC rules loading with invalid JSON files."""
        with tempfile.TemporaryDirectory() as temp_dir:
            rules_dir = Path(temp_dir) / "parc_rules" / "2023" 
            rules_dir.mkdir(parents=True, exist_ok=True)
            
            # Create invalid JSON file
            with open(rules_dir / "invalid.json", 'w') as f:
                f.write("{ invalid json content")
                
            # Create valid JSON file
            valid_rules = [{"id": "PARC-VALID-001", "parc_version": "2023"}]
            with open(rules_dir / "valid.json", 'w') as f:
                json.dump(valid_rules, f)
                
            original_cwd = os.getcwd()
            try:
                os.chdir(temp_dir)
                
                analyzer = ParcComplianceAnalyzer(parc_version="2023")
                
                # Should load valid rules and skip invalid ones
                assert len(analyzer.rules) == 1
                assert analyzer.rules[0]['id'] == 'PARC-VALID-001'
                
            finally:
                os.chdir(original_cwd)
                
    def test_load_parc_rules_empty_directory(self):
        """Test PARC rules loading with empty directory."""
        with tempfile.TemporaryDirectory() as temp_dir:
            rules_dir = Path(temp_dir) / "parc_rules" / "2023"
            rules_dir.mkdir(parents=True, exist_ok=True)
            
            original_cwd = os.getcwd()
            try:
                os.chdir(temp_dir)
                
                analyzer = ParcComplianceAnalyzer(parc_version="2023")
                
                # Should have empty rules list
                assert len(analyzer.rules) == 0
                
            finally:
                os.chdir(original_cwd)
                
    def test_load_parc_rules_different_version(self):
        """Test PARC rules loading with different version."""
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create rules for version 2024
            rules_dir = Path(temp_dir) / "parc_rules" / "2024"
            rules_dir.mkdir(parents=True, exist_ok=True)
            
            rules_2024 = [
                {
                    "id": "PARC-2024-001",
                    "parc_version": "2024",
                    "requirement_text": "Updated requirement for 2024"
                }
            ]
            
            with open(rules_dir / "batch01.json", 'w') as f:
                json.dump(rules_2024, f)
                
            original_cwd = os.getcwd()
            try:
                os.chdir(temp_dir)
                
                analyzer = ParcComplianceAnalyzer(parc_version="2024")
                
                assert len(analyzer.rules) == 1
                assert analyzer.rules[0]['id'] == 'PARC-2024-001'
                assert analyzer.rules[0]['parc_version'] == '2024'
                
            finally:
                os.chdir(original_cwd)


@pytest.mark.unit
class TestAnalyzeReportMethod:
    """Test cases for the analyze_report method."""
    
    @pytest.fixture
    def mock_analyzer(self):
        """Create analyzer with mocked rules for testing."""
        analyzer = ParcComplianceAnalyzer(parc_version="2023", use_ai=False)
        
        # Mock rules
        analyzer.rules = [
            {
                "id": "PARC-TEST-001",
                "requirement_text": "Test requirement 1",
                "criticality": "critical",
                "weight": 12,
                "requirement_type": "presence_metadata"
            },
            {
                "id": "PARC-TEST-002", 
                "requirement_text": "Test requirement 2",
                "criticality": "major",
                "weight": 8,
                "requirement_type": "content_validation"
            },
            {
                "id": "PARC-TEST-003",
                "requirement_text": "Test requirement 3", 
                "criticality": "minor",
                "weight": 4,
                "requirement_type": "validation_crosscheck"
            }
        ]
        
        return analyzer
        
    def test_analyze_report_file_not_found(self, mock_analyzer):
        """Test analyze_report with non-existent file."""
        with pytest.raises(FileNotFoundError):
            mock_analyzer.analyze_report("/path/to/nonexistent/file.pdf")
            
    def test_analyze_report_with_rules_subset(self, mock_analyzer):
        """Test analyze_report with rules subset."""
        # Mock PDF processing
        with patch('app.compliance.analyzer.pdfplumber.open') as mock_pdf:
            mock_page = MagicMock()
            mock_page.extract_text.return_value = "Sample extracted text"
            mock_pdf.return_value.__enter__.return_value.pages = [mock_page]
            
            # Mock rule validation methods
            with patch.object(mock_analyzer, '_validate_rule') as mock_validate:
                mock_validate.return_value = {
                    'passed': True,
                    'score': 100.0,
                    'evidence_found': 'Test evidence',
                    'confidence': 0.9
                }
                
                # Test with subset of rules
                rules_subset = ['PARC-TEST-001', 'PARC-TEST-003']
                
                with patch('os.path.exists', return_value=True):
                    result = mock_analyzer.analyze_report("test.pdf", rules_subset=rules_subset)
                    
                # Should only validate specified rules
                assert mock_validate.call_count == len(rules_subset)
                
                # Check result structure
                assert 'overall_score' in result
                assert 'compliance_level' in result
                assert 'total_rules_checked' in result
                assert 'rule_results' in result
                assert len(result['rule_results']) == len(rules_subset)
                
    def test_analyze_report_all_rules_pass(self, mock_analyzer):
        """Test analyze_report when all rules pass."""
        with patch('app.compliance.analyzer.pdfplumber.open') as mock_pdf:
            mock_page = MagicMock()
            mock_page.extract_text.return_value = "Complete document text"
            mock_pdf.return_value.__enter__.return_value.pages = [mock_page]
            
            with patch.object(mock_analyzer, '_validate_rule') as mock_validate:
                mock_validate.return_value = {
                    'passed': True,
                    'score': 100.0,
                    'evidence_found': 'All requirements met',
                    'confidence': 0.95
                }
                
                with patch('os.path.exists', return_value=True):
                    result = mock_analyzer.analyze_report("test.pdf")
                    
                assert result['overall_score'] == 100.0
                assert result['compliance_level'] == 'compliant'
                assert result['rules_passed'] == len(mock_analyzer.rules)
                assert result['rules_failed'] == 0
                assert result['critical_failures'] == 0
                
    def test_analyze_report_critical_failure(self, mock_analyzer):
        """Test analyze_report with critical rule failure."""
        with patch('app.compliance.analyzer.pdfplumber.open') as mock_pdf:
            mock_page = MagicMock()
            mock_page.extract_text.return_value = "Incomplete document"
            mock_pdf.return_value.__enter__.return_value.pages = [mock_page]
            
            def mock_validate_rule(rule, extracted_text, metadata=None):
                if rule['id'] == 'PARC-TEST-001' and rule['criticality'] == 'critical':
                    return {
                        'passed': False,
                        'score': 0.0,
                        'evidence_found': None,
                        'failure_reason': 'Critical requirement not met',
                        'confidence': 0.9
                    }
                return {
                    'passed': True,
                    'score': 100.0,
                    'evidence_found': 'Requirement met',
                    'confidence': 0.9
                }
                
            with patch.object(mock_analyzer, '_validate_rule', side_effect=mock_validate_rule):
                with patch('os.path.exists', return_value=True):
                    result = mock_analyzer.analyze_report("test.pdf")
                    
                # Should have critical failure
                assert result['critical_failures'] == 1
                assert result['compliance_level'] in ['non_compliant', 'partially_compliant']
                assert result['rules_failed'] == 1
                assert result['overall_score'] < 100.0
                
    def test_analyze_report_pdf_processing_error(self, mock_analyzer):
        """Test analyze_report with PDF processing error."""
        with patch('app.compliance.analyzer.pdfplumber.open') as mock_pdf:
            mock_pdf.side_effect = Exception("PDF processing error")
            
            with patch('os.path.exists', return_value=True):
                with pytest.raises(Exception, match="PDF processing error"):
                    mock_analyzer.analyze_report("test.pdf")


@pytest.mark.unit
class TestRuleValidationMethods:
    """Test cases for rule validation methods."""
    
    @pytest.fixture
    def mock_analyzer(self):
        """Create analyzer for testing validation methods."""
        return ParcComplianceAnalyzer(parc_version="2023", use_ai=False)
        
    def test_validate_rule_presence_metadata(self, mock_analyzer):
        """Test validation of presence_metadata rule type."""
        rule = {
            'id': 'PARC-TEST-001',
            'requirement_type': 'presence_metadata',
            'requirement_text': 'Report must contain competent person name',
            'validation_method': 'presence + metadata extraction (name)',
            'criticality': 'critical',
            'weight': 12
        }
        
        # Text with competent person information
        text_with_cp = "Competent Person: Dr. John Smith, MSc Geology"
        result = mock_analyzer._validate_rule(rule, text_with_cp)
        
        assert isinstance(result, dict)
        assert 'passed' in result
        assert 'score' in result
        assert 'evidence_found' in result
        
        # Text without competent person information
        text_without_cp = "This is a mining report with geological data"
        result = mock_analyzer._validate_rule(rule, text_without_cp)
        
        assert result['passed'] is False
        
    def test_validate_rule_content_validation(self, mock_analyzer):
        """Test validation of content_validation rule type."""
        rule = {
            'id': 'PARC-TEST-002',
            'requirement_type': 'content_validation',
            'requirement_text': 'Must contain geological survey data',
            'validation_method': 'nlp semantic extraction',
            'criticality': 'major',
            'weight': 8
        }
        
        geological_text = "Geological survey shows gold deposits in quartz veins"
        result = mock_analyzer._validate_rule(rule, geological_text)
        
        assert isinstance(result, dict)
        assert 'passed' in result
        assert 'score' in result
        
    def test_validate_rule_validation_crosscheck(self, mock_analyzer):
        """Test validation of validation_crosscheck rule type.""" 
        rule = {
            'id': 'PARC-TEST-003',
            'requirement_type': 'validation_crosscheck',
            'requirement_text': 'RPO membership verification required',
            'validation_method': 'regex to extract RPO name',
            'criticality': 'critical',
            'weight': 12
        }
        
        text_with_rpo = "Member of Geological Society of South Africa (RPO)"
        result = mock_analyzer._validate_rule(rule, text_with_rpo)
        
        assert isinstance(result, dict)
        assert 'passed' in result
        
    def test_validate_rule_presence_signature(self, mock_analyzer):
        """Test validation of presence_signature rule type."""
        rule = {
            'id': 'PARC-TEST-004',
            'requirement_type': 'presence_signature',
            'requirement_text': 'Report must be signed by competent person',
            'validation_method': 'signature detection',
            'criticality': 'critical',
            'weight': 12
        }
        
        signed_text = "Signed: Dr. John Smith, Professional Geologist"
        result = mock_analyzer._validate_rule(rule, signed_text)
        
        assert isinstance(result, dict)
        assert 'passed' in result
        
    def test_validate_rule_unknown_type(self, mock_analyzer):
        """Test validation with unknown rule type."""
        rule = {
            'id': 'PARC-TEST-UNKNOWN',
            'requirement_type': 'unknown_type',
            'requirement_text': 'Unknown requirement type',
            'validation_method': 'unknown method',
            'criticality': 'minor',
            'weight': 4
        }
        
        result = mock_analyzer._validate_rule(rule, "Some text")
        
        # Should handle unknown types gracefully
        assert isinstance(result, dict)
        assert 'passed' in result
        # Unknown types might be marked as not applicable or failed


@pytest.mark.unit
class TestScoringAlgorithm:
    """Test cases for compliance scoring algorithm."""
    
    def test_calculate_compliance_score_all_pass(self):
        """Test scoring when all rules pass."""
        rule_results = [
            {'passed': True, 'score': 100.0, 'weight': 12, 'criticality': 'critical'},
            {'passed': True, 'score': 100.0, 'weight': 8, 'criticality': 'major'},
            {'passed': True, 'score': 100.0, 'weight': 4, 'criticality': 'minor'}
        ]
        
        analyzer = ParcComplianceAnalyzer()
        overall_score = analyzer._calculate_overall_score(rule_results)
        
        assert overall_score == 100.0
        
    def test_calculate_compliance_score_mixed_results(self):
        """Test scoring with mixed pass/fail results."""
        rule_results = [
            {'passed': True, 'score': 100.0, 'weight': 12, 'criticality': 'critical'},
            {'passed': False, 'score': 0.0, 'weight': 8, 'criticality': 'major'},
            {'passed': True, 'score': 100.0, 'weight': 4, 'criticality': 'minor'}
        ]
        
        analyzer = ParcComplianceAnalyzer()
        overall_score = analyzer._calculate_overall_score(rule_results)
        
        # Should be weighted average: (12*100 + 8*0 + 4*100) / (12+8+4) = 1600/24 = 66.67
        expected_score = (12*100 + 8*0 + 4*100) / (12+8+4)
        assert abs(overall_score - expected_score) < 0.1
        
    def test_calculate_compliance_score_critical_failure_cap(self):
        """Test scoring cap for critical failures.""" 
        rule_results = [
            {'passed': False, 'score': 0.0, 'weight': 12, 'criticality': 'critical'},
            {'passed': True, 'score': 100.0, 'weight': 8, 'criticality': 'major'},
            {'passed': True, 'score': 100.0, 'weight': 4, 'criticality': 'minor'}
        ]
        
        analyzer = ParcComplianceAnalyzer()
        overall_score = analyzer._calculate_overall_score(rule_results)
        
        # With critical failure, score should be capped
        assert overall_score <= 75.0  # Common cap for critical failures
        
    def test_determine_compliance_level(self):
        """Test compliance level determination from scores."""
        analyzer = ParcComplianceAnalyzer()
        
        # Test different score ranges
        assert analyzer._determine_compliance_level(95.0) == 'compliant'
        assert analyzer._determine_compliance_level(85.0) == 'compliant' 
        assert analyzer._determine_compliance_level(75.0) == 'partially_compliant'
        assert analyzer._determine_compliance_level(65.0) == 'partially_compliant'
        assert analyzer._determine_compliance_level(55.0) == 'non_compliant'
        assert analyzer._determine_compliance_level(0.0) == 'non_compliant'
        
    def test_scoring_edge_cases(self):
        """Test scoring algorithm edge cases."""
        analyzer = ParcComplianceAnalyzer()
        
        # Empty rule results
        assert analyzer._calculate_overall_score([]) == 0.0
        
        # All zero weights
        rule_results = [
            {'passed': True, 'score': 100.0, 'weight': 0, 'criticality': 'minor'}
        ]
        result = analyzer._calculate_overall_score(rule_results)
        assert result == 0.0 or result == 100.0  # Depends on implementation


@pytest.mark.unit
class TestAnalyzerIntegration:
    """Integration tests for analyzer components."""
    
    def test_end_to_end_analysis_workflow(self):
        """Test complete analysis workflow without external dependencies."""
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create minimal rule set
            rules_dir = Path(temp_dir) / "parc_rules" / "2023"
            rules_dir.mkdir(parents=True, exist_ok=True)
            
            test_rules = [
                {
                    "id": "PARC-INT-001",
                    "requirement_text": "Test integration requirement",
                    "requirement_type": "presence_metadata",
                    "criticality": "major",
                    "weight": 10,
                    "validation_method": "simple text search",
                    "parc_version": "2023"
                }
            ]
            
            with open(rules_dir / "test.json", 'w') as f:
                json.dump(test_rules, f)
                
            # Create test PDF content
            test_pdf_content = "This document contains the test integration requirement data."
            
            original_cwd = os.getcwd()
            try:
                os.chdir(temp_dir)
                
                # Initialize analyzer
                analyzer = ParcComplianceAnalyzer(parc_version="2023", use_ai=False)
                
                # Mock PDF processing
                with patch('app.compliance.analyzer.pdfplumber.open') as mock_pdf:
                    mock_page = MagicMock()
                    mock_page.extract_text.return_value = test_pdf_content
                    mock_pdf.return_value.__enter__.return_value.pages = [mock_page]
                    
                    with patch('os.path.exists', return_value=True):
                        result = analyzer.analyze_report("test.pdf")
                        
                # Verify complete result structure
                required_fields = [
                    'overall_score', 'compliance_level', 'total_rules_checked',
                    'rules_passed', 'rules_failed', 'critical_failures',
                    'rule_results', 'analysis_metadata'
                ]
                
                for field in required_fields:
                    assert field in result
                    
                assert isinstance(result['overall_score'], (int, float))
                assert result['compliance_level'] in ['compliant', 'partially_compliant', 'non_compliant']
                assert isinstance(result['rule_results'], list)
                assert len(result['rule_results']) == 1
                
            finally:
                os.chdir(original_cwd)
                
    def test_analyzer_error_recovery(self):
        """Test analyzer error recovery and graceful degradation."""
        analyzer = ParcComplianceAnalyzer(use_ai=False)
        analyzer.rules = []  # Empty rules to test error handling
        
        with patch('app.compliance.analyzer.pdfplumber.open') as mock_pdf:
            mock_page = MagicMock()
            mock_page.extract_text.return_value = "Test document"
            mock_pdf.return_value.__enter__.return_value.pages = [mock_page]
            
            with patch('os.path.exists', return_value=True):
                result = analyzer.analyze_report("test.pdf")
                
            # Should handle empty rules gracefully
            assert result['total_rules_checked'] == 0
            assert result['overall_score'] == 0.0
            assert result['compliance_level'] == 'non_compliant'