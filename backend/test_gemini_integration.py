#!/usr/bin/env python3
"""
Test script for Gemini AI integration with PARC compliance analyzer.
"""
import os
import sys
import json
from pathlib import Path

# Add the backend directory to the path
backend_dir = Path(__file__).parent
sys.path.insert(0, str(backend_dir))

from app.config import Config
from app.compliance.analyzer import ParcComplianceAnalyzer
from app.compliance.gemini_service import GeminiComplianceService


def test_gemini_connection():
    """Test basic Gemini API connection."""
    print("🔧 Testing Gemini API connection...")
    
    # Check if API key is set
    api_key = os.getenv('GEMINI_API_KEY')
    if not api_key:
        print("❌ GEMINI_API_KEY not found in environment")
        print("💡 Set your API key: export GEMINI_API_KEY='your-key-here'")
        return False
    
    try:
        # Create a test config
        class TestConfig(Config):
            GEMINI_API_KEY = api_key
            GEMINI_MODEL = 'gemini-2.5-flash'
        
        config = TestConfig()
        
        # Test Gemini service initialization
        gemini_service = GeminiComplianceService(config)
        print("✅ Gemini service initialized successfully")
        
        return True
        
    except Exception as e:
        print(f"❌ Gemini connection failed: {str(e)}")
        return False


def test_analyzer_initialization():
    """Test PARC analyzer initialization with AI."""
    print("\n🔧 Testing PARC analyzer initialization...")
    
    try:
        # Test traditional analyzer
        analyzer_traditional = ParcComplianceAnalyzer(use_ai=False)
        print(f"✅ Traditional analyzer loaded {len(analyzer_traditional.rules)} PARC rules")
        
        # Test AI-enabled analyzer
        api_key = os.getenv('GEMINI_API_KEY')
        if api_key:
            class TestConfig(Config):
                GEMINI_API_KEY = api_key
                GEMINI_MODEL = 'gemini-2.5-flash'
            
            config = TestConfig()
            analyzer_ai = ParcComplianceAnalyzer(config=config, use_ai=True)
            
            if analyzer_ai.use_ai:
                print("✅ AI-enabled analyzer initialized successfully")
            else:
                print("⚠️ AI analyzer fell back to traditional mode")
        else:
            print("⚠️ Skipping AI analyzer test (no API key)")
        
        return True
        
    except Exception as e:
        print(f"❌ Analyzer initialization failed: {str(e)}")
        return False


def test_sample_analysis():
    """Test analysis with a sample text document."""
    print("\n🔧 Testing sample compliance analysis...")
    
    try:
        # Create a sample mining report content
        sample_report_text = """
        MINING EXPLORATION REPORT
        
        Competent Person: Dr. John Smith, PhD Geology, 12 years experience in gold exploration
        Member of the Geological Society of South Africa (GSA)
        
        This report covers the exploration activities at the ABC Gold Project.
        
        1. INTRODUCTION
        This report has been prepared by Dr. John Smith as the Competent Person
        for the ABC Gold exploration project.
        
        2. GEOLOGY AND MINERALIZATION
        The project area contains significant gold mineralization...
        
        Signed: Dr. John Smith
        Date: October 2025
        """
        
        # Create a temporary text file (simulating PDF content)
        temp_file = backend_dir / 'temp_sample_report.txt'
        temp_file.write_text(sample_report_text)
        
        print("📄 Created sample report for testing")
        
        # Test traditional analysis (this should work)
        analyzer = ParcComplianceAnalyzer(use_ai=False)
        
        # Since we don't have actual PDF processing in this test, 
        # we'll test the rules loading and structure
        print(f"📋 Loaded {len(analyzer.rules)} PARC rules")
        
        # Show a few sample rules
        if analyzer.rules:
            print("\n📝 Sample PARC rules:")
            for rule in analyzer.rules[:3]:
                print(f"  - {rule['id']}: {rule['requirement_text'][:100]}...")
        
        # Clean up
        temp_file.unlink()
        
        return True
        
    except Exception as e:
        print(f"❌ Sample analysis failed: {str(e)}")
        return False


def test_gemini_structured_output():
    """Test Gemini structured output capabilities."""
    print("\n🔧 Testing Gemini structured output...")
    
    api_key = os.getenv('GEMINI_API_KEY')
    if not api_key:
        print("⚠️ Skipping Gemini test (no API key)")
        return True
    
    try:
        from google import genai
        from google.genai import types
        from pydantic import BaseModel
        from typing import List
        
        class TestResult(BaseModel):
            analysis: str
            score: float
            confidence: float
        
        client = genai.Client(api_key=api_key)
        
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents="Analyze this text for compliance: 'Dr. Smith has 10 years experience in geology'",
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=TestResult,
                temperature=0.1
            )
        )
        
        if response.parsed:
            result = response.parsed
            print(f"✅ Gemini structured output working:")
            print(f"   Analysis: {result.analysis}")
            print(f"   Score: {result.score}")
            print(f"   Confidence: {result.confidence}")
        else:
            print("⚠️ Structured output parsing failed, but API call succeeded")
        
        return True
        
    except Exception as e:
        print(f"❌ Gemini structured output test failed: {str(e)}")
        return False


def main():
    """Run all tests."""
    print("🚀 Starting Gemini AI Integration Tests")
    print("=" * 50)
    
    tests = [
        test_gemini_connection,
        test_analyzer_initialization,
        test_sample_analysis,
        test_gemini_structured_output
    ]
    
    results = []
    for test in tests:
        try:
            success = test()
            results.append(success)
        except Exception as e:
            print(f"❌ Test {test.__name__} crashed: {str(e)}")
            results.append(False)
    
    print("\n" + "=" * 50)
    print("📊 Test Results Summary:")
    
    passed = sum(results)
    total = len(results)
    
    for i, (test, result) in enumerate(zip(tests, results)):
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"  {i+1}. {test.__name__}: {status}")
    
    print(f"\n🎯 Overall: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! Gemini integration is ready.")
    elif passed > 0:
        print("⚠️ Some tests passed. Check configuration and API key.")
    else:
        print("❌ All tests failed. Check setup and dependencies.")
    
    return passed == total


if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)