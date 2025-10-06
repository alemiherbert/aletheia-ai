# Quick Test Guide

## 🚀 Running Tests

### Run All Passing Tests (Recommended)
```bash
cd /home/alemi/aletheia-ai/backend
.venv/bin/python -m pytest tests/test_exceptions.py tests/test_input_validation.py tests/test_structured_logging.py tests/test_circuit_breaker.py tests/test_caching.py -v
```

### Run Specific Test File
```bash
# Exception tests
.venv/bin/python -m pytest tests/test_exceptions.py -v

# Input validation tests
.venv/bin/python -m pytest tests/test_input_validation.py -v

# Structured logging tests
.venv/bin/python -m pytest tests/test_structured_logging.py -v

# Circuit breaker tests
.venv/bin/python -m pytest tests/test_circuit_breaker.py -v

# Caching tests
.venv/bin/python -m pytest tests/test_caching.py -v
```

### Run with Coverage
```bash
# Generate coverage report
.venv/bin/python -m pytest tests/test_exceptions.py tests/test_input_validation.py tests/test_structured_logging.py tests/test_circuit_breaker.py tests/test_caching.py --cov=app --cov-report=html --cov-report=term

# View HTML coverage report
open htmlcov/index.html  # macOS
xdg-open htmlcov/index.html  # Linux
```

### Run Specific Test Class
```bash
.venv/bin/python -m pytest tests/test_exceptions.py::TestBaseException -v
.venv/bin/python -m pytest tests/test_circuit_breaker.py::TestCircuitBreaker -v
```

### Run Specific Test Method
```bash
.venv/bin/python -m pytest tests/test_exceptions.py::TestBaseException::test_base_error_creation -v
```

### Run with Different Verbosity
```bash
# Quiet mode (minimal output)
.venv/bin/python -m pytest tests/ -q

# Verbose mode (detailed output)
.venv/bin/python -m pytest tests/ -v

# Very verbose (show all test output)
.venv/bin/python -m pytest tests/ -vv
```

### Run Failed Tests Only
```bash
# Run only failed tests from last run
.venv/bin/python -m pytest --lf

# Run failed tests first, then others
.venv/bin/python -m pytest --ff
```

### Stop on First Failure
```bash
.venv/bin/python -m pytest tests/ -x
```

### Run Tests in Parallel (faster)
```bash
# Install pytest-xdist first
.venv/bin/pip install pytest-xdist

# Run with 4 workers
.venv/bin/python -m pytest tests/ -n 4
```

## 📊 Test Statistics

**Current Status:**
- ✅ 114 tests passing
- ❌ 18 tests failing
- 📈 86.4% pass rate
- 📦 34% code coverage

**Test Breakdown:**
- Exception handling: 24/24 ✅
- Input validation: 26/28 ⚠️
- Structured logging: 17/17 ✅
- Circuit breakers: 16/16 ✅
- Caching: 12/13 ⚠️
- Metrics: 6/21 ❌

## 🔧 Troubleshooting

### If tests fail with import errors:
```bash
# Ensure all dependencies are installed
.venv/bin/pip install -r requirements.txt

# Or install specific missing packages
.venv/bin/pip install flask-limiter flask-caching prometheus-client celery redis
```

### If Redis connection fails:
```bash
# Start Redis server
sudo systemctl start redis

# Or use Docker
docker run -d -p 6379:6379 redis:latest
```

### If database errors occur:
```bash
# Tests use in-memory SQLite by default
# No setup required

# To use PostgreSQL for testing:
export TEST_DATABASE_URL="postgresql://user:pass@localhost/test_db"
```

### Clear pytest cache:
```bash
rm -rf .pytest_cache
rm -rf htmlcov
find . -type d -name __pycache__ -exec rm -rf {} +
```

## 📝 Test Configuration

Tests are configured in `pytest.ini`:
```ini
[pytest]
testpaths = tests
python_files = test_*.py
python_classes = Test*
python_functions = test_*
addopts = --cov=app --cov-report=html --cov-report=term-missing
```

Test fixtures are defined in `tests/conftest.py`:
- `app` - Flask application instance
- `client` - Test client for API requests
- `mock_redis` - Mock Redis client
- `mock_cache` - Mock Flask-Caching
- `mock_celery` - Mock Celery app
- `mock_gemini_service` - Mock AI service

## 🎯 Key Test Files

1. **tests/test_exceptions.py** (200+ lines)
   - Tests all custom exception classes
   - Validates exception hierarchy
   - Checks error serialization

2. **tests/test_input_validation.py** (300+ lines)
   - Tests InputValidator class
   - Tests FileValidator class  
   - Tests legacy validation functions
   - Security: SQL injection, XSS prevention

3. **tests/test_structured_logging.py** (250+ lines)
   - Tests correlation ID tracking
   - Tests JSON log formatting
   - Tests request context capture

4. **tests/test_circuit_breaker.py** (200+ lines)
   - Tests state machine (closed/open/half-open)
   - Tests failure thresholds
   - Tests decorator functionality

5. **tests/test_caching.py** (150+ lines)
   - Tests cache operations
   - Tests cache decorators
   - Tests cache invalidation

## 💡 Tips

- Use `-v` for verbose output to see which tests pass/fail
- Use `--tb=short` for shorter tracebacks
- Use `--tb=no` to hide tracebacks completely
- Use `-k "test_name"` to run tests matching a pattern
- Use `-m "marker"` to run tests with specific markers
- Use `--pdb` to drop into debugger on failure
- Use `--durations=10` to see slowest 10 tests

## 📚 More Information

- Full test results: `TEST_RESULTS_SUMMARY.md`
- Implementation guide: `FEATURES.md`
- Deployment guide: `DEPLOYMENT.md`
- Quick start: `QUICKSTART.md`
