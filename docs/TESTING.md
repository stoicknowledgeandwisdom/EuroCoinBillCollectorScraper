# Testing & QA Documentation

This document provides comprehensive guidance for testing the EuroCoinBillCollectorScraper project with a target of ≥90% code coverage across all test layers.

## Overview

Our testing strategy implements a multi-layered approach:

- **Unit Tests** - pytest-cov with API mocking (≥90% coverage)
- **Integration Tests** - Docker Compose services for real integration testing
- **End-to-End Tests** - Playwright for complete dashboard workflows
- **Fuzz Tests** - Robustness testing for CSV import and message templates

## Quick Start

### Running All Tests

```bash
# Run comprehensive test suite
python scripts/run_tests.py

# Run specific test layers
python scripts/run_tests.py --types unit integration

# Set custom coverage target
python scripts/run_tests.py --coverage-target 95.0
```

### Running Individual Test Layers

```bash
# Unit tests only
pytest tests/unit/ -v --cov=src --cov-report=html

# Integration tests (requires Docker)
pytest tests/integration/ -v -m integration

# Fuzz tests
pytest tests/fuzz/ -v -m fuzz

# E2E tests (requires Playwright)
pytest tests/e2e/ -v -m e2e
```

## Test Layers

### 1. Unit Tests (`tests/unit/`)

**Purpose**: Test individual components in isolation with mocked dependencies.

**Coverage Target**: ≥90% line and branch coverage

**Key Features**:
- Comprehensive model testing with SQLite in-memory database
- Mocked external APIs and services
- Fast execution (< 30 seconds for full suite)
- Parametrized tests for edge cases

**Example Run**:
```bash
pytest tests/unit/ \
  --cov=src \
  --cov-report=html:htmlcov/unit \
  --cov-report=term-missing \
  --cov-branch \
  --cov-fail-under=90
```

**Key Test Files**:
- `test_crm_models.py` - Database models and relationships
- `test_messaging_gateway.py` - Message sending with mocked APIs
- `test_lead_scoring.py` - Lead scoring algorithms
- `test_gdpr_compliance.py` - GDPR compliance features

### 2. Integration Tests (`tests/integration/`)

**Purpose**: Test component interactions with real external services.

**Dependencies**: Docker, Docker Compose

**Services Tested**:
- PostgreSQL database with real schema
- Redis for rate limiting and caching
- SMTP server (MailHog) for email testing

**Setup**:
```bash
# Start test services
docker-compose -f infra/compose.test.yml up -d

# Run integration tests
pytest tests/integration/ -v -m integration

# Cleanup
docker-compose -f infra/compose.test.yml down -v
```

**Key Test Files**:
- `test_docker_integration.py` - Full stack integration
- `test_database_operations.py` - Complex database scenarios
- `test_messaging_integration.py` - Real email/SMS sending
- `test_performance_benchmarks.py` - Performance under load

### 3. End-to-End Tests (`tests/e2e/`)

**Purpose**: Test complete user workflows through the web interface.

**Technology**: Playwright (Chromium browser automation)

**Test Scenarios**:
- User authentication flows
- Collector management (CRUD operations)
- CSV import workflows
- Communication sending
- Dashboard navigation
- Responsive design testing
- Accessibility compliance

**Setup**:
```bash
# Install Playwright browsers
python -m playwright install chromium

# Run E2E tests
pytest tests/e2e/ -v -m e2e --headed  # With browser UI
pytest tests/e2e/ -v -m e2e           # Headless mode
```

**Key Test Files**:
- `test_dashboard_flows.py` - Main dashboard workflows
- `test_collector_management.py` - Collector CRUD operations
- `test_csv_import_e2e.py` - Complete CSV import flow
- `test_accessibility.py` - ARIA labels and keyboard navigation

### 4. Fuzz Tests (`tests/fuzz/`)

**Purpose**: Test system robustness with malformed, random, and malicious inputs.

**Focus Areas**:
- CSV import with invalid/malicious data
- Message template rendering with edge cases
- API input validation
- Security payload testing

**Key Test Files**:
- `test_csv_import_fuzz.py` - CSV parsing robustness
- `test_template_rendering_fuzz.py` - Template security and edge cases
- `test_api_fuzz.py` - API input validation
- `test_security_fuzz.py` - Security payload testing

**Example Run**:
```bash
# Run all fuzz tests
pytest tests/fuzz/ -v -m fuzz

# Run specific fuzz test with custom duration
pytest tests/fuzz/test_csv_import_fuzz.py -v --tb=short
```

## Coverage Requirements

### Target: ≥90% Combined Coverage

Coverage is measured across:
- **Line Coverage**: Percentage of code lines executed
- **Branch Coverage**: Percentage of conditional branches tested
- **Function Coverage**: Percentage of functions called

### Coverage Reports

Coverage reports are generated in multiple formats:

```bash
# HTML reports (browsable)
htmlcov/unit/index.html
htmlcov/integration/index.html
htmlcov/fuzz/index.html
htmlcov/e2e/index.html

# JSON reports (for CI/CD)
coverage_unit.json
coverage_integration.json
coverage_fuzz.json
coverage_e2e.json

# Terminal output
pytest --cov=src --cov-report=term-missing
```

### Coverage Configuration

Coverage settings in `pyproject.toml`:

```toml
[tool.coverage.run]
source = ["src"]
omit = [
    "*/tests/*",
    "*/migrations/*",
    "*/__pycache__/*"
]

[tool.coverage.report]
exclude_lines = [
    "pragma: no cover",
    "def __repr__",
    "raise NotImplementedError",
    "if __name__ == .__main__.:"
]
```

## Test Infrastructure

### Docker Test Environment

The `infra/compose.test.yml` provides:

- **PostgreSQL 15** - Test database with optimized settings
- **Redis 7** - Caching and rate limiting
- **MailHog** - SMTP testing server with web UI
- **Test Networks** - Isolated networking for tests

Services are configured for fast startup and teardown:

```yaml
# Fast PostgreSQL settings for testing
command: >
  postgres
  -c fsync=off
  -c synchronous_commit=off
  -c full_page_writes=off
```

### Fixtures and Test Data

Global fixtures in `conftest.py`:

```python
@pytest.fixture
def test_db_session():
    """Provides clean database session for each test"""

@pytest.fixture  
def sample_collector_data():
    """Provides realistic test data"""

@pytest.fixture
def mock_redis():
    """Mocked Redis for unit tests"""
```

### Test Markers

Tests are organized with pytest markers:

```python
@pytest.mark.unit          # Unit tests
@pytest.mark.integration   # Integration tests  
@pytest.mark.e2e          # End-to-end tests
@pytest.mark.fuzz         # Fuzz tests
@pytest.mark.slow         # Long-running tests
@pytest.mark.security     # Security-focused tests
@pytest.mark.performance  # Performance tests
```

Run specific markers:
```bash
pytest -m "unit and not slow"
pytest -m "integration or e2e"
pytest -m "security"
```

## Performance Testing

### Benchmarks

Performance tests ensure acceptable response times:

```python
@pytest.mark.performance
def test_collector_creation_performance(benchmark):
    result = benchmark(create_collector, test_data)
    assert result.duration < 0.1  # 100ms limit
```

### Load Testing

Integration tests include load scenarios:

```python
def test_concurrent_database_access():
    # Tests 20 concurrent database operations
    # Validates no deadlocks or data corruption
```

### Memory Testing  

Monitor memory usage during tests:

```python
@pytest.mark.memory
def test_large_csv_import_memory():
    # Import 10,000 records
    # Ensure memory usage stays under 512MB
```

## Security Testing

### Input Validation

Fuzz tests validate input handling:

```python
def test_sql_injection_prevention():
    malicious_inputs = ["'; DROP TABLE users; --", ...]
    for payload in malicious_inputs:
        # Verify payload is safely handled
```

### GDPR Compliance Testing

Specific tests for GDPR features:

```python
@pytest.mark.gdpr
def test_data_erasure_compliance():
    # Test complete data deletion
    # Verify audit trail creation
```

### Authentication Testing

E2E tests cover security scenarios:

```python
def test_session_timeout():
    # Login, clear cookies, verify redirect
    
def test_csrf_protection():
    # Verify CSRF tokens on all forms
```

## Continuous Integration

### GitHub Actions Workflow

```yaml
name: Test Suite
on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      
      - name: Install dependencies
        run: |
          pip install -r requirements_testing.txt
          
      - name: Run comprehensive tests
        run: |
          python scripts/run_tests.py
          
      - name: Upload coverage reports
        uses: codecov/codecov-action@v3
        with:
          files: coverage.xml
```

### Pre-commit Hooks

```yaml
# .pre-commit-config.yaml
repos:
  - repo: local
    hooks:
      - id: pytest-unit
        name: Unit Tests
        entry: pytest tests/unit/ --cov=src --cov-fail-under=90
        language: system
        pass_filenames: false
        always_run: true
```

## Troubleshooting

### Common Issues

1. **Docker Services Not Starting**
   ```bash
   # Check Docker status
   docker --version
   docker-compose --version
   
   # Manual service start
   docker-compose -f infra/compose.test.yml up -d
   ```

2. **Playwright Browsers Missing**
   ```bash
   # Install browsers
   python -m playwright install chromium
   
   # Verify installation
   python -m playwright --version
   ```

3. **Coverage Below Target**
   ```bash
   # Generate detailed coverage report
   pytest --cov=src --cov-report=html --cov-report=term-missing
   
   # Open htmlcov/index.html to see uncovered lines
   ```

4. **Database Connection Issues**
   ```bash
   # Check PostgreSQL container
   docker logs euro-coin-test-db
   
   # Test connection manually
   psql postgresql://test_user:test_password@localhost:5433/test_db
   ```

### Performance Issues

1. **Slow Test Execution**
   ```bash
   # Run tests in parallel
   pytest -n auto tests/unit/
   
   # Profile slow tests
   pytest --durations=10
   ```

2. **Memory Issues**
   ```bash
   # Monitor memory usage
   pytest --memory-profiler tests/
   
   # Limit test scope
   pytest tests/unit/test_specific.py
   ```

## Best Practices

### Writing Tests

1. **Use Descriptive Names**
   ```python
   def test_collector_creation_with_valid_data_succeeds():
       # Clear intent from function name
   ```

2. **Follow AAA Pattern**
   ```python
   def test_something():
       # Arrange
       test_data = create_test_data()
       
       # Act  
       result = function_under_test(test_data)
       
       # Assert
       assert result.success is True
   ```

3. **Test Edge Cases**
   ```python
   @pytest.mark.parametrize("invalid_input", [
       "", None, "x" * 1000, "<script>alert('xss')</script>"
   ])
   def test_input_validation(invalid_input):
       # Test boundary conditions
   ```

### Test Maintenance

1. **Keep Tests Fast**
   - Unit tests: < 1 second each
   - Integration tests: < 10 seconds each
   - E2E tests: < 30 seconds each

2. **Minimize Test Dependencies**
   - Use mocks for external services in unit tests
   - Make tests independent of each other
   - Clean up test data after each test

3. **Regular Test Review**
   - Remove obsolete tests
   - Update tests when requirements change
   - Refactor duplicated test code

## Reporting

### Test Results

The test runner generates comprehensive reports:

```json
{
  "timestamp": "2024-01-15T10:30:00",
  "overall_success": true,
  "combined_coverage": 92.5,
  "total_tests": 156,
  "summary": {
    "unit": {"success": true, "coverage": 94.2, "test_count": 89},
    "integration": {"success": true, "coverage": 91.8, "test_count": 34},
    "fuzz": {"success": true, "coverage": 88.5, "test_count": 23},
    "e2e": {"success": true, "coverage": 95.1, "test_count": 10}
  }
}
```

### Coverage Badge

Generate coverage badge for README:

```bash
coverage-badge -o coverage.svg
```

### Quality Metrics

Track quality metrics over time:
- Test execution time trends
- Coverage percentage history  
- Failure rate analysis
- Performance benchmark results

## Resources

- [pytest Documentation](https://docs.pytest.org/)
- [Playwright Testing](https://playwright.dev/python/)
- [Docker Compose Testing](https://docs.docker.com/compose/)
- [Coverage.py Documentation](https://coverage.readthedocs.io/)
- [GDPR Testing Guidelines](https://gdpr.eu/testing-compliance/)

## Support

For testing issues:
1. Check this documentation
2. Review test logs in `test_results.json`
3. Check coverage reports in `htmlcov/`
4. Consult team testing guidelines
5. Create issue with test failure details

