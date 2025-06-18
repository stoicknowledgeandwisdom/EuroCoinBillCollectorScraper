#!/usr/bin/env python3
"""
Global pytest configuration and fixtures.

This module provides shared test fixtures and configuration for all test modules.
It includes database setup, mocking utilities, and common test data.
"""

import asyncio
import os
import pytest
import tempfile
from datetime import datetime, timedelta
from typing import Generator, Dict, Any
from unittest.mock import Mock, AsyncMock, patch
from sqlmodel import SQLModel, Session, create_engine
from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.pool import StaticPool

# Import models to ensure they're registered
from src.crm.models import (
    Collector, Communication, PlatformPref, LeadScore, Country, Tag,
    CommunicationChannel, CommunicationDirection, CommunicationStatus,
    ConsentScope, LegalBasis
)


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def test_db_engine():
    """Create a test database engine with in-memory SQLite."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        echo=False
    )
    
    # Create all tables
    SQLModel.metadata.create_all(engine)
    
    yield engine
    
    # Cleanup
    SQLModel.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def test_db_session(test_db_engine):
    """Create a test database session."""
    with Session(test_db_engine) as session:
        yield session
        # Rollback any uncommitted changes
        session.rollback()


@pytest.fixture
def sample_collector_data():
    """Sample collector data for testing."""
    return {
        "name": "TestCollector",
        "country": "DE",
        "tags": ["euro_coins", "test"],
        "legal_basis": LegalBasis.LEGITIMATE_INTERESTS,
        "source_url": "https://test.example.com"
    }


@pytest.fixture
def sample_collector(test_db_session, sample_collector_data):
    """Create a sample collector in the test database."""
    collector = Collector(**sample_collector_data)
    test_db_session.add(collector)
    test_db_session.commit()
    test_db_session.refresh(collector)
    return collector


@pytest.fixture
def sample_communication_data():
    """Sample communication data for testing."""
    return {
        "channel": CommunicationChannel.EMAIL,
        "direction": CommunicationDirection.OUTBOUND,
        "body": "Test message",
        "status": CommunicationStatus.PENDING,
        "subject": "Test Subject"
    }


@pytest.fixture
def sample_communication(test_db_session, sample_collector, sample_communication_data):
    """Create a sample communication in the test database."""
    communication_data = sample_communication_data.copy()
    communication_data["collector_id"] = sample_collector.id
    
    communication = Communication(**communication_data)
    test_db_session.add(communication)
    test_db_session.commit()
    test_db_session.refresh(communication)
    return communication


@pytest.fixture
def mock_redis():
    """Mock Redis client for rate limiting tests."""
    redis_mock = Mock()
    redis_mock.get = Mock(return_value=None)
    redis_mock.set = Mock(return_value=True)
    redis_mock.incr = Mock(return_value=1)
    redis_mock.expire = Mock(return_value=True)
    redis_mock.delete = Mock(return_value=True)
    redis_mock.pipeline = Mock(return_value=redis_mock)
    redis_mock.execute = Mock(return_value=[True])
    return redis_mock


@pytest.fixture
def mock_smtp_server():
    """Mock SMTP server for email testing."""
    smtp_mock = Mock()
    smtp_mock.login = Mock()
    smtp_mock.sendmail = Mock()
    smtp_mock.quit = Mock()
    smtp_mock.starttls = Mock()
    return smtp_mock


@pytest.fixture
def mock_http_client():
    """Mock HTTP client for API testing."""
    http_mock = AsyncMock()
    http_mock.post = AsyncMock(return_value=Mock(
        status_code=200,
        json=Mock(return_value={"success": True, "id": "test_message_id"})
    ))
    http_mock.get = AsyncMock(return_value=Mock(
        status_code=200,
        json=Mock(return_value={"data": []})
    ))
    return http_mock


@pytest.fixture
def temp_directory():
    """Create a temporary directory for file-based tests."""
    with tempfile.TemporaryDirectory() as temp_dir:
        yield temp_dir


@pytest.fixture
def sample_csv_data():
    """Sample CSV data for import testing."""
    return """name,country,email,tags
John Collector,DE,john@example.com,"euro_coins,commemorative"
Maria Collector,ES,maria@example.com,"banknotes,vintage"
Pierre Collector,FR,pierre@example.com,"euro_coins,rare"
Anna Collector,IT,anna@example.com,"commemorative,modern"
"""


@pytest.fixture
def sample_csv_file(temp_directory, sample_csv_data):
    """Create a sample CSV file for testing."""
    csv_file_path = os.path.join(temp_directory, "test_collectors.csv")
    with open(csv_file_path, "w", encoding="utf-8") as f:
        f.write(sample_csv_data)
    return csv_file_path


@pytest.fixture
def sample_message_template():
    """Sample message template for testing."""
    return {
        "name": "welcome_template",
        "subject": "Welcome to Euro Coin Collection",
        "body": "Hello {name}, welcome to our collector community! We noticed you're interested in {tags}.",
        "channel": "email",
        "variables": ["name", "tags"],
        "language": "en"
    }


@pytest.fixture
def mock_environment_variables():
    """Mock environment variables for testing."""
    env_vars = {
        "DATABASE_URL": "sqlite:///:memory:",
        "REDIS_URL": "redis://localhost:6379/0",
        "EMAIL_HOST": "smtp.test.com",
        "EMAIL_PORT": "587",
        "EMAIL_USER": "test@example.com",
        "EMAIL_PASSWORD": "test_password",
        "SECRET_KEY": "test_secret_key_for_testing_only"
    }
    
    with patch.dict(os.environ, env_vars):
        yield env_vars


@pytest.fixture
def mock_scraper_response():
    """Mock scraper response data."""
    return {
        "url": "https://test-forum.com/collector123",
        "collector_data": {
            "name": "MockCollector",
            "country": "DE",
            "email": "mock@example.com",
            "tags": ["euro_coins", "modern"],
            "last_active": datetime.now().isoformat()
        },
        "posts": [
            {
                "title": "Looking for 2€ commemorative coins",
                "content": "I'm interested in collecting 2€ commemorative coins from all EU countries.",
                "date": (datetime.now() - timedelta(days=1)).isoformat()
            }
        ]
    }


@pytest.fixture
def fuzz_test_data():
    """Generate fuzz test data for stress testing."""
    import string
    import random
    
    def random_string(length: int = 10) -> str:
        return ''.join(random.choices(string.ascii_letters + string.digits, k=length))
    
    def random_email() -> str:
        username = random_string(8)
        domain = random_string(6)
        return f"{username}@{domain}.com"
    
    return {
        "random_string": random_string,
        "random_email": random_email,
        "invalid_emails": [
            "invalid",
            "@invalid.com",
            "user@",
            "user@@domain.com",
            "user@domain",
            "",
            None,
            123,
            []
        ],
        "invalid_countries": [
            "INVALID",
            "123",
            "",
            None,
            "DEU",  # Should be 2 chars
            "X"     # Too short
        ],
        "large_strings": [
            "x" * 1000,   # Large string
            "x" * 10000,  # Very large string
            "🔥" * 500,   # Unicode characters
        ]
    }


@pytest.fixture
def playwright_config():
    """Configuration for Playwright E2E tests."""
    return {
        "headless": True,
        "slow_mo": 0,
        "viewport": {"width": 1280, "height": 720},
        "timeout": 30000,
        "base_url": "http://localhost:8000",
        "browser_type": "chromium"
    }


@pytest.fixture
def docker_compose_config():
    """Docker Compose configuration for integration tests."""
    return {
        "compose_file": "infra/compose.test.yml",
        "services": ["database", "redis"],
        "timeout": 60,
        "health_check_interval": 2
    }


# Async fixtures for testing async code
@pytest.fixture
async def async_mock_gateway():
    """Mock gateway for async messaging tests."""
    gateway = AsyncMock()
    gateway.send_message = AsyncMock(return_value=Mock(
        success=True,
        message_id="test_123",
        platform_response={}
    ))
    gateway.fetch_replies = AsyncMock(return_value=[])
    gateway.get_quota = AsyncMock(return_value=Mock(
        remaining=100,
        total=1000,
        reset_time=datetime.now() + timedelta(hours=1)
    ))
    return gateway


# Performance testing fixtures
@pytest.fixture
def performance_timer():
    """Timer for performance testing."""
    import time
    
    class Timer:
        def __init__(self):
            self.start_time = None
            self.end_time = None
        
        def start(self):
            self.start_time = time.perf_counter()
        
        def stop(self):
            self.end_time = time.perf_counter()
        
        @property
        def elapsed(self):
            if self.start_time and self.end_time:
                return self.end_time - self.start_time
            return None
    
    return Timer()


# Security testing fixtures
@pytest.fixture
def security_test_payloads():
    """Common security test payloads."""
    return {
        "sql_injection": [
            "'; DROP TABLE collectors; --",
            "1' OR '1'='1",
            "UNION SELECT * FROM collectors",
            "<script>alert('xss')</script>"
        ],
        "xss_payloads": [
            "<script>alert('XSS')</script>",
            "javascript:alert('XSS')",
            "<img src=x onerror=alert('XSS')>",
            "';!--\"<XSS>=&{()}"
        ],
        "path_traversal": [
            "../../../etc/passwd",
            "..\\..\\..\\windows\\system32\\config\\sam",
            "%2e%2e%2f%2e%2e%2f%2e%2e%2f",
            "....//....//....//etc/passwd"
        ],
        "command_injection": [
            "; rm -rf /",
            "| cat /etc/passwd",
            "$(rm -rf /)",
            "`whoami`"
        ]
    }


# GDPR compliance testing fixtures
@pytest.fixture
def gdpr_test_data():
    """GDPR compliance test data."""
    return {
        "personal_data": {
            "name": "John Doe",
            "email": "john.doe@example.com",
            "phone": "+49123456789",
            "address": "123 Main St, Berlin, Germany",
            "ip_address": "192.168.1.1"
        },
        "consent_scenarios": [
            {"scope": ConsentScope.MARKETING, "granted": True},
            {"scope": ConsentScope.TRANSACTIONAL, "granted": True},
            {"scope": ConsentScope.ANALYTICS, "granted": False},
            {"scope": ConsentScope.ALL, "granted": False}
        ],
        "data_subject_rights": [
            "access",
            "rectification", 
            "erasure",
            "portability",
            "restriction",
            "objection"
        ]
    }


# Test data validation helpers
def validate_test_environment():
    """Validate that the test environment is properly configured."""
    required_dirs = ["tests", "src", "infra"]
    for directory in required_dirs:
        if not os.path.exists(directory):
            pytest.skip(f"Required directory '{directory}' not found")


# Pytest hooks
def pytest_configure(config):
    """Configure pytest with custom settings."""
    # Add custom markers
    config.addinivalue_line("markers", "fuzz: mark test as fuzz testing")
    config.addinivalue_line("markers", "e2e: mark test as end-to-end testing")
    config.addinivalue_line("markers", "performance: mark test as performance testing")
    config.addinivalue_line("markers", "docker: mark test as requiring Docker")


def pytest_collection_modifyitems(config, items):
    """Modify test collection to add markers based on file paths."""
    for item in items:
        # Add markers based on test file location
        if "integration" in str(item.fspath):
            item.add_marker(pytest.mark.integration)
        elif "unit" in str(item.fspath):
            item.add_marker(pytest.mark.unit)
        elif "e2e" in str(item.fspath):
            item.add_marker(pytest.mark.e2e)
        elif "fuzz" in str(item.fspath):
            item.add_marker(pytest.mark.fuzz)
        elif "security" in str(item.fspath):
            item.add_marker(pytest.mark.security)
        elif "gdpr" in str(item.fspath):
            item.add_marker(pytest.mark.gdpr)


# Session fixtures for expensive setup
@pytest.fixture(scope="session")
def test_data_setup():
    """Set up test data that persists across the test session."""
    validate_test_environment()
    return {
        "initialized": True,
        "start_time": datetime.now()
    }

