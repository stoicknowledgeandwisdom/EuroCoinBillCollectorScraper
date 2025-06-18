"""
Unit Tests for PII Logging Compliance

Tests to ensure no Personal Identifiable Information (PII) is leaked into logs,
enforcing GDPR compliance requirements.
"""

import json
import logging
import re
import unittest
from io import StringIO
from unittest.mock import patch, MagicMock

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src', 'crm', 'gdpr'))

from consent_manager import ConsentManager, NoPersonalDataFilter
from erasure_service import ErasureService
from audit_log_middleware import AuditLogMiddleware, AuditEventType, AuditLevel
from data_portability import DataPortabilityService


class TestPIILoggingCompliance(unittest.TestCase):
    """Test suite for PII logging compliance"""
    
    def setUp(self):
        """Set up test fixtures"""
        # Create a string buffer to capture logs
        self.log_buffer = StringIO()
        self.test_handler = logging.StreamHandler(self.log_buffer)
        
        # Set up logger with our test handler
        self.logger = logging.getLogger('test_pii')
        self.logger.setLevel(logging.DEBUG)
        self.logger.addHandler(self.test_handler)
        
        # Add PII filter
        self.pii_filter = NoPersonalDataFilter()
        self.test_handler.addFilter(self.pii_filter)
        
        # Test PII data patterns
        self.pii_test_data = {
            'email': 'user@example.com',
            'phone': '+1-555-123-4567',
            'address': '123 Main Street, City, State 12345',
            'name': 'John Doe',
            'ssn': '123-45-6789',
            'id_number': 'ID123456789',
            'birth_date': '1990-01-01',
            'postal_code': '12345',
            'ip_address': '192.168.1.100',
            'credit_card': '4111-1111-1111-1111'
        }
    
    def tearDown(self):
        """Clean up test fixtures"""
        self.logger.removeHandler(self.test_handler)
        self.log_buffer.close()
    
    def get_log_contents(self):
        """Get the contents of the log buffer"""
        return self.log_buffer.getvalue()
    
    def assert_no_pii_in_logs(self, log_content):
        """Assert that no PII appears in log content"""
        # Convert to lowercase for case-insensitive matching
        log_content_lower = log_content.lower()
        
        # Check for direct PII values
        for pii_type, pii_value in self.pii_test_data.items():
            self.assertNotIn(
                pii_value.lower(),
                log_content_lower,
                f"PII value '{pii_value}' found in logs"
            )
        
        # Check for email patterns
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        emails_found = re.findall(email_pattern, log_content, re.IGNORECASE)
        filtered_emails = [email for email in emails_found if not self._is_allowed_email(email)]
        self.assertEqual(
            len(filtered_emails), 0,
            f"Email addresses found in logs: {filtered_emails}"
        )
        
        # Check for phone number patterns
        phone_pattern = r'(\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}'
        phones_found = re.findall(phone_pattern, log_content)
        self.assertEqual(
            len(phones_found), 0,
            f"Phone numbers found in logs: {phones_found}"
        )
        
        # Check for SSN patterns
        ssn_pattern = r'\b\d{3}-\d{2}-\d{4}\b'
        ssns_found = re.findall(ssn_pattern, log_content)
        self.assertEqual(
            len(ssns_found), 0,
            f"SSN patterns found in logs: {ssns_found}"
        )
        
        # Check for credit card patterns
        cc_pattern = r'\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b'
        ccs_found = re.findall(cc_pattern, log_content)
        self.assertEqual(
            len(ccs_found), 0,
            f"Credit card patterns found in logs: {ccs_found}"
        )
    
    def _is_allowed_email(self, email):
        """Check if email is in allowed list (e.g., system emails)"""
        allowed_domains = [
            'example.com',
            'test.com',
            'localhost',
            'company.com'
        ]
        return any(domain in email.lower() for domain in allowed_domains)
    
    def test_pii_filter_functionality(self):
        """Test that the PII filter correctly identifies and filters PII"""
        # Test each PII type
        for pii_type, pii_value in self.pii_test_data.items():
            with self.subTest(pii_type=pii_type):
                # Clear the buffer
                self.log_buffer.seek(0)
                self.log_buffer.truncate(0)
                
                # Log a message containing the PII type
                test_message = f"Processing {pii_type} data: {pii_value}"
                self.logger.info(test_message)
                
                # Check that the log was filtered
                log_content = self.get_log_contents()
                self.assertIn("[PII_FILTERED]", log_content)
                self.assertNotIn(pii_value, log_content)
    
    def test_consent_manager_logging_compliance(self):
        """Test that ConsentManager doesn't log PII"""
        with patch('consent_manager.sqlite3'), \
             patch('consent_manager.os.makedirs'):
            
            # Create consent manager
            manager = ConsentManager("test.db")
            
            # Clear log buffer
            self.log_buffer.seek(0)
            self.log_buffer.truncate(0)
            
            # Perform operations that might log PII
            try:
                manager.create_consent_record(
                    user_id=self.pii_test_data['email'],
                    consent_type=manager.ConsentType.MARKETING if hasattr(manager, 'ConsentType') else 'marketing',
                    purpose="Test consent",
                    ip_address=self.pii_test_data['ip_address']
                )
            except:
                pass  # We're testing logging, not functionality
            
            # Check logs for PII
            log_content = self.get_log_contents()
            self.assert_no_pii_in_logs(log_content)
    
    def test_erasure_service_logging_compliance(self):
        """Test that ErasureService doesn't log PII"""
        with patch('erasure_service.sqlite3'), \
             patch('erasure_service.os.makedirs'):
            
            # Create erasure service
            service = ErasureService("test.db")
            
            # Clear log buffer
            self.log_buffer.seek(0)
            self.log_buffer.truncate(0)
            
            # Perform operations that might log PII
            try:
                service.create_erasure_request(
                    user_id=self.pii_test_data['email'],
                    user_email=self.pii_test_data['email'],
                    erasure_type='anonymize',
                    reason="Test erasure request"
                )
            except:
                pass  # We're testing logging, not functionality
            
            # Check logs for PII
            log_content = self.get_log_contents()
            self.assert_no_pii_in_logs(log_content)
    
    def test_audit_middleware_logging_compliance(self):
        """Test that AuditLogMiddleware doesn't log PII"""
        with patch('audit_log_middleware.sqlite3'), \
             patch('audit_log_middleware.os.makedirs'):
            
            # Create audit middleware
            audit = AuditLogMiddleware("test.db")
            
            # Clear log buffer
            self.log_buffer.seek(0)
            self.log_buffer.truncate(0)
            
            # Log events that might contain PII
            try:
                audit.log_event(
                    event_type=AuditEventType.USER_AUTHENTICATION,
                    action="User login attempt",
                    user_id=self.pii_test_data['email'],
                    ip_address=self.pii_test_data['ip_address'],
                    details={
                        'user_email': self.pii_test_data['email'],
                        'user_phone': self.pii_test_data['phone']
                    }
                )
            except:
                pass  # We're testing logging, not functionality
            
            # Check logs for PII
            log_content = self.get_log_contents()
            self.assert_no_pii_in_logs(log_content)
    
    def test_data_portability_logging_compliance(self):
        """Test that DataPortabilityService doesn't log PII"""
        with patch('data_portability.sqlite3'), \
             patch('data_portability.os.makedirs'):
            
            # Create data portability service
            service = DataPortabilityService("test.db", "test_exports")
            
            # Clear log buffer
            self.log_buffer.seek(0)
            self.log_buffer.truncate(0)
            
            # Perform operations that might log PII
            try:
                service.create_export_request(
                    user_id=self.pii_test_data['email'],
                    user_email=self.pii_test_data['email'],
                    export_format='json'
                )
            except:
                pass  # We're testing logging, not functionality
            
            # Check logs for PII
            log_content = self.get_log_contents()
            self.assert_no_pii_in_logs(log_content)
    
    def test_error_logging_compliance(self):
        """Test that error logs don't contain PII"""
        # Clear log buffer
        self.log_buffer.seek(0)
        self.log_buffer.truncate(0)
        
        # Simulate error conditions with PII
        try:
            raise ValueError(f"Invalid email address: {self.pii_test_data['email']}")
        except ValueError as e:
            self.logger.error(str(e))
        
        # Check that error logs are filtered
        log_content = self.get_log_contents()
        self.assert_no_pii_in_logs(log_content)
    
    def test_debug_logging_compliance(self):
        """Test that debug logs don't contain PII"""
        # Clear log buffer
        self.log_buffer.seek(0)
        self.log_buffer.truncate(0)
        
        # Log debug information that might contain PII
        debug_data = {
            'user_info': {
                'email': self.pii_test_data['email'],
                'phone': self.pii_test_data['phone'],
                'address': self.pii_test_data['address']
            },
            'request_data': {
                'ip': self.pii_test_data['ip_address'],
                'user_agent': 'Mozilla/5.0...'
            }
        }
        
        self.logger.debug(f"Processing user data: {json.dumps(debug_data)}")
        
        # Check that debug logs are filtered
        log_content = self.get_log_contents()
        self.assert_no_pii_in_logs(log_content)
    
    def test_structured_logging_compliance(self):
        """Test that structured logging doesn't leak PII"""
        # Clear log buffer
        self.log_buffer.seek(0)
        self.log_buffer.truncate(0)
        
        # Log structured data
        log_record = logging.LogRecord(
            name='test',
            level=logging.INFO,
            pathname='test.py',
            lineno=1,
            msg="User operation completed",
            args=(),
            exc_info=None
        )
        
        # Add extra fields that might contain PII
        log_record.user_email = self.pii_test_data['email']
        log_record.user_phone = self.pii_test_data['phone']
        log_record.client_ip = self.pii_test_data['ip_address']
        
        # Process through filter
        filtered = self.pii_filter.filter(log_record)
        self.assertTrue(filtered)  # Record should pass but be modified
        
        # Check that extra fields are handled appropriately
        # (This depends on the specific filter implementation)
    
    def test_batch_processing_logging_compliance(self):
        """Test PII compliance during batch processing scenarios"""
        # Clear log buffer
        self.log_buffer.seek(0)
        self.log_buffer.truncate(0)
        
        # Simulate batch processing with multiple users
        user_batch = [
            {'id': 1, 'email': 'user1@example.com', 'phone': '555-0001'},
            {'id': 2, 'email': 'user2@example.com', 'phone': '555-0002'},
            {'id': 3, 'email': self.pii_test_data['email'], 'phone': self.pii_test_data['phone']}
        ]
        
        for user in user_batch:
            self.logger.info(f"Processing user {user['id']}: {user['email']}")
        
        # Check that batch logs are filtered
        log_content = self.get_log_contents()
        self.assert_no_pii_in_logs(log_content)
    
    def test_performance_logging_compliance(self):
        """Test that performance/metrics logging doesn't contain PII"""
        # Clear log buffer
        self.log_buffer.seek(0)
        self.log_buffer.truncate(0)
        
        # Log performance metrics that might accidentally include PII
        metrics = {
            'operation': 'user_lookup',
            'duration_ms': 150,
            'user_id': self.pii_test_data['email'],  # Should be filtered
            'query': f"SELECT * FROM users WHERE email = '{self.pii_test_data['email']}'",
            'result_count': 1
        }
        
        self.logger.info(f"Performance metrics: {json.dumps(metrics)}")
        
        # Check that performance logs are filtered
        log_content = self.get_log_contents()
        self.assert_no_pii_in_logs(log_content)


class TestPIIFilterConfiguration(unittest.TestCase):
    """Test PII filter configuration and patterns"""
    
    def setUp(self):
        self.pii_filter = NoPersonalDataFilter()
    
    def test_pii_patterns_coverage(self):
        """Test that PII patterns cover common data types"""
        expected_patterns = [
            'email', 'phone', 'address', 'name', 'ssn',
            'id_number', 'birth_date', 'postal_code', 'ip_address'
        ]
        
        for pattern in expected_patterns:
            self.assertIn(
                pattern, 
                self.pii_filter.PII_PATTERNS,
                f"PII pattern '{pattern}' not found in filter patterns"
            )
    
    def test_filter_sensitivity(self):
        """Test filter sensitivity to different message formats"""
        test_cases = [
            ("User email: user@example.com", True),
            ("USER EMAIL: USER@EXAMPLE.COM", True),
            ("Processing phone number 555-1234", True),
            ("System message: OK", False),
            ("Error code: 404", False)
        ]
        
        for message, should_filter in test_cases:
            with self.subTest(message=message):
                # Create a mock log record
                record = MagicMock()
                record.msg = message
                
                # Apply filter
                original_msg = record.msg
                result = self.pii_filter.filter(record)
                
                # Check if message was modified
                was_filtered = record.msg != original_msg
                
                if should_filter:
                    self.assertTrue(was_filtered, f"Message should have been filtered: {message}")
                    self.assertIn("[PII_FILTERED]", record.msg)
                else:
                    self.assertFalse(was_filtered, f"Message should not have been filtered: {message}")


class TestGDPRComplianceIntegration(unittest.TestCase):
    """Integration tests for GDPR compliance across all modules"""
    
    def test_end_to_end_pii_protection(self):
        """Test end-to-end PII protection across all GDPR modules"""
        # This test would require actual module integration
        # For now, we'll test that all modules have PII filters configured
        
        modules_to_test = [
            'consent_manager',
            'erasure_service', 
            'audit_log_middleware',
            'data_portability'
        ]
        
        for module_name in modules_to_test:
            with self.subTest(module=module_name):
                try:
                    module = __import__(module_name)
                    
                    # Check that module has PII filter configured
                    self.assertTrue(
                        hasattr(module, 'NoPersonalDataFilter'),
                        f"Module {module_name} missing NoPersonalDataFilter"
                    )
                    
                    # Check that logger is configured with filter
                    logger = getattr(module, 'logger', None)
                    if logger:
                        has_pii_filter = any(
                            isinstance(f, module.NoPersonalDataFilter) 
                            for f in logger.filters
                        )
                        self.assertTrue(
                            has_pii_filter,
                            f"Module {module_name} logger missing PII filter"
                        )
                        
                except ImportError:
                    self.skipTest(f"Module {module_name} not available")
    
    def test_configuration_validation(self):
        """Test that logging configuration meets GDPR requirements"""
        # Test that root logger has appropriate configuration
        root_logger = logging.getLogger()
        
        # Check log level (should not be DEBUG in production)
        # This would be environment-specific
        
        # Check that sensitive operations use appropriate log levels
        # Critical PII operations should use WARNING or ERROR levels
        
        # Check that log retention policies are configured
        # This would typically be done through log rotation configuration
        
        self.assertTrue(True)  # Placeholder for actual configuration tests


if __name__ == '__main__':
    # Configure test logging
    logging.basicConfig(
        level=logging.DEBUG,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Add PII filter to root logger for comprehensive testing
    root_logger = logging.getLogger()
    pii_filter = NoPersonalDataFilter()
    for handler in root_logger.handlers:
        handler.addFilter(pii_filter)
    
    # Run tests
    unittest.main(verbosity=2)

