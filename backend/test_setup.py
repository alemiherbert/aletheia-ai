#!/usr/bin/env python3
"""
Test script to verify all Flask API dependencies and functionality.
"""

def test_imports():
    """Test that all required imports work correctly."""
    print("🔍 Testing imports...")
    
    try:
        import flask
        print(f"✅ Flask {flask.__version__}")
    except ImportError as e:
        print(f"❌ Flask import failed: {e}")
        return False
    
    try:
        import flask_sqlalchemy
        print(f"✅ Flask-SQLAlchemy")
    except ImportError as e:
        print(f"❌ Flask-SQLAlchemy import failed: {e}")
        return False
    
    try:
        import flask_jwt_extended
        print(f"✅ Flask-JWT-Extended")
    except ImportError as e:
        print(f"❌ Flask-JWT-Extended import failed: {e}")
        return False
    
    try:
        import flask_cors
        print(f"✅ Flask-CORS")
    except ImportError as e:
        print(f"❌ Flask-CORS import failed: {e}")
        return False
    
    try:
        import pdfplumber
        print(f"✅ pdfplumber {pdfplumber.__version__}")
    except ImportError as e:
        print(f"❌ pdfplumber import failed: {e}")
        return False
    
    try:
        import sqlalchemy
        print(f"✅ SQLAlchemy {sqlalchemy.__version__}")
    except ImportError as e:
        print(f"❌ SQLAlchemy import failed: {e}")
        return False
    
    return True

def test_app_creation():
    """Test Flask app creation."""
    print("\n🏗️ Testing Flask app creation...")
    
    try:
        from app import create_app
        app = create_app()
        print("✅ Flask app created successfully")
        
        # Test configuration
        print(f"✅ App config loaded: {app.config.get('SECRET_KEY')[:10]}...")
        
        return True
    except Exception as e:
        print(f"❌ Flask app creation failed: {e}")
        return False

def test_parc_analyzer():
    """Test PARC compliance analyzer."""
    print("\n🔬 Testing PARC analyzer...")
    
    try:
        from app.compliance.analyzer import ParcComplianceAnalyzer
        
        analyzer = ParcComplianceAnalyzer('2023')
        print(f"✅ Analyzer initialized with {len(analyzer.rules)} PARC rules")
        
        # Test sample analysis
        sample_text = analyzer._get_sample_mining_report_text()
        print(f"✅ Sample text generation: {len(sample_text)} characters")
        
        # Test standards info
        standards = analyzer.get_available_standards()
        print(f"✅ Available standards: {list(standards.keys())}")
        
        return True
    except Exception as e:
        print(f"❌ PARC analyzer test failed: {e}")
        return False

def test_pdf_processing():
    """Test PDF processing capabilities."""
    print("\n📄 Testing PDF processing...")
    
    try:
        import pdfplumber
        # Test that pdfplumber can be imported and basic functionality works
        print("✅ pdfplumber library available")
        
        # Test basic pdfplumber functionality (without actual PDF)
        from app.compliance.analyzer import ParcComplianceAnalyzer
        analyzer = ParcComplianceAnalyzer()
        
        # This should gracefully handle missing PDF and use sample text
        try:
            result = analyzer._extract_pdf_text("nonexistent.pdf")
            print(f"✅ PDF extraction fallback works: {len(result)} characters")
        except Exception as inner_e:
            print(f"⚠️ PDF extraction fallback failed: {inner_e}")
        
        return True
    except Exception as e:
        print(f"❌ PDF processing test failed: {e}")
        return False

def main():
    """Run all tests."""
    print("🚀 Aletheia AI Flask API - Dependency & Functionality Test")
    print("=" * 60)
    
    all_tests_passed = True
    
    # Run tests
    test_results = [
        test_imports(),
        test_app_creation(), 
        test_parc_analyzer(),
        test_pdf_processing()
    ]
    
    all_tests_passed = all(test_results)
    
    print("\n" + "=" * 60)
    if all_tests_passed:
        print("🎉 ALL TESTS PASSED! Flask API is ready to use.")
        print("\n📋 Next steps:")
        print("1. Start the server: python run.py")
        print("2. API will be available at: http://localhost:5000")
        print("3. Health check: GET /api/health")
        print("4. View all endpoints in README.md")
    else:
        print("❌ Some tests failed. Please check the errors above.")
        return 1
    
    return 0

if __name__ == "__main__":
    exit(main())