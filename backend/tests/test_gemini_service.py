"""
Comprehensive unit tests for Gemini AI service integration.
"""
import pytest
import json
from unittest.mock import Mock, patch, MagicMock
import requests
from requests.exceptions import ConnectionError, Timeout, HTTPError

from app.compliance.gemini_service import GeminiComplianceService
from app.config import Config


@pytest.mark.unit
class TestGeminiComplianceServiceInit:
    """Test cases for Gemini service initialization."""
    
    def test_gemini_service_initialization_valid_key(self):
        """Test Gemini service initialization with valid API key."""
        config = Config()
        config.GEMINI_API_KEY = "valid-test-api-key"
        
        service = GeminiComplianceService(config)
        
        assert service.config == config
        assert service.api_key == "valid-test-api-key"
        assert service.base_url == "https://generativelanguage.googleapis.com"
        assert service.model_name == "gemini-2.5-flash"
        assert service.max_retries == 3
        assert service.timeout == 30
        
    def test_gemini_service_initialization_missing_key(self):
        """Test Gemini service initialization with missing API key."""
        config = Config()
        config.GEMINI_API_KEY = None
        
        with pytest.raises(ValueError, match="Gemini API key not configured"):
            GeminiComplianceService(config)
            
    def test_gemini_service_initialization_empty_key(self):
        """Test Gemini service initialization with empty API key."""
        config = Config()
        config.GEMINI_API_KEY = ""
        
        with pytest.raises(ValueError, match="Gemini API key not configured"):
            GeminiComplianceService(config)
            
    def test_gemini_service_custom_parameters(self):
        """Test Gemini service initialization with custom parameters."""
        config = Config()
        config.GEMINI_API_KEY = "test-key"
        
        service = GeminiComplianceService(
            config, 
            model_name="gemini-pro", 
            max_retries=5, 
            timeout=60
        )
        
        assert service.model_name == "gemini-pro"
        assert service.max_retries == 5
        assert service.timeout == 60


@pytest.mark.unit
class TestAnalyzeComplianceMethod:
    """Test cases for the analyze_compliance method."""
    
    @pytest.fixture
    def mock_service(self):
        """Create Gemini service with mocked configuration."""
        config = Config()
        config.GEMINI_API_KEY = "test-api-key"
        return GeminiComplianceService(config)
        
    def create_mock_response(self, status_code=200, json_data=None, raise_for_status=None):
        """Create a mock HTTP response."""
        mock_response = Mock()
        mock_response.status_code = status_code
        mock_response.json.return_value = json_data or {}
        
        if raise_for_status:
            mock_response.raise_for_status.side_effect = raise_for_status
        else:
            mock_response.raise_for_status.return_value = None
            
        return mock_response
        
    def test_analyze_compliance_success(self, mock_service):
        """Test successful compliance analysis."""
        requirement_text = "Report must contain competent person information"
        document_text = "Competent Person: Dr. John Smith, Professional Geologist"
        
        # Mock successful API response
        mock_api_response = {
            "candidates": [{
                "content": {
                    "parts": [{
                        "text": json.dumps({
                            "compliance_status": "compliant",
                            "confidence_score": 0.95,
                            "evidence_found": "Dr. John Smith identified as competent person",
                            "detailed_analysis": "Document clearly states competent person credentials",
                            "suggested_improvements": []
                        })
                    }]
                }
            }]
        }
        
        mock_response = self.create_mock_response(200, mock_api_response)
        
        with patch('requests.post', return_value=mock_response) as mock_post:
            result = mock_service.analyze_compliance(requirement_text, document_text)
            
            # Verify API call
            assert mock_post.called
            call_args = mock_post.call_args
            assert "generateContent" in call_args[0][0]  # URL contains generateContent
            
            # Verify result structure
            assert isinstance(result, dict)
            assert result["compliance_status"] == "compliant"
            assert result["confidence_score"] == 0.95
            assert "Dr. John Smith" in result["evidence_found"]
            
    def test_analyze_compliance_non_compliant(self, mock_service):
        """Test analysis returning non-compliant result."""
        requirement_text = "Report must contain competent person information"
        document_text = "This document contains geological data but no competent person info"
        
        mock_api_response = {
            "candidates": [{
                "content": {
                    "parts": [{
                        "text": json.dumps({
                            "compliance_status": "non_compliant", 
                            "confidence_score": 0.88,
                            "evidence_found": None,
                            "detailed_analysis": "No competent person information found",
                            "suggested_improvements": ["Add competent person name and credentials"]
                        })
                    }]
                }
            }]
        }
        
        mock_response = self.create_mock_response(200, mock_api_response)
        
        with patch('requests.post', return_value=mock_response):
            result = mock_service.analyze_compliance(requirement_text, document_text)
            
            assert result["compliance_status"] == "non_compliant"
            assert result["confidence_score"] == 0.88
            assert result["evidence_found"] is None
            assert len(result["suggested_improvements"]) > 0
            
    def test_analyze_compliance_partial_compliance(self, mock_service):
        """Test analysis returning partial compliance."""
        requirement_text = "Competent person must have minimum 5 years experience"
        document_text = "Competent Person: John Smith, 3 years experience in geology"
        
        mock_api_response = {
            "candidates": [{
                "content": {
                    "parts": [{
                        "text": json.dumps({
                            "compliance_status": "partially_compliant",
                            "confidence_score": 0.72,
                            "evidence_found": "John Smith with 3 years experience mentioned",
                            "detailed_analysis": "Competent person identified but insufficient experience",
                            "suggested_improvements": ["Verify competent person has minimum 5 years experience"]
                        })
                    }]
                }
            }]
        }
        
        mock_response = self.create_mock_response(200, mock_api_response)
        
        with patch('requests.post', return_value=mock_response):
            result = mock_service.analyze_compliance(requirement_text, document_text)
            
            assert result["compliance_status"] == "partially_compliant"
            assert result["confidence_score"] == 0.72
            assert "3 years" in result["evidence_found"]
            
    def test_analyze_compliance_api_error_500(self, mock_service):
        """Test handling of API server error."""
        mock_response = self.create_mock_response(
            500, 
            {"error": {"message": "Internal server error"}},
            raise_for_status=HTTPError("500 Server Error")
        )
        
        with patch('requests.post', return_value=mock_response):
            with pytest.raises(Exception, match="Gemini API error"):
                mock_service.analyze_compliance("test requirement", "test text")
                
    def test_analyze_compliance_api_error_401(self, mock_service):
        """Test handling of API authentication error."""
        mock_response = self.create_mock_response(
            401,
            {"error": {"message": "Invalid API key"}},
            raise_for_status=HTTPError("401 Unauthorized")
        )
        
        with patch('requests.post', return_value=mock_response):
            with pytest.raises(Exception, match="Gemini API error"):
                mock_service.analyze_compliance("test requirement", "test text")
                
    def test_analyze_compliance_connection_error(self, mock_service):
        """Test handling of network connection error."""
        with patch('requests.post', side_effect=ConnectionError("Network unreachable")):
            with pytest.raises(Exception, match="Network error"):
                mock_service.analyze_compliance("test requirement", "test text")
                
    def test_analyze_compliance_timeout_error(self, mock_service):
        """Test handling of request timeout."""
        with patch('requests.post', side_effect=Timeout("Request timeout")):
            with pytest.raises(Exception, match="Request timeout"):
                mock_service.analyze_compliance("test requirement", "test text")
                
    def test_analyze_compliance_invalid_json_response(self, mock_service):
        """Test handling of invalid JSON in API response."""
        mock_api_response = {
            "candidates": [{
                "content": {
                    "parts": [{
                        "text": "Invalid JSON content: { not valid json"
                    }]
                }
            }]
        }
        
        mock_response = self.create_mock_response(200, mock_api_response)
        
        with patch('requests.post', return_value=mock_response):
            with pytest.raises(Exception, match="Invalid response format"):
                mock_service.analyze_compliance("test requirement", "test text")
                
    def test_analyze_compliance_empty_response(self, mock_service):
        """Test handling of empty API response."""
        mock_api_response = {
            "candidates": []
        }
        
        mock_response = self.create_mock_response(200, mock_api_response)
        
        with patch('requests.post', return_value=mock_response):
            with pytest.raises(Exception, match="Empty response"):
                mock_service.analyze_compliance("test requirement", "test text")
                
    def test_analyze_compliance_malformed_response_structure(self, mock_service):
        """Test handling of malformed API response structure."""
        mock_api_response = {
            "unknown_field": "unknown_value"
        }
        
        mock_response = self.create_mock_response(200, mock_api_response)
        
        with patch('requests.post', return_value=mock_response):
            with pytest.raises(Exception, match="Invalid response format"):
                mock_service.analyze_compliance("test requirement", "test text")


@pytest.mark.unit
class TestRetryMechanism:
    """Test cases for API retry mechanism."""
    
    @pytest.fixture
    def mock_service(self):
        """Create service with custom retry settings."""
        config = Config()
        config.GEMINI_API_KEY = "test-key"
        return GeminiComplianceService(config, max_retries=3, timeout=10)
        
    def test_retry_on_server_error(self, mock_service):
        """Test retry mechanism on server errors."""
        # First two calls fail, third succeeds
        mock_responses = [
            self.create_mock_response(500, raise_for_status=HTTPError("500 Server Error")),
            self.create_mock_response(500, raise_for_status=HTTPError("500 Server Error")),
            self.create_mock_response(200, {
                "candidates": [{
                    "content": {
                        "parts": [{
                            "text": json.dumps({
                                "compliance_status": "compliant",
                                "confidence_score": 0.9
                            })
                        }]
                    }
                }]
            })
        ]
        
        with patch('requests.post', side_effect=mock_responses) as mock_post:
            result = mock_service.analyze_compliance("test", "test")
            
            # Should have made 3 calls (2 retries + 1 success)
            assert mock_post.call_count == 3
            assert result["compliance_status"] == "compliant"
            
    def test_retry_exhaustion(self, mock_service):
        """Test behavior when all retries are exhausted."""
        # All calls fail
        error_response = self.create_mock_response(
            500, 
            raise_for_status=HTTPError("500 Server Error")
        )
        
        with patch('requests.post', return_value=error_response) as mock_post:
            with pytest.raises(Exception, match="Gemini API error"):
                mock_service.analyze_compliance("test", "test")
                
            # Should have made max_retries + 1 calls
            assert mock_post.call_count == mock_service.max_retries + 1
            
    def test_no_retry_on_client_error(self, mock_service):
        """Test that client errors (4xx) are not retried."""
        error_response = self.create_mock_response(
            400,
            raise_for_status=HTTPError("400 Bad Request")
        )
        
        with patch('requests.post', return_value=error_response) as mock_post:
            with pytest.raises(Exception, match="Gemini API error"):
                mock_service.analyze_compliance("test", "test")
                
            # Should have made only 1 call (no retries for 4xx errors)
            assert mock_post.call_count == 1
            
    def create_mock_response(self, status_code=200, json_data=None, raise_for_status=None):
        """Create a mock HTTP response."""
        mock_response = Mock()
        mock_response.status_code = status_code
        mock_response.json.return_value = json_data or {}
        
        if raise_for_status:
            mock_response.raise_for_status.side_effect = raise_for_status
        else:
            mock_response.raise_for_status.return_value = None
            
        return mock_response


@pytest.mark.unit
class TestRequestConstruction:
    """Test cases for API request construction."""
    
    @pytest.fixture
    def mock_service(self):
        """Create service for request testing."""
        config = Config()
        config.GEMINI_API_KEY = "test-api-key"
        return GeminiComplianceService(config)
        
    def test_request_url_construction(self, mock_service):
        """Test API URL construction."""
        expected_url = f"{mock_service.base_url}/v1beta/models/{mock_service.model_name}:generateContent"
        
        with patch('requests.post', return_value=Mock()) as mock_post:
            try:
                mock_service.analyze_compliance("test", "test")
            except:
                pass  # We only care about the URL construction
                
            call_args = mock_post.call_args
            actual_url = call_args[0][0]
            assert actual_url == expected_url
            
    def test_request_headers_construction(self, mock_service):
        """Test API request headers."""
        with patch('requests.post', return_value=Mock()) as mock_post:
            try:
                mock_service.analyze_compliance("test", "test")
            except:
                pass
                
            call_args = mock_post.call_args
            headers = call_args[1]['headers']
            
            assert headers['Content-Type'] == 'application/json'
            assert f"key={mock_service.api_key}" in headers.get('Authorization', '')
            
    def test_request_payload_structure(self, mock_service):
        """Test API request payload structure."""
        requirement_text = "Test requirement"
        document_text = "Test document content"
        
        with patch('requests.post', return_value=Mock()) as mock_post:
            try:
                mock_service.analyze_compliance(requirement_text, document_text)
            except:
                pass
                
            call_args = mock_post.call_args
            payload = json.loads(call_args[1]['data'])
            
            # Verify payload structure
            assert 'contents' in payload
            assert len(payload['contents']) > 0
            
            # Verify prompt contains our inputs
            prompt_text = payload['contents'][0]['parts'][0]['text']
            assert requirement_text in prompt_text
            assert document_text in prompt_text
            
    def test_request_timeout_setting(self, mock_service):
        """Test request timeout configuration."""
        with patch('requests.post', return_value=Mock()) as mock_post:
            try:
                mock_service.analyze_compliance("test", "test")
            except:
                pass
                
            call_args = mock_post.call_args
            timeout = call_args[1].get('timeout')
            assert timeout == mock_service.timeout


@pytest.mark.unit
class TestPromptConstruction:
    """Test cases for AI prompt construction."""
    
    @pytest.fixture 
    def mock_service(self):
        """Create service for prompt testing."""
        config = Config()
        config.GEMINI_API_KEY = "test-key"
        return GeminiComplianceService(config)
        
    def test_prompt_includes_requirement(self, mock_service):
        """Test that prompt includes requirement text."""
        requirement = "Document must contain competent person information"
        document = "Sample document text"
        
        prompt = mock_service._construct_prompt(requirement, document)
        
        assert requirement in prompt
        assert "competent person information" in prompt.lower()
        
    def test_prompt_includes_document(self, mock_service):
        """Test that prompt includes document text."""
        requirement = "Test requirement"
        document = "This is the document content to analyze"
        
        prompt = mock_service._construct_prompt(requirement, document)
        
        assert document in prompt
        assert "document content to analyze" in prompt
        
    def test_prompt_includes_instructions(self, mock_service):
        """Test that prompt includes analysis instructions."""
        prompt = mock_service._construct_prompt("test req", "test doc")
        
        # Should include key analysis instructions
        assert "analyze" in prompt.lower()
        assert "compliance" in prompt.lower()
        assert "json" in prompt.lower()
        
    def test_prompt_format_consistency(self, mock_service):
        """Test prompt format consistency."""
        prompt1 = mock_service._construct_prompt("req1", "doc1")
        prompt2 = mock_service._construct_prompt("req2", "doc2")
        
        # Both prompts should have similar structure
        prompt1_structure = [line.strip() for line in prompt1.split('\n') if line.strip()]
        prompt2_structure = [line.strip() for line in prompt2.split('\n') if line.strip()]
        
        # Should have same number of structural elements
        assert len(prompt1_structure) == len(prompt2_structure)
        
    def test_prompt_handles_special_characters(self, mock_service):
        """Test prompt handling of special characters."""
        requirement = 'Test "quoted" requirement with <brackets> and &symbols'
        document = 'Document with special chars: ñ, é, ü, and symbols: @#$%'
        
        prompt = mock_service._construct_prompt(requirement, document)
        
        # Should include all content without breaking
        assert requirement in prompt
        assert document in prompt
        assert len(prompt) > 0


@pytest.mark.unit
class TestServiceIntegration:
    """Integration tests for Gemini service components."""
    
    def test_end_to_end_success_flow(self):
        """Test complete success flow from initialization to analysis."""
        config = Config()
        config.GEMINI_API_KEY = "test-api-key"
        
        # Mock successful API response
        mock_api_response = {
            "candidates": [{
                "content": {
                    "parts": [{
                        "text": json.dumps({
                            "compliance_status": "compliant",
                            "confidence_score": 0.92,
                            "evidence_found": "Requirement satisfied",
                            "detailed_analysis": "Complete analysis",
                            "suggested_improvements": []
                        })
                    }]
                }
            }]
        }
        
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_api_response
        mock_response.raise_for_status.return_value = None
        
        with patch('requests.post', return_value=mock_response):
            service = GeminiComplianceService(config)
            result = service.analyze_compliance(
                "Test requirement text",
                "Test document content"
            )
            
            # Verify complete result
            assert result["compliance_status"] == "compliant"
            assert result["confidence_score"] == 0.92
            assert result["evidence_found"] == "Requirement satisfied"
            assert isinstance(result["suggested_improvements"], list)
            
    def test_error_handling_chain(self):
        """Test error handling through the complete chain."""
        config = Config()
        config.GEMINI_API_KEY = "test-api-key"
        
        service = GeminiComplianceService(config, max_retries=2)
        
        # Test various error scenarios
        error_scenarios = [
            (ConnectionError("Network error"), "Network error"),
            (Timeout("Timeout error"), "Request timeout"),
            (HTTPError("API error"), "Gemini API error")
        ]
        
        for error, expected_message in error_scenarios:
            with patch('requests.post', side_effect=error):
                with pytest.raises(Exception, match=expected_message):
                    service.analyze_compliance("test", "test")
                    
    def test_service_state_consistency(self):
        """Test that service maintains consistent state across calls."""
        config = Config()
        config.GEMINI_API_KEY = "test-key"
        
        service = GeminiComplianceService(config)
        
        original_api_key = service.api_key
        original_model = service.model_name
        original_retries = service.max_retries
        
        # Mock successful response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "candidates": [{
                "content": {
                    "parts": [{
                        "text": json.dumps({"compliance_status": "compliant", "confidence_score": 0.9})
                    }]
                }
            }]
        }
        mock_response.raise_for_status.return_value = None
        
        with patch('requests.post', return_value=mock_response):
            # Make multiple calls
            service.analyze_compliance("req1", "doc1")
            service.analyze_compliance("req2", "doc2")
            
            # State should remain consistent
            assert service.api_key == original_api_key
            assert service.model_name == original_model
            assert service.max_retries == original_retries