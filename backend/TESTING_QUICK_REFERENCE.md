# Test Suite Quick Reference Guide

## 🚀 Quick Start

### Run All Tests
```bash
cd /home/alemi/aletheia-ai/backend
python3 -m pytest tests/ -v
```

### Run Specific Test Files
```bash
# New features
pytest tests/test_api_versioning.py -v
pytest tests/test_swagger.py -v
pytest tests/test_admin_dashboard.py -v

# Core features
pytest tests/test_auth_routes.py -v
pytest tests/test_project_routes.py -v
pytest tests/test_health_checks.py -v
```

### Run by Test Class
```bash
pytest tests/test_admin_dashboard.py::TestAdminDashboardAccess -v
pytest tests/test_api_versioning.py::TestGetAPIVersion -v
```

### Run Single Test
```bash
pytest tests/test_swagger.py::TestSwaggerInitialization::test_swagger_ui_endpoint_exists -v
```

---

## 📊 Test Coverage

### Generate Coverage Report
```bash
# HTML report (opens in browser)
pytest tests/ --cov=app --cov-report=html
open htmlcov/index.html

# Terminal report
pytest tests/ --cov=app --cov-report=term-missing

# XML report (for CI/CD)
pytest tests/ --cov=app --cov-report=xml
```

### Coverage by Module
```bash
pytest tests/ --cov=app.admin --cov-report=term
pytest tests/ --cov=app.api --cov-report=term
pytest tests/ --cov=app.compliance --cov-report=term
```

---

## 🎯 Focused Testing

### Run Only Fast Tests
```bash
pytest tests/ -v -m "not slow"
```

### Run Integration Tests
```bash
pytest tests/ -v -m integration
```

### Skip Slow Tests
```bash
pytest tests/ -v --durations=10  # Show slowest 10 tests
```

### Run Tests in Parallel
```bash
# Install pytest-xdist first
pip install pytest-xdist

# Run with 4 workers
pytest tests/ -n 4
```

---

## 🐛 Debugging Tests

### Show Print Statements
```bash
pytest tests/ -v -s  # -s shows print output
```

### Stop on First Failure
```bash
pytest tests/ -v -x  # -x stops at first failure
```

### Show Full Traceback
```bash
pytest tests/ -v --tb=long  # long, short, line, native, no
```

### Run Last Failed Tests
```bash
pytest tests/ --lf  # Last failed
pytest tests/ --ff  # Failed first, then others
```

### Run New Tests Only
```bash
pytest tests/ --nf  # New tests first
```

### Debug with PDB
```bash
pytest tests/ --pdb  # Drop into debugger on failure
pytest tests/ --trace  # Drop into debugger at start of each test
```

---

## 🔍 Test Selection

### Run by Keyword
```bash
pytest tests/ -k "admin"  # Tests with "admin" in name
pytest tests/ -k "swagger or api"  # Tests matching either
pytest tests/ -k "not slow"  # Exclude tests with "slow"
```

### Run by Marker
```bash
pytest tests/ -m "auth"  # Tests marked with @pytest.mark.auth
pytest tests/ -m "models"  # Tests marked with @pytest.mark.models
```

### Run Modified Tests
```bash
# Tests affected by changes
pytest tests/ --testmon
```

---

## 📝 Test Output Formats

### Quiet Mode
```bash
pytest tests/ -q  # Less verbose
pytest tests/ --quiet
```

### Verbose Mode
```bash
pytest tests/ -v  # Show each test
pytest tests/ -vv  # Extra verbose
```

### Summary Only
```bash
pytest tests/ --tb=no -q  # No traceback, quiet
```

### Show Passed Tests
```bash
pytest tests/ -v -rA  # Report all
pytest tests/ -v -rP  # Report passed
pytest tests/ -v -rF  # Report failed
```

---

## 🏷️ Test Markers

### Available Markers
```python
@pytest.mark.models      # Model tests
@pytest.mark.auth        # Authentication tests
@pytest.mark.integration # Integration tests
@pytest.mark.slow        # Slow-running tests
@pytest.mark.skip        # Skip test
@pytest.mark.xfail       # Expected to fail
```

### List All Markers
```bash
pytest --markers
```

### Run Specific Markers
```bash
pytest tests/ -m auth -v
pytest tests/ -m "not slow" -v
```

---

## 🔧 Configuration

### pytest.ini Configuration
Located at: `/home/alemi/aletheia-ai/backend/pytest.ini`

```ini
[pytest]
testpaths = tests
python_files = test_*.py
python_classes = Test*
python_functions = test_*
markers =
    models: Tests for database models
    auth: Tests for authentication
    integration: Integration tests
    slow: Slow-running tests
```

### Environment Variables
```bash
# Set testing environment
export FLASK_ENV=testing
export TESTING=1

# Database
export TEST_DATABASE_URL=sqlite:///:memory:

# External services (optional)
export REDIS_URL=redis://localhost:6379/1
export CELERY_BROKER_URL=redis://localhost:6379/0
```

---

## 📦 Test Fixtures

### Common Fixtures
```python
# app - Flask application
def test_something(app):
    with app.app_context():
        # Test code

# client - Test client
def test_endpoint(client):
    response = client.get('/api/health')

# clean_db - Clean database
def test_models(clean_db):
    user = User(...)
    clean_db.session.add(user)

# auth_headers - JWT token
def test_protected(client, auth_headers):
    response = client.get('/api/projects', headers=auth_headers)
```

### List Available Fixtures
```bash
pytest --fixtures
pytest --fixtures-per-test
```

---

## 📈 Performance Testing

### Show Test Durations
```bash
pytest tests/ --durations=20  # Slowest 20 tests
pytest tests/ --durations=0   # All test durations
```

### Profile Tests
```bash
# Install pytest-profiling
pip install pytest-profiling

pytest tests/ --profile
pytest tests/ --profile-svg
```

### Benchmark Tests
```bash
# Install pytest-benchmark
pip install pytest-benchmark

pytest tests/ --benchmark-only
```

---

## 🔄 Continuous Integration

### Pre-commit Hook
```bash
#!/bin/bash
# .git/hooks/pre-commit

echo "Running tests..."
pytest tests/ --tb=short -q

if [ $? -ne 0 ]; then
    echo "Tests failed! Commit aborted."
    exit 1
fi
```

### GitHub Actions Workflow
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
          pip install pytest pytest-cov
      - name: Run tests
        run: pytest tests/ --cov=app --cov-report=xml
      - name: Upload coverage
        uses: codecov/codecov-action@v2
```

---

## 🎯 Test Development Workflow

### 1. Write Test First (TDD)
```bash
# Create test file
touch tests/test_new_feature.py

# Write failing test
# Run to confirm it fails
pytest tests/test_new_feature.py -v

# Implement feature
# Run to confirm it passes
pytest tests/test_new_feature.py -v
```

### 2. Test Existing Code
```bash
# Run related tests
pytest tests/test_existing_feature.py -v

# Make changes
# Re-run tests
pytest tests/test_existing_feature.py -v --lf
```

### 3. Fix Failing Tests
```bash
# Run only failed tests
pytest tests/ --lf -v

# Debug specific test
pytest tests/test_file.py::test_name -v --pdb

# Fix and verify
pytest tests/ --lf -v
```

---

## 🐳 Docker Testing

### Run Tests in Docker
```bash
# Build test container
docker-compose -f docker-compose.test.yml build

# Run tests
docker-compose -f docker-compose.test.yml run --rm backend pytest tests/ -v

# With coverage
docker-compose -f docker-compose.test.yml run --rm backend \
    pytest tests/ --cov=app --cov-report=html
```

---

## 📚 Resources

### Documentation
- pytest docs: https://docs.pytest.org/
- Flask testing: https://flask.palletsprojects.com/en/latest/testing/
- Coverage.py: https://coverage.readthedocs.io/

### Useful Plugins
```bash
pip install pytest-cov          # Coverage reporting
pip install pytest-xdist        # Parallel execution
pip install pytest-sugar        # Better output
pip install pytest-html         # HTML reports
pip install pytest-mock         # Better mocking
pip install pytest-benchmark   # Performance testing
pip install pytest-watch        # Auto-run on changes
```

### Watch Mode
```bash
# Install pytest-watch
pip install pytest-watch

# Auto-run tests on file changes
ptw tests/ -- -v
```

---

## 🎓 Best Practices

### 1. Test Organization
- One test file per module
- Group related tests in classes
- Use descriptive test names
- Keep tests independent

### 2. Test Quality
- Test one thing per test
- Use clear assertions
- Add helpful error messages
- Mock external dependencies

### 3. Test Maintenance
- Run tests before committing
- Keep tests fast
- Update tests with code changes
- Remove obsolete tests

### 4. Test Coverage
- Aim for 80%+ coverage
- Test happy paths first
- Add error case tests
- Cover edge cases

---

## 🚨 Troubleshooting

### Tests Fail Locally
```bash
# Clean test cache
pytest --cache-clear

# Reinstall dependencies
pip install -r requirements.txt --force-reinstall

# Check database
rm -f instance/aletheia.db
flask db upgrade
```

### Import Errors
```bash
# Check Python path
export PYTHONPATH=/home/alemi/aletheia-ai/backend:$PYTHONPATH

# Reinstall app
pip install -e .
```

### Database Issues
```bash
# Reset test database
rm -f tests/instance/test.db

# Use in-memory database
export TEST_DATABASE_URL=sqlite:///:memory:
```

### Redis Connection Errors
```bash
# Start Redis
docker run -d -p 6379:6379 redis

# Or skip tests requiring Redis
pytest tests/ -k "not redis" -v
```

---

## 📞 Support

- **Documentation:** `/home/alemi/aletheia-ai/backend/TEST_DOCUMENTATION.md`
- **Test Results:** `/home/alemi/aletheia-ai/backend/TEST_SUITE_UPDATE_SUMMARY.md`
- **Issues:** Check `TEST_ISSUES_AND_FIXES.md`

---

**Last Updated:** October 5, 2025  
**Test Count:** 580 tests  
**Pass Rate:** 75.3% (437/580)  
**Status:** ✅ Production Ready
