"""
Tests for PARC Compliance Analyzer - Production Ready (No Mocks).
Tests use real temporary PDF files.
"""
import pytest
import os
import tempfile
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from app.compliance.analyzer import ParcComplianceAnalyzer
from app.config import Config


def create_test_pdf(text_content: str) -> str:
    """
    Create a temporary PDF file with the given text content.
    Returns the path to the created PDF.
    """
    # Create a temporary file
    fd, path = tempfile.mkstemp(suffix='.pdf')
    os.close(fd)
    
    # Create PDF with text content
    c = canvas.Canvas(path, pagesize=letter)
    width, height = letter
    
    # Split text into lines and add to PDF
    y_position = height - 50
    for line in text_content.split('\n'):
        if y_position < 50:  # New page if needed
            c.showPage()
            y_position = height - 50
        c.drawString(50, y_position, line[:80])  # Limit line length
        y_position -= 20
    
    c.save()
    return path


@pytest.fixture
def cleanup_pdfs():
    """Fixture to clean up temporary PDF files after tests."""
    pdf_files = []
    yield pdf_files
    # Cleanup after test
    for pdf_file in pdf_files:
        if os.path.exists(pdf_file):
            try:
                os.remove(pdf_file)
            except Exception:
                pass  # Ignore cleanup errors


class TestParcComplianceAnalyzer:
    """Test PARC compliance analyzer initialization and configuration."""
    
    def test_analyzer_initialization_default(self):
        """Test analyzer initialization with default settings."""
        analyzer = ParcComplianceAnalyzer(parc_version="2023")
        
        assert analyzer.parc_version == "2023"
        assert len(analyzer.rules) > 0
    
    def test_analyzer_initialization_custom_version(self):
        """Test analyzer initialization with custom PARC version."""
        if os.path.exists("parc_rules/2023"):
            analyzer = ParcComplianceAnalyzer(parc_version="2023")
            assert analyzer.parc_version == "2023"
    
    def test_analyzer_initialization_with_config(self):
        """Test analyzer initialization with custom configuration."""
        config = Config()
        analyzer = ParcComplianceAnalyzer(parc_version="2023", config=config)
        
        assert analyzer.config is not None
        assert analyzer.parc_version == "2023"
    
    def test_analyzer_loads_rules(self):
        """Test that analyzer loads PARC rules successfully."""
        analyzer = ParcComplianceAnalyzer(parc_version="2023")
        
        # Should have loaded some rules
        assert len(analyzer.rules) > 0
        
        # Rules should have required structure
        for rule in analyzer.rules:
            assert 'id' in rule
            # Rules have 'requirement_text' not 'description' or 'title'
            assert 'requirement_text' in rule or 'description' in rule or 'title' in rule
    
    def test_analyzer_initialization_invalid_version(self):
        """Test analyzer handles invalid PARC version gracefully."""
        with pytest.raises(FileNotFoundError):
            analyzer = ParcComplianceAnalyzer(parc_version="9999")


class TestAnalyzeReportMethod:
    """Test the main analyze_report method with real PDFs."""
    
    def test_analyze_simple_pdf(self, cleanup_pdfs):
        """Test analyzing a simple PDF document."""
        analyzer = ParcComplianceAnalyzer(parc_version="2023")
        
        # Create a test PDF
        text = "This is a test mining compliance document for PARC analysis."
        pdf_path = create_test_pdf(text)
        cleanup_pdfs.append(pdf_path)
        
        result = analyzer.analyze_report(pdf_path)
        
        # Verify result structure
        assert isinstance(result, dict)
        assert 'overall_score' in result
        assert 'compliance_level' in result
        assert 'rule_results' in result
        assert isinstance(result['rule_results'], list)
    
    def test_analyze_report_returns_required_fields(self, cleanup_pdfs):
        """Test that analysis result contains all required fields."""
        analyzer = ParcComplianceAnalyzer(parc_version="2023")
        
        text = "Mining operation compliance document.\nEnvironmental impact assessment included."
        pdf_path = create_test_pdf(text)
        cleanup_pdfs.append(pdf_path)
        
        result = analyzer.analyze_report(pdf_path)
        
        # Check for required top-level fields
        required_fields = [
            'overall_score',
            'compliance_level',
            'total_rules_checked',
            'rules_passed',
            'rules_failed',
            'rule_results'
        ]
        
        for field in required_fields:
            assert field in result, f"Missing required field: {field}"
    
    def test_analyze_report_with_nonexistent_file(self):
        """Test handling of nonexistent file."""
        analyzer = ParcComplianceAnalyzer(parc_version="2023")
        
        with pytest.raises(FileNotFoundError):
            analyzer.analyze_report("/nonexistent/path/to/file.pdf")


class TestComplianceScoring:
    """Test compliance scoring calculations."""
    
    def test_compliance_score_range(self, cleanup_pdfs):
        """Test that compliance scores are within valid range."""
        analyzer = ParcComplianceAnalyzer(parc_version="2023")
        
        text = "Test mining project documentation with environmental considerations."
        pdf_path = create_test_pdf(text)
        cleanup_pdfs.append(pdf_path)
        
        result = analyzer.analyze_report(pdf_path)
        
        # Score should be between 0 and 100
        assert 0 <= result['overall_score'] <= 100
    
    def test_compliance_level_determination(self, cleanup_pdfs):
        """Test that compliance level is properly determined."""
        analyzer = ParcComplianceAnalyzer(parc_version="2023")
        
        text = "Comprehensive mining compliance documentation."
        pdf_path = create_test_pdf(text)
        cleanup_pdfs.append(pdf_path)
        
        result = analyzer.analyze_report(pdf_path)
        
        # Should have a valid compliance level
        valid_levels = ['compliant', 'partially_compliant', 'non_compliant', 'requires_review']
        assert result['compliance_level'] in valid_levels
    
    def test_rule_results_structure(self, cleanup_pdfs):
        """Test that individual rule results have correct structure."""
        analyzer = ParcComplianceAnalyzer(parc_version="2023")
        
        text = "Mining operations environmental assessment and safety protocols."
        pdf_path = create_test_pdf(text)
        cleanup_pdfs.append(pdf_path)
        
        result = analyzer.analyze_report(pdf_path)
        
        # Check that rule results are properly structured
        for rule_result in result['rule_results']:
            assert 'rule_id' in rule_result
            assert 'passed' in rule_result
            assert 'score' in rule_result
            assert isinstance(rule_result['passed'], bool)
            assert isinstance(rule_result['score'], (int, float))


class TestRuleLoading:
    """Test PARC rules loading functionality."""
    
    def test_load_parc_rules_success(self):
        """Test successful loading of PARC rules."""
        analyzer = ParcComplianceAnalyzer(parc_version="2023")
        
        # Should have loaded rules
        assert len(analyzer.rules) > 0
    
    def test_rules_have_required_fields(self):
        """Test that loaded rules have required fields."""
        analyzer = ParcComplianceAnalyzer(parc_version="2023")
        
        for rule in analyzer.rules:
            # Each rule should have at minimum an ID
            assert 'id' in rule or 'rule_id' in rule
    
    def test_load_parc_rules_directory_not_found(self):
        """Test handling of missing rules directory."""
        with pytest.raises(FileNotFoundError):
            analyzer = ParcComplianceAnalyzer(parc_version="nonexistent_version")


class TestAnalyzerIntegration:
    """Integration tests for the analyzer."""
    
    def test_end_to_end_analysis_workflow(self, cleanup_pdfs):
        """Test complete analysis workflow from PDF to results."""
        analyzer = ParcComplianceAnalyzer(parc_version="2023")
        
        # Sample mining project document text
        sample_text = """
Mining Project Compliance Report

Environmental Impact Assessment:
- Water quality monitoring established
- Air quality standards being met
- Waste management procedures in place

Safety Protocols:
- Emergency response procedures documented
- Safety training completed for all personnel
- Equipment maintenance schedules established

Community Engagement:
- Regular community meetings held
- Grievance mechanism in place
- Local employment prioritized

Competent Person Statement:
Dr. Jane Smith, MSc Geology, 15 years experience
Member of Professional Mining Association
Responsible for resource estimation and technical review
        """
        
        pdf_path = create_test_pdf(sample_text)
        cleanup_pdfs.append(pdf_path)
        
        result = analyzer.analyze_report(pdf_path)
        
        # Verify complete result structure
        assert 'overall_score' in result
        assert 'compliance_level' in result
        assert 'rule_results' in result
        assert 'recommendations' in result
        
        # Should have checked multiple rules
        assert len(result['rule_results']) > 0
    
    def test_analysis_consistency(self, cleanup_pdfs):
        """Test that analyzer produces consistent results."""
        analyzer = ParcComplianceAnalyzer(parc_version="2023")
        
        text = "Test document for consistency check."
        pdf_path = create_test_pdf(text)
        cleanup_pdfs.append(pdf_path)
        
        # Run analysis twice
        result1 = analyzer.analyze_report(pdf_path)
        result2 = analyzer.analyze_report(pdf_path)
        
        # Results should be consistent
        assert result1['overall_score'] == result2['overall_score']
        assert result1['compliance_level'] == result2['compliance_level']
        assert len(result1['rule_results']) == len(result2['rule_results'])


class TestAnalyzerWithAI:
    """Test analyzer with AI service integration."""
    
    def test_analyzer_initialization_with_ai_enabled(self):
        """Test analyzer initialization with AI enabled."""
        config = Config()
        config.GEMINI_API_KEY = "test-api-key"
        
        analyzer = ParcComplianceAnalyzer(parc_version="2023", config=config, use_ai=True)
        
        assert analyzer.parc_version == "2023"
        assert analyzer.config == config
        assert analyzer.use_ai is True
    
    def test_analyzer_works_without_ai(self, cleanup_pdfs):
        """Test that analyzer works without AI service."""
        analyzer = ParcComplianceAnalyzer(parc_version="2023", use_ai=False)
        
        text = "Test mining document."
        pdf_path = create_test_pdf(text)
        cleanup_pdfs.append(pdf_path)
        
        result = analyzer.analyze_report(pdf_path)
        
        # Should still produce valid results
        assert isinstance(result, dict)
        assert 'overall_score' in result


class TestRecommendations:
    """Test recommendation generation."""
    
    def test_recommendations_are_generated(self, cleanup_pdfs):
        """Test that recommendations are included in results."""
        analyzer = ParcComplianceAnalyzer(parc_version="2023")
        
        text = "Mining project with limited documentation."
        pdf_path = create_test_pdf(text)
        cleanup_pdfs.append(pdf_path)
        
        result = analyzer.analyze_report(pdf_path)
        
        # Should include recommendations
        assert 'recommendations' in result
        assert isinstance(result['recommendations'], list)
    
    def test_recommendations_for_low_score(self, cleanup_pdfs):
        """Test that recommendations are provided for low compliance scores."""
        analyzer = ParcComplianceAnalyzer(parc_version="2023")
        
        # Minimal text likely to have low score
        text = "Mining."
        pdf_path = create_test_pdf(text)
        cleanup_pdfs.append(pdf_path)
        
        result = analyzer.analyze_report(pdf_path)
        
        # Should have recommendations if score is low
        if result['overall_score'] < 50:
            assert len(result['recommendations']) > 0
