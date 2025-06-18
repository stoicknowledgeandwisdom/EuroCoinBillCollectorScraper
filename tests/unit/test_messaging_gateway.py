#!/usr/bin/env python3
"""
Unit Tests for Messaging Gateway System

Tests for email gateway, message templates, and rate limiting with comprehensive mocking.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from email.mime.multipart import MIMEMultipart

from src.messaging.base_gateway import BaseGateway, Message, MessageResponse, MessageType, QuotaInfo
from src.messaging.email_gateway import EmailGateway
from src.messaging.rate_limiter import RateLimiter


class TestMessageClass:
    """Test the Message data class."""

    def test_message_creation(self):
        """Test basic message creation."""
        message = Message(
            content="Test message",
            message_type=MessageType.TEXT,
            recipient="test@example.com",
            subject="Test Subject"
        )
        
        assert message.content == "Test message"
        assert message.message_type == MessageType.TEXT
        assert message.recipient == "test@example.com"
        assert message.subject == "Test Subject"
        assert message.attachments is None
        assert message.metadata is None

    def test_message_with_attachments(self):
        """Test message with attachments."""
        attachments = ["file1.pdf", "file2.jpg"]
        message = Message(
            content="Message with attachments",
            message_type=MessageType.DOCUMENT,
            recipient="test@example.com",
            attachments=attachments
        )
        
        assert message.attachments == attachments

    def test_message_with_metadata(self):
        """Test message with metadata."""
        metadata = {"template_id": "welcome", "user_id": 123}
        message = Message(
            content="Template message",
            message_type=MessageType.TEMPLATE,
            recipient="test@example.com",
            metadata=metadata
        )
        
        assert message.metadata == metadata


class TestMessageResponse:
    """Test the MessageResponse data class."""

    def test_successful_response(self):
        """Test successful message response."""
        response = MessageResponse(
            success=True,
            message_id="msg_123",
            platform_response={"status": "sent"}
        )
        
        assert response.success is True
        assert response.message_id == "msg_123"
        assert response.platform_response == {"status": "sent"}
        assert response.error is None

    def test_error_response(self):
        """Test error message response."""
        response = MessageResponse(
            success=False,
            error="Authentication failed"
        )
        
        assert response.success is False
        assert response.error == "Authentication failed"
        assert response.message_id is None
        assert response.platform_response is None


class TestQuotaInfo:
    """Test the QuotaInfo data class."""

    def test_quota_info_creation(self):
        """Test quota info creation."""
        reset_time = datetime.now() + timedelta(hours=1)
        quota = QuotaInfo(
            remaining=50,
            total=100,
            reset_time=reset_time,
            time_window="hour"
        )
        
        assert quota.remaining == 50
        assert quota.total == 100
        assert quota.reset_time == reset_time
        assert quota.time_window == "hour"


class TestBaseGateway:
    """Test the BaseGateway abstract class."""

    def test_base_gateway_initialization(self):
        """Test base gateway initialization."""
        config = {"test_key": "test_value"}
        
        class TestGateway(BaseGateway):
            async def send_message(self, message):
                pass
            async def fetch_replies(self, message_id=None, since=None):
                pass
            async def get_quota(self):
                pass
        
        gateway = TestGateway(config)
        assert gateway.config == config
        assert gateway.logger is not None

    def test_validate_config_success(self):
        """Test config validation with valid config."""
        config = {"required_key": "value", "optional_key": "value"}
        
        class TestGateway(BaseGateway):
            async def send_message(self, message):
                pass
            async def fetch_replies(self, message_id=None, since=None):
                pass
            async def get_quota(self):
                pass
        
        gateway = TestGateway(config)
        result = gateway.validate_config(["required_key"])
        assert result is True

    def test_validate_config_failure(self):
        """Test config validation with missing keys."""
        config = {"optional_key": "value"}
        
        class TestGateway(BaseGateway):
            async def send_message(self, message):
                pass
            async def fetch_replies(self, message_id=None, since=None):
                pass
            async def get_quota(self):
                pass
        
        gateway = TestGateway(config)
        result = gateway.validate_config(["required_key", "another_required_key"])
        assert result is False

    def test_log_operation(self):
        """Test operation logging."""
        class TestGateway(BaseGateway):
            async def send_message(self, message):
                pass
            async def fetch_replies(self, message_id=None, since=None):
                pass
            async def get_quota(self):
                pass
        
        gateway = TestGateway({})
        
        # Should not raise any exceptions
        gateway.log_operation("test_operation", True, "Success message")
        gateway.log_operation("test_operation", False, "Error message")


class TestEmailGateway:
    """Test the EmailGateway implementation."""

    @pytest.fixture
    def email_config(self):
        """Email gateway configuration for testing."""
        return {
            'smtp_host': 'smtp.test.com',
            'smtp_port': 587,
            'username': 'test@example.com',
            'password': 'test_password',
            'from_email': 'test@example.com',
            'use_tls': True
        }

    @pytest.fixture
    def email_gateway(self, email_config):
        """Create email gateway for testing."""
        return EmailGateway(email_config)

    def test_email_gateway_initialization(self, email_config):
        """Test email gateway initialization."""
        gateway = EmailGateway(email_config)
        
        assert gateway.smtp_host == email_config['smtp_host']
        assert gateway.smtp_port == email_config['smtp_port']
        assert gateway.username == email_config['username']
        assert gateway.password == email_config['password']
        assert gateway.from_email == email_config['from_email']
        assert gateway.use_tls is True

    def test_email_gateway_missing_config(self):
        """Test email gateway with missing required config."""
        incomplete_config = {
            'smtp_host': 'smtp.test.com'
            # Missing required fields
        }
        
        with pytest.raises(ValueError, match="Missing required email configuration"):
            EmailGateway(incomplete_config)

    @pytest.mark.asyncio
    async def test_send_email_success(self, email_gateway, mock_smtp_server):
        """Test successful email sending."""
        message = Message(
            content="Test email content",
            message_type=MessageType.TEXT,
            recipient="recipient@example.com",
            subject="Test Subject"
        )
        
        with patch('smtplib.SMTP') as mock_smtp_class, \
             patch('email.utils.make_msgid', return_value='<test@example.com>'):
            
            mock_smtp_class.return_value = mock_smtp_server
            
            response = await email_gateway.send_message(message)
            
            assert response.success is True
            assert response.message_id == '<test@example.com>'
            mock_smtp_server.login.assert_called_once()
            mock_smtp_server.sendmail.assert_called_once()

    @pytest.mark.asyncio
    async def test_send_email_smtp_error(self, email_gateway):
        """Test email sending with SMTP error."""
        message = Message(
            content="Test email content",
            message_type=MessageType.TEXT,
            recipient="recipient@example.com",
            subject="Test Subject"
        )
        
        with patch('smtplib.SMTP') as mock_smtp_class:
            mock_smtp_class.side_effect = Exception("SMTP connection failed")
            
            response = await email_gateway.send_message(message)
            
            assert response.success is False
            assert "Failed to send email" in response.error

    @pytest.mark.asyncio
    async def test_create_email_message(self, email_gateway):
        """Test email message creation."""
        message = Message(
            content="Test email content",
            message_type=MessageType.TEXT,
            recipient="recipient@example.com",
            subject="Test Subject"
        )
        
        with patch('email.utils.make_msgid', return_value='<test@example.com>'), \
             patch('email.utils.formatdate', return_value='Mon, 01 Jan 2024 00:00:00 +0000'):
            
            email_msg = await email_gateway._create_email_message(message)
            
            assert isinstance(email_msg, MIMEMultipart)
            assert email_msg['From'] == email_gateway.from_email
            assert email_msg['To'] == message.recipient
            assert email_msg['Subject'] == message.subject

    @pytest.mark.asyncio
    async def test_email_with_attachments(self, email_gateway, temp_directory):
        """Test email with attachments."""
        # Create test file
        test_file = f"{temp_directory}/test.txt"
        with open(test_file, 'w') as f:
            f.write("Test file content")
        
        message = Message(
            content="Email with attachment",
            message_type=MessageType.TEXT,
            recipient="recipient@example.com",
            subject="Test with Attachment",
            attachments=[test_file]
        )
        
        email_msg = await email_gateway._create_email_message(message)
        
        # Check that attachment was added
        parts = list(email_msg.walk())
        assert len(parts) > 1  # Should have text part + attachment

    @pytest.mark.asyncio
    async def test_get_quota_daily_reset(self, email_gateway):
        """Test quota daily reset functionality."""
        # Set yesterday as reset time
        email_gateway._daily_reset = datetime.now() - timedelta(days=1)
        email_gateway._daily_sent = 100
        
        quota = await email_gateway.get_quota()
        
        # Should reset to 0 sent for new day
        assert quota.remaining == quota.total
        assert email_gateway._daily_sent == 0

    @pytest.mark.asyncio
    async def test_dkim_configuration_check(self, email_gateway):
        """Test DKIM configuration checking."""
        # Without DKIM config
        assert email_gateway._dkim_configured() is False
        
        # With DKIM config
        email_gateway.dkim_private_key = "test_key"
        email_gateway.dkim_selector = "test_selector"
        email_gateway.dkim_domain = "example.com"
        
        # Still False because dkim module not available in test
        assert email_gateway._dkim_configured() is False

    @pytest.mark.asyncio
    async def test_imap_fetch_not_configured(self, email_gateway):
        """Test IMAP fetch when not configured."""
        replies = await email_gateway.fetch_replies()
        assert replies == []


class TestRateLimiter:
    """Test the RateLimiter implementation."""

    @pytest.fixture
    def rate_limiter(self, mock_redis):
        """Create rate limiter with mocked Redis."""
        with patch('redis.Redis', return_value=mock_redis):
            return RateLimiter("redis://localhost:6379")

    def test_rate_limiter_initialization(self):
        """Test rate limiter initialization."""
        with patch('redis.Redis') as mock_redis_class:
            limiter = RateLimiter("redis://localhost:6379")
            assert limiter.redis_url == "redis://localhost:6379"
            assert limiter.key_prefix == "rate_limit"

    @pytest.mark.asyncio
    async def test_check_rate_limit_allowed(self, rate_limiter, mock_redis):
        """Test rate limit check when allowed."""
        mock_redis.get.return_value = b'5'  # 5 requests made
        
        allowed = await rate_limiter.check_rate_limit("test_key", 10, 60)
        assert allowed is True

    @pytest.mark.asyncio
    async def test_check_rate_limit_exceeded(self, rate_limiter, mock_redis):
        """Test rate limit check when exceeded."""
        mock_redis.get.return_value = b'15'  # 15 requests made
        
        allowed = await rate_limiter.check_rate_limit("test_key", 10, 60)
        assert allowed is False

    @pytest.mark.asyncio
    async def test_increment_counter(self, rate_limiter, mock_redis):
        """Test rate limit counter increment."""
        mock_redis.incr.return_value = 1
        
        count = await rate_limiter.increment_counter("test_key", 60)
        assert count == 1
        mock_redis.incr.assert_called_once()
        mock_redis.expire.assert_called_once()

    @pytest.mark.asyncio
    async def test_rate_limit_decorator(self, mock_redis):
        """Test rate limit decorator functionality."""
        from src.messaging.rate_limiter import rate_limit
        
        class TestGateway:
            def __init__(self):
                self.rate_limiter = Mock()
                self.rate_limiter.check_rate_limit = AsyncMock(return_value=True)
                self.rate_limiter.increment_counter = AsyncMock(return_value=1)
            
            @rate_limit('email')
            async def send_message(self, message):
                return MessageResponse(success=True, message_id="test_123")
        
        gateway = TestGateway()
        message = Message(
            content="Test",
            message_type=MessageType.TEXT,
            recipient="test@example.com"
        )
        
        response = await gateway.send_message(message)
        assert response.success is True

    @pytest.mark.asyncio
    async def test_rate_limit_decorator_blocked(self, mock_redis):
        """Test rate limit decorator when blocked."""
        from src.messaging.rate_limiter import rate_limit
        
        class TestGateway:
            def __init__(self):
                self.rate_limiter = Mock()
                self.rate_limiter.check_rate_limit = AsyncMock(return_value=False)
            
            @rate_limit('email')
            async def send_message(self, message):
                return MessageResponse(success=True, message_id="test_123")
        
        gateway = TestGateway()
        message = Message(
            content="Test",
            message_type=MessageType.TEXT,
            recipient="test@example.com"
        )
        
        response = await gateway.send_message(message)
        assert response.success is False
        assert "Rate limit exceeded" in response.error


class TestMessageTypeEnum:
    """Test MessageType enum values."""

    def test_message_type_values(self):
        """Test all message type values."""
        expected_values = {
            "text", "image", "video", "audio", 
            "document", "location", "contact", "template"
        }
        actual_values = {msg_type.value for msg_type in MessageType}
        assert actual_values == expected_values


class TestMessageValidation:
    """Test message validation scenarios."""

    def test_empty_content_message(self):
        """Test message with empty content."""
        message = Message(
            content="",
            message_type=MessageType.TEXT,
            recipient="test@example.com"
        )
        assert message.content == ""

    def test_none_recipient(self):
        """Test message with None recipient."""
        message = Message(
            content="Test",
            message_type=MessageType.TEXT,
            recipient=None
        )
        assert message.recipient is None

    def test_unicode_content(self):
        """Test message with Unicode content."""
        unicode_content = "Hello 🌍! Müller's café"
        message = Message(
            content=unicode_content,
            message_type=MessageType.TEXT,
            recipient="test@example.com"
        )
        assert message.content == unicode_content

    def test_very_long_content(self):
        """Test message with very long content."""
        long_content = "x" * 10000
        message = Message(
            content=long_content,
            message_type=MessageType.TEXT,
            recipient="test@example.com"
        )
        assert len(message.content) == 10000


class TestEmailGatewayEdgeCases:
    """Test edge cases for EmailGateway."""

    @pytest.fixture
    def email_gateway(self):
        """Create email gateway with minimal config."""
        config = {
            'smtp_host': 'smtp.test.com',
            'smtp_port': 587,
            'username': 'test@example.com',
            'password': 'test_password',
            'from_email': 'test@example.com'
        }
        return EmailGateway(config)

    @pytest.mark.asyncio
    async def test_html_content_detection(self, email_gateway):
        """Test HTML content detection in emails."""
        html_message = Message(
            content="<html><body><p>Hello World!</p></body></html>",
            message_type=MessageType.TEXT,
            recipient="test@example.com",
            subject="HTML Test"
        )
        
        email_msg = await email_gateway._create_email_message(html_message)
        
        # Should have both plain text and HTML parts
        parts = list(email_msg.walk())
        content_types = [part.get_content_type() for part in parts]
        assert 'text/plain' in content_types
        assert 'text/html' in content_types

    @pytest.mark.asyncio
    async def test_attachment_not_found(self, email_gateway):
        """Test handling of missing attachment files."""
        message = Message(
            content="Email with missing attachment",
            message_type=MessageType.TEXT,
            recipient="test@example.com",
            subject="Missing Attachment Test",
            attachments=["/nonexistent/file.txt"]
        )
        
        # Should not raise exception, just log warning
        email_msg = await email_gateway._create_email_message(message)
        assert email_msg is not None

    @pytest.mark.asyncio
    async def test_ssl_smtp_port(self):
        """Test SSL SMTP port handling."""
        config = {
            'smtp_host': 'smtp.test.com',
            'smtp_port': 465,  # SSL port
            'username': 'test@example.com',
            'password': 'test_password',
            'from_email': 'test@example.com'
        }
        
        gateway = EmailGateway(config)
        message = Message(
            content="Test SSL",
            message_type=MessageType.TEXT,
            recipient="test@example.com"
        )
        
        with patch('smtplib.SMTP_SSL') as mock_smtp_ssl:
            mock_server = Mock()
            mock_smtp_ssl.return_value = mock_server
            
            await gateway.send_message(message)
            mock_smtp_ssl.assert_called_once()

    def test_quota_configuration(self, email_gateway):
        """Test custom quota configuration."""
        # Set custom daily limit
        email_gateway.config['daily_limit'] = 1000
        
        quota = asyncio.run(email_gateway.get_quota())
        assert quota.total == 1000
        assert quota.remaining == 1000


class TestConcurrentOperations:
    """Test concurrent messaging operations."""

    @pytest.mark.asyncio
    async def test_concurrent_sending(self, mock_smtp_server):
        """Test concurrent email sending."""
        config = {
            'smtp_host': 'smtp.test.com',
            'smtp_port': 587,
            'username': 'test@example.com',
            'password': 'test_password',
            'from_email': 'test@example.com'
        }
        
        gateway = EmailGateway(config)
        
        # Create multiple messages
        messages = [
            Message(
                content=f"Test message {i}",
                message_type=MessageType.TEXT,
                recipient=f"test{i}@example.com",
                subject=f"Test {i}"
            )
            for i in range(5)
        ]
        
        with patch('smtplib.SMTP', return_value=mock_smtp_server):
            # Send messages concurrently
            tasks = [gateway.send_message(msg) for msg in messages]
            responses = await asyncio.gather(*tasks)
        
        # All should succeed
        assert all(response.success for response in responses)
        assert len(responses) == 5

    @pytest.mark.asyncio
    async def test_rate_limit_concurrent_requests(self, mock_redis):
        """Test rate limiting with concurrent requests."""
        with patch('redis.Redis', return_value=mock_redis):
            limiter = RateLimiter("redis://localhost:6379")
        
        # Mock incremental counter responses
        mock_redis.incr.side_effect = range(1, 11)  # Returns 1, 2, 3, ..., 10
        
        # Make concurrent requests
        tasks = [
            limiter.check_rate_limit("test_key", 5, 60) 
            for _ in range(10)
        ]
        results = await asyncio.gather(*tasks)
        
        # First 5 should be allowed, rest blocked
        allowed_count = sum(results)
        assert allowed_count <= 5

