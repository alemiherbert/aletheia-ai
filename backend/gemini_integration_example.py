"""
Gemini AI Integration Example for PARC Compliance Analysis

This example demonstrates how to use the enhanced PARC analyzer with Gemini 2.5 Flash
for intelligent mining report compliance checking.
"""

# Setup Instructions:
# 1. Get your Gemini API key from https://aistudio.google.com/apikey
# 2. Set environment variable: export GEMINI_API_KEY='your-key-here'
# 3. Install dependencies: pip install -r requirements.txt
# 4. Run this example

import os
from pathlib import Path

# Example configuration
GEMINI_API_KEY = "your-gemini-api-key-here"  # Replace with your actual API key
SAMPLE_PDF_PATH = "sample_mining_report.pdf"  # Replace with your PDF path

def example_ai_analysis():
    """Example of AI-powered PARC compliance analysis."""
    
    from app.config import Config
    from app.compliance.analyzer import ParcComplianceAnalyzer
    
    # Configure for AI analysis
    class ProductionConfig(Config):
        GEMINI_API_KEY = GEMINI_API_KEY
        GEMINI_MODEL = 'gemini-2.5-flash'
        GEMINI_TEMPERATURE = 0.1  # Low temperature for consistent compliance analysis
        GEMINI_THINKING_BUDGET = 10000  # Allow deep thinking for complex analysis
    
    config = ProductionConfig()
    
    # Initialize AI-powered analyzer
    analyzer = ParcComplianceAnalyzer(
        parc_version="2023",
        config=config,
        use_ai=True
    )
    
    print(f"🤖 AI Analysis Status: {'Enabled' if analyzer.use_ai else 'Disabled (fallback to traditional)'}")
    print(f"📊 Loaded {len(analyzer.rules)} PARC rules")
    
    # Analyze a specific subset of rules (optional)
    critical_rules = ["PARC-COMP-001", "PARC-COMP-002", "PARC-COMP-003"]
    
    try:
        # Run the analysis
        result = analyzer.analyze_report(
            report_path=SAMPLE_PDF_PATH,
            rules_subset=critical_rules  # Optional: analyze only specific rules
        )
        
        # Display results
        print(f"\n📈 Analysis Results:")
        print(f"   Overall Score: {result['overall_score']:.1f}%")
        print(f"   Compliance Level: {result['compliance_level']}")
        print(f"   Rules Checked: {result['total_rules_checked']}")
        print(f"   Rules Passed: {result['rules_passed']}")
        print(f"   Critical Failures: {result['critical_failures']}")
        print(f"   AI Model: {result['ai_model_version']}")
        
        # Show detailed rule results
        print(f"\n📋 Detailed Rule Results:")
        for rule_result in result['rule_results'][:3]:  # Show first 3 rules
            status = "✅ PASS" if rule_result['passed'] else "❌ FAIL"
            confidence = rule_result.get('ai_confidence', 0)
            print(f"   {rule_result['rule_id']}: {status} (Score: {rule_result['score']:.1f}, Confidence: {confidence:.2f})")
            if rule_result.get('evidence_found'):
                print(f"      Evidence: {rule_result['evidence_found'][:100]}...")
            if rule_result.get('failure_reason'):
                print(f"      Issue: {rule_result['failure_reason']}")
        
        # Show recommendations
        if result.get('recommendations'):
            print(f"\n💡 Key Recommendations:")
            for i, rec in enumerate(result['recommendations'][:3], 1):
                print(f"   {i}. {rec}")
        
        return result
        
    except Exception as e:
        print(f"❌ Analysis failed: {str(e)}")
        return None


def example_traditional_analysis():
    """Example of traditional pattern-matching analysis (no API key needed)."""
    
    from app.compliance.analyzer import ParcComplianceAnalyzer
    
    # Initialize traditional analyzer
    analyzer = ParcComplianceAnalyzer(use_ai=False)
    
    print(f"🔧 Traditional Analysis (Pattern Matching)")
    print(f"📊 Loaded {len(analyzer.rules)} PARC rules")
    
    try:
        result = analyzer.analyze_report(SAMPLE_PDF_PATH)
        
        print(f"\n📈 Analysis Results:")
        print(f"   Overall Score: {result['overall_score']:.1f}%")
        print(f"   Compliance Level: {result['compliance_level']}")
        print(f"   Analysis Method: {result['detailed_results']['analysis_method']}")
        
        return result
        
    except Exception as e:
        print(f"❌ Analysis failed: {str(e)}")
        return None


def main():
    """Main example function."""
    
    print("🚀 PARC Compliance Analysis with Gemini AI")
    print("=" * 60)
    
    # Check if API key is available
    api_key = os.getenv('GEMINI_API_KEY') or GEMINI_API_KEY
    
    if api_key and api_key != "your-gemini-api-key-here":
        print("🤖 Running AI-powered analysis example...")
        ai_result = example_ai_analysis()
    else:
        print("⚠️ No Gemini API key found. Running traditional analysis...")
        print("💡 To enable AI analysis:")
        print("   1. Get API key from https://aistudio.google.com/apikey")
        print("   2. Set: export GEMINI_API_KEY='your-key'")
        print("   3. Update GEMINI_API_KEY variable in this script")
    
    print(f"\n🔧 Running traditional analysis (no API key needed)...")
    traditional_result = example_traditional_analysis()
    
    print(f"\n✨ Integration Complete!")
    print(f"   • Traditional analysis: Always available")
    print(f"   • AI analysis: {'Available' if api_key and api_key != 'your-gemini-api-key-here' else 'Needs API key'}")


# Key Benefits of Gemini Integration:
print("""
🎯 Key Benefits of Gemini 2.5 Flash Integration:

✅ INTELLIGENT DOCUMENT UNDERSTANDING
   • Reads PDF layouts, tables, and structured content
   • Understands context and implicit information
   • Extracts evidence with precise text quotes

✅ ADVANCED COMPLIANCE REASONING
   • Evaluates rule compliance with human-like reasoning
   • Provides confidence scores for each analysis
   • Generates specific, actionable recommendations

✅ STRUCTURED OUTPUT
   • Returns consistent JSON results
   • Supports complex nested compliance data
   • Enables automated downstream processing

✅ SCALABLE PERFORMANCE
   • Processes up to 1000-page documents
   • Handles multiple documents simultaneously
   • Built-in rate limiting and error handling

✅ COST-EFFECTIVE OPERATION
   • Pay per token usage model
   • Optimized prompts reduce costs
   • Intelligent caching reduces API calls

🔧 USAGE EXAMPLES:

1. Basic Analysis:
   analyzer = ParcComplianceAnalyzer(config=config, use_ai=True)
   result = analyzer.analyze_report("report.pdf")

2. Subset Analysis:
   rules = ["PARC-COMP-001", "PARC-COMP-002"]
   result = analyzer.analyze_report("report.pdf", rules_subset=rules)

3. Batch Processing:
   for pdf_file in pdf_files:
       result = analyzer.analyze_report(pdf_file)
       save_results(result)

📚 For more examples, see the test files and documentation.
""")


if __name__ == '__main__':
    main()