# Testing Documentation for Aletheia AI Backend

## Overview

This document describes the comprehensive test suite for the Aletheia AI backend application. The test suite covers unit tests, integration tests, and end-to-end functionality testing.

## Test Structure

```
tests/
├── __init__.py                          # Test package
├── conftest.py                          # Pytest configuration and fixtures
├── factories.py                         # Test data factories using Factory Boy
├── test_models.py                       # Database model unit tests
├── test_utils.py                        # Utility functions and decorators tests
├── test_compliance_analyzer.py          # PARC compliance analyzer tests
├── test_auth_routes.py                  # Authentication API tests
├── test_project_routes.py               # Project management API tests
└── test_report_compliance_routes.py     # Report upload and compliance API tests
```

## Test Categories

### Unit Tests (`@pytest.mark.unit`)
- **Models**: Test database models, relationships, validation, and methods
- **Utilities**: Test validators, decorators, and helper functions
- **Compliance Analyzer**: Test core compliance checking logic

### Integration Tests (`@pytest.mark.integration`)
- **API Routes**: Test complete request-response cycles
- **Authentication**: Test JWT token handling and authorization
- **File Upload**: Test report upload and processing
- **Database Integration**: Test full database operations

### Specialized Markers
- `@pytest.mark.auth`: Authentication-related tests
- `@pytest.mark.models`: Database model tests
- `@pytest.mark.routes`: API endpoint tests
- `@pytest.mark.compliance`: Compliance analysis tests
- `@pytest.mark.slow`: Tests that take longer to run

## Running Tests

### Quick Start
```bash
# Run all tests
python run_tests.py

# Run with coverage
python run_tests.py --coverage

# Run only unit tests
python run_tests.py --unit

# Run only integration tests
python run_tests.py --integration

# Run specific test file
python run_tests.py --file test_models.py

# Run specific test function
python run_tests.py --file test_models.py --function test_user_creation
```

### Direct Pytest Usage
```bash
# Basic test run
pytest

# Run with verbose output and coverage
pytest -vv --cov=app --cov-report=html

# Run specific markers
pytest -m "unit"
pytest -m "integration"
pytest -m "not slow"

# Run specific files or functions
pytest tests/test_models.py
pytest tests/test_models.py::TestUser::test_create_user
```

## Test Configuration

### pytest.ini
The test configuration is defined in `pytest.ini`:
- Test discovery patterns
- Coverage settings
- Markers for test categorization
- Warning filters

### conftest.py
Global test fixtures including:
- `app`: Test Flask application with in-memory database
- `client`: Test client for API requests
- `clean_db`: Fresh database for each test
- `auth_headers`: JWT authentication headers
- Helper functions for creating test data

### factories.py
Test data factories using Factory Boy:
- `UserFactory`: Create test users with different roles
- `ProjectFactory`: Create test mining projects
- `ReportFactory`: Create test reports
- `ComplianceResultFactory`: Create test compliance results
- `TestDataManager`: Helper for complex test scenarios

## Test Coverage

### Models (test_models.py)
✅ **User Model**
- User creation and validation
- Password hashing and verification
- Role-based permissions
- Unique constraints (email, username)
- Serialization (`to_dict`)

✅ **Project Model**
- Project creation and validation
- Unique project codes
- Owner relationships
- Status management
- Compliance status retrieval

✅ **Report Model**
- Report creation and file handling
- Project relationships
- Status tracking
- Compliance result associations

✅ **ComplianceResult Model**
- Compliance scoring
- Rule result relationships
- Analysis metadata

✅ **RuleResult Model**
- Individual rule evaluations
- Evidence tracking
- Confidence scoring

✅ **AuditLog Model**
- Activity logging
- User action tracking

### Utilities (test_utils.py)
✅ **Validators**
- Email format validation
- Password strength validation
- Project code format validation
- File extension validation
- Filename sanitization

✅ **Decorators**
- Activity logging decorator
- Role-based authorization
- JWT token validation
- Error handling

### Compliance Analyzer (test_compliance_analyzer.py)
✅ **Core Functionality**
- PARC rules loading
- PDF text extraction
- Text preprocessing
- Section analysis
- Score calculation
- Recommendation generation

✅ **Error Handling**
- File not found errors
- Invalid PDF files
- Missing rules directory

### Authentication Routes (test_auth_routes.py)
✅ **User Registration**
- Successful registration
- Validation errors
- Duplicate user prevention
- Password strength requirements

✅ **User Login**
- Successful authentication
- Invalid credentials
- Inactive user handling
- JWT token generation

✅ **Protected Routes**
- Token validation
- User profile access
- Token refresh
- Logout functionality

### Project Routes (test_project_routes.py)
✅ **Project Management**
- Create, read, update, delete operations
- Authorization checks
- Search and filtering
- Compliance history
- Report associations

### Report & Compliance Routes (test_report_compliance_routes.py)
✅ **Report Upload**
- File upload handling
- File type validation
- Project association
- Metadata extraction

✅ **Compliance Analysis**
- Report analysis triggering
- Result storage
- Status tracking
- Re-analysis capability
- Export functionality

## Sample Test Data

### Test Users
- **Admin**: Full system access
- **Compliance Officer**: Can run analyses and view results
- **Project Manager**: Can create projects and upload reports
- **Viewer**: Read-only access

### Test Projects
- Gold mining projects in various African countries
- Different project statuses and mineral types
- Associated reports and compliance results

### Test Reports
- Sample PDF files with mining exploration content
- Various file sizes and formats
- Different processing statuses

### PARC Rules
Sample PARC compliance rules for testing:
- Geographic location requirements
- Resource estimation standards
- Environmental impact assessments
- Community consultation requirements
- Exploration methodology documentation

## Testing Best Practices

### 1. Test Isolation
Each test runs with a clean database state using the `clean_db` fixture.

### 2. Factory Pattern
Use factories instead of manual object creation for consistent test data.

### 3. Mocking External Dependencies
Mock external services (file systems, AI models, etc.) for reliable tests.

### 4. Descriptive Test Names
Test names clearly describe what is being tested and expected outcome.

### 5. Test Data Cleanup
Automatic cleanup ensures tests don't interfere with each other.

### 6. Comprehensive Coverage
Tests cover happy paths, error cases, and edge conditions.

## Continuous Integration

### GitHub Actions (Recommended)
```yaml
name: Tests
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - name: Set up Python
        uses: actions/setup-python@v2
        with:
          python-version: '3.12'
      - name: Install dependencies
        run: |
          pip install -r requirements.txt
      - name: Run tests
        run: |
          python run_tests.py --coverage
      - name: Upload coverage
        uses: codecov/codecov-action@v1
```

## Performance Testing

### Load Testing with Locust
```python
from locust import HttpUser, task, between

class AletheiaUser(HttpUser):
    wait_time = between(1, 3)
    
    def on_start(self):
        # Login to get JWT token
        self.client.post("/api/auth/login", json={
            "email": "test@example.com",
            "password": "password"
        })
    
    @task
    def view_projects(self):
        self.client.get("/api/projects")
    
    @task
    def upload_report(self):
        # Simulate report upload
        pass
```

## Security Testing

### Authentication Tests
- JWT token validation
- Role-based access control
- Session management
- Password policies

### Input Validation Tests
- SQL injection prevention
- File upload security
- XSS prevention
- Data sanitization

## Troubleshooting

### Common Issues

1. **Database Connection Errors**
   - Ensure test database is properly configured
   - Check SQLAlchemy settings in test config

2. **Import Errors**
   - Verify PYTHONPATH includes app directory
   - Check all required dependencies are installed

3. **JWT Token Issues**
   - Verify JWT_SECRET_KEY is set in test config
   - Check token expiration settings

4. **File Upload Tests Failing**
   - Ensure upload directory exists and is writable
   - Check file size limits in test configuration

### Debug Mode
Run tests with debug output:
```bash
pytest -vv --tb=long --capture=no
```

## Contributing

### Adding New Tests
1. Follow existing naming conventions
2. Use appropriate markers (`@pytest.mark.unit`, etc.)
3. Include both positive and negative test cases
4. Mock external dependencies
5. Update documentation

### Test Review Checklist
- [ ] Tests are isolated and independent
- [ ] Appropriate markers are used
- [ ] Edge cases are covered
- [ ] Mocks are used for external dependencies
- [ ] Test names are descriptive
- [ ] Documentation is updated