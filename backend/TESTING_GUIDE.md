# Quick Testing Guide - PARC Compliance System

## Prerequisites

1. **Install Additional Dependencies:**
```bash
cd /home/alemi/aletheia-ai/backend_django
pip install PyPDF2 python-docx
```

2. **Set Environment Variables:**
```bash
export GEMINI_API_KEY="your-api-key-here"
```

---

## Test 1: Load PARC Rules

```bash
# Load the PARC 2023 rules from JSON files
python manage.py load_parc_rules --version 2023

# Expected output:
# Loading PARC rules from: .../parc_rules/2023
# Found 6 JSON files
# Processing: batch01.json
#   ✓ Created: PARC-COMP-001
#   ✓ Created: PARC-COMP-002
# ...
# Summary:
#   Total rules processed: 96
#   Created: 96
#   Skipped: 0
# ✓ Successfully loaded PARC 2023 rules!
```

**Verify in Database:**
```python
python manage.py shell

from rules.models import PARCRule
print(f"Total rules: {PARCRule.objects.count()}")
print(f"Active rules: {PARCRule.objects.filter(is_active=True).count()}")

# Show some rules
for rule in PARCRule.objects.all()[:5]:
    print(f"{rule.rule_id}: {rule.title[:50]}")
```

---

## Test 2: Test Document Processor

```python
# In Django shell
from compliance.services import DocumentProcessor

processor = DocumentProcessor()

# Test with a sample PDF (replace with actual path)
text, metadata = processor.process_document(
    file_path="/path/to/sample/report.pdf",
    extract_tables=True,
    detect_sections=True
)

print(f"Extracted {metadata.word_count} words")
print(f"Detected {len(metadata.sections)} sections")
print(f"Found {metadata.table_count} tables")
print(f"Sections: {metadata.sections}")
```

---

## Test 3: Test Rule Engine

```python
# In Django shell
from compliance.services import RuleEngine
from rules.models import PARCRule

engine = RuleEngine()

# Get a sample rule
rule = PARCRule.objects.first()
rule_data = {
    'rule_id': rule.rule_id,
    'section': rule.section,
    'title': rule.title,
    'description': rule.description,
    'requirements': rule.requirements,
    'priority': rule.priority,
}

# Sample document text
document_text = """
COMPETENT PERSON DECLARATION

I, Dr. John Smith, BSc (Geology), PhD, am the Competent Person responsible 
for this report. I have 15 years of experience in gold exploration and 
resource estimation. I am a member of the Geological Society of South Africa.

This report was prepared in accordance with PARC standards...
"""

document_metadata = {
    'competent_person': 'Dr. John Smith',
    'date': '2024-01-15',
}

# Validate
result = engine.validate_rule(rule_data, document_text, document_metadata)

print(f"Rule: {result.rule_id}")
print(f"Status: {result.status}")
print(f"Score: {result.score}")
print(f"Confidence: {result.confidence}")
print(f"Evidence: {result.evidence[:200]}")
```

---

## Test 4: Test Scoring Engine

```python
# In Django shell
from compliance.services import ScoringEngine
from rules.models import PARCRule

scoring = ScoringEngine()

# Create sample validation results
rules = list(PARCRule.objects.all()[:10])
rules_data = [
    {
        'rule_id': r.rule_id,
        'section': r.section,
        'title': r.title,
        'description': r.description,
        'requirements': r.requirements,
        'priority': r.priority,
    }
    for r in rules
]

validation_results = [
    {
        'rule_id': r['rule_id'],
        'status': 'pass' if i % 3 != 0 else 'fail',
        'score': r['priority'] if i % 3 != 0 else 0.0,
        'confidence': 0.9,
        'evidence': 'Sample evidence',
        'evidence_location': 'Page 5',
        'failure_reason': 'Missing section' if i % 3 == 0 else '',
        'recommendations': '',
        'metadata': {}
    }
    for i, r in enumerate(rules_data)
]

# Calculate score
compliance_score = scoring.calculate_compliance_score(validation_results, rules_data)

print(f"Overall Score: {compliance_score.overall_score}%")
print(f"Category: {compliance_score.compliance_category.value}")
print(f"Rules Passed: {compliance_score.rules_passed}/{compliance_score.total_rules_checked}")
print(f"Rules Failed: {compliance_score.rules_failed}")
print(f"Critical Failures: {compliance_score.critical_failures}")
print(f"\nRecommendations:")
for rec in compliance_score.recommendations:
    print(f"  - {rec}")
```

---

## Test 5: Full Compliance Analysis (via API)

### Step 1: Create Test Data

```python
# In Django shell
from authentication.models import User
from projects.models import Project
from reports.models import Report
from django.core.files.uploadedfile import SimpleUploadedFile

# Create test user (if not exists)
user = User.objects.filter(email='test@example.com').first()
if not user:
    user = User.objects.create_user(
        email='test@example.com',
        password='testpass123',
        first_name='Test',
        last_name='User',
        role='compliance_officer'
    )

# Create test project
project = Project.objects.create(
    name='Test Gold Project',
    location='South Africa',
    owner=user,
    description='Test project for PARC compliance'
)

# Create test report with a PDF file
# (Replace with actual PDF path)
with open('/path/to/sample/report.pdf', 'rb') as f:
    report = Report.objects.create(
        project=project,
        title='Exploration Report 2024',
        file=SimpleUploadedFile('report.pdf', f.read(), content_type='application/pdf'),
        uploaded_by=user,
        report_type='exploration'
    )

print(f"Created report: {report.id}")
```

### Step 2: Test via Python

```python
# In Django shell
from compliance.services import ComplianceAnalyzer
from reports.models import Report
from authentication.models import User

# Get report and user
report = Report.objects.first()
user = User.objects.first()

# Initialize analyzer
analyzer = ComplianceAnalyzer(use_ai=True, parc_version='2023')

# Run analysis
compliance_score = analyzer.analyze_report(
    report_instance=report,
    save_results=True,
    analyzed_by_user=user
)

print(f"Analysis complete!")
print(f"Overall Score: {compliance_score.overall_score}%")
print(f"Category: {compliance_score.compliance_category.value}")
print(f"\nSection Scores:")
for section in compliance_score.section_scores:
    print(f"  {section.section_name}: {section.score}%")
print(f"\nRecommendations:")
for rec in compliance_score.recommendations:
    print(f"  - {rec}")
```

### Step 3: Test via API

```bash
# First, get authentication token
curl -X POST http://localhost:8000/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{
    "email": "test@example.com",
    "password": "testpass123"
  }'

# Use the access token from response
export TOKEN="<access_token_here>"

# Trigger analysis
curl -X POST http://localhost:8000/api/compliance/analyze_report/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "report_id": "<report_uuid_here>",
    "parc_version": "2023",
    "use_ai": true
  }'

# Get detailed report
curl http://localhost:8000/api/compliance/<compliance_id>/detailed_report/ \
  -H "Authorization: Bearer $TOKEN"
```

---

## Test 6: Verify Database Results

```python
# In Django shell
from compliance.models import ComplianceResult, RuleResult

# Get latest result
result = ComplianceResult.objects.order_by('-created_at').first()

print(f"Overall Score: {result.overall_score}%")
print(f"Compliance Level: {result.compliance_level}")
print(f"Total Rules: {result.total_rules_checked}")
print(f"Passed: {result.rules_passed}")
print(f"Failed: {result.rules_failed}")
print(f"Critical Failures: {result.critical_failures}")

print(f"\nSection Scores:")
for section, score in result.section_scores.items():
    print(f"  {section}: {score}%")

print(f"\nRecommendations:")
for rec in result.recommendations:
    print(f"  - {rec}")

# Get individual rule results
rule_results = result.rule_results.all()
print(f"\nTotal Rule Results: {rule_results.count()}")

# Show failed rules
failed = rule_results.filter(status='fail')
print(f"\nFailed Rules ({failed.count()}):")
for rr in failed[:5]:
    print(f"  {rr.rule_id}: {rr.failure_reason[:100]}")
```

---

## Expected Test Results

### Fast Rules (Without AI):
- **Speed**: ~5-10 seconds
- **Coverage**: ~70% of rules (presence, regex, numeric, metadata)
- **Accuracy**: High for structural requirements

### With AI Validation:
- **Speed**: ~15-30 seconds
- **Coverage**: 100% of rules
- **Accuracy**: High for both structural and content requirements

### Sample Output:
```
Overall Score: 87.5%
Category: substantially_compliant

Section Scores:
  Competent Person & Ethics: 95.0%
  Exploration Results: 82.0%
  Mineral Resources: 88.0%
  Ore Reserves: 75.0%
  Environmental & Social: 91.0%
  Legal & Governance: 94.0%

Recommendations:
  - Improve 'Ore Reserves' section (75%): 3 rule(s) failed
  - Quick win: Address 5 warning(s) to improve score significantly
  - Minor improvements needed for full compliance (90%+)
```

---

## Troubleshooting

### Issue: "No PDF library available"
**Solution:**
```bash
pip install PyPDF2
# or
pip install pdfplumber
```

### Issue: "Gemini API not available"
**Solution:**
```bash
export GEMINI_API_KEY="your-key"
# or set use_ai=False in analyzer
```

### Issue: "PARC rules not found"
**Solution:**
```bash
python manage.py load_parc_rules --version 2023
```

### Issue: "Permission denied"
**Solution:**
- Ensure user has appropriate role (compliance_officer, admin)
- Check project ownership

---

## Next Steps

1. ✅ Load PARC rules
2. ✅ Test with sample report
3. ✅ Verify results
4. 🚀 Deploy to production
5. 📊 Monitor performance
6. 🔧 Fine-tune validation rules as needed

---

**System is now ready for PARC compliance validation! 🎉**
