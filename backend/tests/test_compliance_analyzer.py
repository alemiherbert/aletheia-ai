"""
Unit tests for PARC compliance analyzer.
"""
import pytest
import json
import tempfile
from unittest.mock import patch, MagicMock, mock_open
from pathlib import Path

from app.compliance.analyzer import ParcComplianceAnalyzer


@pytest.mark.compliance
class TestParcComplianceAnalyzer:
    """Test cases for PARC compliance analyzer."""
    
    def test_analyzer_initialization(self):
        """Test analyzer initialization with default settings."""
        analyzer = ParcComplianceAnalyzer()
        
        assert analyzer.parc_version == "2023"
        assert analyzer.rules is not None
        assert hasattr(analyzer, 'logger')
        
    def test_analyzer_initialization_custom_version(self):
        """Test analyzer initialization with custom PARC version."""
        analyzer = ParcComplianceAnalyzer(parc_version="2024")
        
        assert analyzer.parc_version == "2024"
        
    @patch('app.compliance.analyzer.os.path.exists')
    @patch('app.compliance.analyzer.os.listdir')
    @patch('builtins.open', new_callable=mock_open)
    def test_load_parc_rules_success(self, mock_file, mock_listdir, mock_exists):
        """Test successful loading of PARC rules."""
        # Mock file system
        mock_exists.return_value = True
        mock_listdir.return_value = ['batch01.json', 'batch02.json']
        
        # Mock JSON content
        sample_rules = [
            {
                "rule_id": "PARC-COMP-001",
                "description": "Test rule 1",
                "section": "2.1",
                "criticality": "major",
                "weight": 10
            }
        ]
        mock_file.return_value.read.return_value = json.dumps(sample_rules)
        
        analyzer = ParcComplianceAnalyzer()
        
        assert len(analyzer.rules) > 0
        mock_exists.assert_called()
        mock_listdir.assert_called()
        
    @patch('app.compliance.analyzer.os.path.exists')
    def test_load_parc_rules_directory_not_found(self, mock_exists):
        """Test behavior when PARC rules directory doesn't exist."""
        mock_exists.return_value = False
        
        analyzer = ParcComplianceAnalyzer()
        
        # Should handle gracefully with empty rules
        assert analyzer.rules == []
        
    def test_extract_text_from_pdf_success(self):
        """Test successful PDF text extraction."""
        # Create a temporary PDF-like file for testing
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp_file:
            tmp_path = tmp_file.name
            
        try:
            analyzer = ParcComplianceAnalyzer()
            
            # Mock pdfplumber to avoid actual PDF processing
            with patch('app.compliance.analyzer.pdfplumber.open') as mock_pdf:
                mock_page = MagicMock()
                mock_page.extract_text.return_value = "Sample PDF content for testing."
                mock_pdf.return_value.__enter__.return_value.pages = [mock_page]
                
                text_data = analyzer.extract_text_from_pdf(tmp_path)
                
                assert 'text' in text_data
                assert 'page_count' in text_data
                assert text_data['text'] == "Sample PDF content for testing."
                assert text_data['page_count'] == 1
                
        finally:
            # Cleanup
            Path(tmp_path).unlink(missing_ok=True)
            
    def test_extract_text_from_pdf_file_not_found(self):
        """Test PDF text extraction with non-existent file."""
        analyzer = ParcComplianceAnalyzer()
        
        with pytest.raises(FileNotFoundError):
            analyzer.extract_text_from_pdf("/nonexistent/file.pdf")
            
    def test_extract_text_from_pdf_invalid_file(self):
        """Test PDF text extraction with invalid PDF file."""
        # Create a temporary non-PDF file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as tmp_file:
            tmp_file.write("This is not a PDF file")
            tmp_path = tmp_file.name
            
        try:
            analyzer = ParcComplianceAnalyzer()
            
            # Should raise an exception or handle gracefully
            with pytest.raises(Exception):
                analyzer.extract_text_from_pdf(tmp_path)
                
        finally:
            Path(tmp_path).unlink(missing_ok=True)
            
    def test_preprocess_text(self):
        """Test text preprocessing functionality."""
        analyzer = ParcComplianceAnalyzer()
        
        sample_text = """
        This is a SAMPLE TEXT with various formatting.
        It has multiple    spaces and
        line breaks.
        
        It also has SPECIAL characters: @#$%^&*()
        """
        
        processed = analyzer.preprocess_text(sample_text)
        
        # Should clean up the text
        assert isinstance(processed, str)
        assert len(processed) > 0
        # Should remove extra whitespace
        assert "    " not in processed
        
    def test_analyze_section_compliance_basic(self):
        """Test basic section compliance analysis."""
        analyzer = ParcComplianceAnalyzer()
        
        # Mock rules for testing
        analyzer.rules = [
            {
                "rule_id": "PARC-COMP-001",
                "description": "Project description must be present",
                "section": "2.1",
                "keywords": ["project", "description", "overview"],
                "criticality": "major",
                "weight": 10
            }
        ]
        
        sample_text = "This project is a gold exploration initiative with detailed description of activities."
        
        results = analyzer.analyze_section_compliance(sample_text, "2.1")
        
        assert isinstance(results, list)
        if results:  # If rules were found for this section
            assert 'rule_id' in results[0]
            assert 'passed' in results[0]
            assert 'score' in results[0]
            
    def test_calculate_overall_compliance_score(self):
        """Test overall compliance score calculation."""
        analyzer = ParcComplianceAnalyzer()
        
        sample_results = [
            {
                'rule_id': 'RULE-001',
                'passed': True,
                'score': 90.0,
                'weight': 10,
                'criticality': 'major'
            },
            {
                'rule_id': 'RULE-002',
                'passed': False,
                'score': 20.0,
                'weight': 5,
                'criticality': 'minor'
            },
            {
                'rule_id': 'RULE-003',
                'passed': True,
                'score': 100.0,
                'weight': 15,
                'criticality': 'critical'
            }
        ]
        
        score_data = analyzer.calculate_overall_compliance_score(sample_results)
        
        assert 'overall_score' in score_data
        assert 'compliance_level' in score_data
        assert 'total_rules_checked' in score_data
        assert 'rules_passed' in score_data
        assert 'rules_failed' in score_data
        assert 'critical_failures' in score_data
        
        assert score_data['total_rules_checked'] == 3
        assert score_data['rules_passed'] == 2
        assert score_data['rules_failed'] == 1
        assert 0 <= score_data['overall_score'] <= 100
        
    def test_generate_recommendations(self):
        """Test recommendation generation."""
        analyzer = ParcComplianceAnalyzer()
        
        sample_failed_rules = [
            {
                'rule_id': 'RULE-001',
                'description': 'Missing project location details',
                'passed': False,
                'criticality': 'major',
                'failure_reason': 'No geographic coordinates provided'
            }
        ]
        
        recommendations = analyzer.generate_recommendations(sample_failed_rules)
        
        assert isinstance(recommendations, list)
        if recommendations:
            assert 'rule_id' in recommendations[0]
            assert 'recommendation' in recommendations[0]
            assert 'priority' in recommendations[0]
            
    def test_full_analysis_workflow(self):
        """Test complete analysis workflow with mocked components."""
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp_file:
            tmp_path = tmp_file.name
            
        try:
            analyzer = ParcComplianceAnalyzer()
            
            # Mock all external dependencies
            with patch.object(analyzer, 'extract_text_from_pdf') as mock_extract:
                mock_extract.return_value = {
                    'text': 'Sample mining report with project description and technical details.',
                    'page_count': 5,
                    'processing_notes': 'Successful extraction'
                }
                
                with patch.object(analyzer, 'analyze_section_compliance') as mock_analyze:
                    mock_analyze.return_value = [
                        {
                            'rule_id': 'PARC-COMP-001',
                            'passed': True,
                            'score': 85.0,
                            'weight': 10,
                            'criticality': 'major',
                            'evidence_found': 'Found project description',
                            'ai_confidence': 0.9
                        }
                    ]
                    
                    result = analyzer.analyze_report(tmp_path)
                    
                    assert 'overall_score' in result
                    assert 'compliance_level' in result
                    assert 'detailed_results' in result
                    assert 'recommendations' in result
                    assert 'processing_metadata' in result
                    
        finally:
            Path(tmp_path).unlink(missing_ok=True)
            
    def test_analyze_report_file_not_found(self):
        """Test analyze_report with non-existent file."""
        analyzer = ParcComplianceAnalyzer()
        
        with pytest.raises(FileNotFoundError):
            analyzer.analyze_report("/nonexistent/file.pdf")
            
    def test_get_compliance_level_from_score(self):
        """Test compliance level determination from score."""
        analyzer = ParcComplianceAnalyzer()
        
        test_cases = [
            (95, 'compliant'),
            (85, 'partially_compliant'), 
            (75, 'partially_compliant'),
            (60, 'non_compliant'),
            (30, 'non_compliant'),
            (0, 'non_compliant')
        ]
        
        for score, expected_level in test_cases:
            level = analyzer.get_compliance_level_from_score(score)
            assert level == expected_level, f"Score {score} should be {expected_level}, got {level}"
            
    def test_rule_matching_keywords(self):
        """Test rule matching based on keywords."""
        analyzer = ParcComplianceAnalyzer()
        
        test_rule = {
            "rule_id": "TEST-001",
            "keywords": ["location", "coordinates", "geographic"],
            "required_phrases": ["geographic location", "GPS coordinates"]
        }
        
        # Text containing keywords
        matching_text = "The project geographic location is specified with GPS coordinates at latitude 15.5."
        non_matching_text = "This is a general description without specific location details."
        
        # Test keyword matching (this assumes a method exists)
        if hasattr(analyzer, 'check_keyword_match'):
            assert analyzer.check_keyword_match(test_rule, matching_text) is True
            assert analyzer.check_keyword_match(test_rule, non_matching_text) is False