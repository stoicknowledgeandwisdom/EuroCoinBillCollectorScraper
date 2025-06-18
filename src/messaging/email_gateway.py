"""
Email Gateway with SMTP and DKIM Support
========================================

Provides email messaging capabilities with:
- SMTP support for multiple providers
- DKIM signature for email authentication
- HTML and plain text email support
- Attachment handling
- Bounce/reply tracking
"""

import smtplib
import email
import imaplib
import asyncio
import ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email.mime.image import MIMEImage
from email import encoders
from email.header import decode_header
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import logging
import os
import base64

try:
    import dkim
    DKIM_AVAILABLE = True
except ImportError:
    dkim = None
    DKIM_AVAILABLE = False

from .base_gateway import BaseGateway, Message, MessageResponse, MessageType, QuotaInfo
from .rate_limiter import rate_limit

logger = logging.getLogger(__name__)

class EmailGateway(BaseGateway):
    """
    Email messaging gateway with SMTP and DKIM support.
    
    Supports multiple email providers and includes DKIM signing for authentication.
    """
    
    REQUIRED_CONFIG = ['smtp_host', 'smtp_port', 'username', 'password', 'from_email']
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize email gateway.
        
        Required config:
        - smtp_host: SMTP server hostname
        - smtp_port: SMTP server port (587 for TLS, 465 for SSL, 25 for plain)
        - username: SMTP username
        - password: SMTP password  
        - from_email: Default sender email address
        
        Optional config:
        - use_tls: Enable TLS (default True)
        - dkim_private_key: DKIM private key for signing
        - dkim_selector: DKIM selector
        - dkim_domain: DKIM domain
        - imap_host: IMAP server for fetching replies
        - imap_port: IMAP server port (default 993)
        """
        super().__init__(config)
        
        if not self.validate_config(self.REQUIRED_CONFIG):
            raise ValueError("Missing required email configuration")
            
        self.smtp_host = config['smtp_host']
        self.smtp_port = config['smtp_port']
        self.username = config['username']
        self.password = config['password']
        self.from_email = config['from_email']
        self.use_tls = config.get('use_tls', True)
        
        # DKIM configuration
        self.dkim_private_key = config.get('dkim_private_key')
        self.dkim_selector = config.get('dkim_selector')
        self.dkim_domain = config.get('dkim_domain')
        
        # IMAP configuration for reply fetching
        self.imap_host = config.get('imap_host')
        self.imap_port = config.get('imap_port', 993)
        
        # Rate limiting quota tracking
        self._daily_sent = 0
        self._daily_reset = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        
    @rate_limit('email')
    async def send_message(self, message: Message) -> MessageResponse:
        """
        Send email message with optional DKIM signing.
        
        Args:
            message: Message object with email content
            
        Returns:
            MessageResponse with success status and message ID
        """
        try:
            # Create email message
            email_msg = await self._create_email_message(message)
            
            # Sign with DKIM if configured
            if self._dkim_configured():
                email_msg = self._sign_dkim(email_msg)
                
            # Send via SMTP
            message_id = await self._send_smtp(email_msg, message.recipient)
            
            self.log_operation("send_message", True, f"Sent to {message.recipient}")
            return MessageResponse(
                success=True,
                message_id=message_id,
                platform_response={'recipient': message.recipient}
            )
            
        except Exception as e:
            self.log_operation("send_message", False, str(e))
            return MessageResponse(
                success=False,
                error=f"Failed to send email: {str(e)}"
            )
            
    async def fetch_replies(self, message_id: Optional[str] = None,
                          since: Optional[datetime] = None) -> List[Message]:
        """
        Fetch email replies via IMAP.
        
        Args:
            message_id: Specific message ID to fetch replies for
            since: Fetch emails since this timestamp
            
        Returns:
            List of Message objects representing email replies
        """
        if not self.imap_host:
            self.logger.warning("IMAP not configured, cannot fetch replies")
            return []
            
        try:
            replies = await self._fetch_imap_messages(message_id, since)
            self.log_operation("fetch_replies", True, f"Fetched {len(replies)} replies")
            return replies
            
        except Exception as e:
            self.log_operation("fetch_replies", False, str(e))
            return []
            
    async def get_quota(self) -> QuotaInfo:
        """
        Get email sending quota information.
        
        Most email providers have daily limits:
        - Gmail: 500/day for free accounts, 2000/day for paid
        - SendGrid: Based on plan
        - Custom SMTP: Usually 500-1000/day
        
        Returns:
            QuotaInfo with remaining daily quota
        """
        # Reset daily counter if new day
        now = datetime.now()
        if now.date() > self._daily_reset.date():
            self._daily_sent = 0
            self._daily_reset = now.replace(hour=0, minute=0, second=0, microsecond=0)
            
        # Default daily limit (can be overridden in config)
        daily_limit = self.config.get('daily_limit', 500)
        remaining = max(0, daily_limit - self._daily_sent)
        
        return QuotaInfo(
            remaining=remaining,
            total=daily_limit,
            reset_time=self._daily_reset + timedelta(days=1),
            time_window="day"
        )
        
    async def _create_email_message(self, message: Message) -> MIMEMultipart:
        """Create MIME email message from Message object."""
        msg = MIMEMultipart('alternative')
        
        # Headers
        msg['From'] = self.from_email
        msg['To'] = message.recipient
        msg['Subject'] = message.subject or "Message"
        msg['Message-ID'] = email.utils.make_msgid()
        msg['Date'] = email.utils.formatdate(localtime=True)
        
        # Body content
        if message.message_type == MessageType.TEXT:
            # Plain text
            text_part = MIMEText(message.content, 'plain', 'utf-8')
            msg.attach(text_part)
            
            # If content looks like HTML, also add HTML version
            if '<html>' in message.content.lower() or '<p>' in message.content.lower():
                html_part = MIMEText(message.content, 'html', 'utf-8')
                msg.attach(html_part)
        else:
            # Default to plain text for other types
            text_part = MIMEText(message.content, 'plain', 'utf-8')
            msg.attach(text_part)
            
        # Attachments
        if message.attachments:
            await self._add_attachments(msg, message.attachments)
            
        return msg
        
    async def _add_attachments(self, msg: MIMEMultipart, attachments: List[str]):
        """Add file attachments to email message."""
        for file_path in attachments:
            try:
                if not os.path.exists(file_path):
                    self.logger.warning(f"Attachment not found: {file_path}")
                    continue
                    
                with open(file_path, 'rb') as attachment:
                    # Determine MIME type based on extension
                    filename = os.path.basename(file_path)
                    ext = os.path.splitext(filename)[1].lower()
                    
                    if ext in ['.jpg', '.jpeg', '.png', '.gif']:
                        part = MIMEImage(attachment.read())
                    else:
                        part = MIMEBase('application', 'octet-stream')
                        part.set_payload(attachment.read())
                        encoders.encode_base64(part)
                        
                    part.add_header(
                        'Content-Disposition',
                        f'attachment; filename= {filename}'
                    )
                    msg.attach(part)
                    
            except Exception as e:
                self.logger.error(f"Failed to attach file {file_path}: {e}")
                
    def _dkim_configured(self) -> bool:
        """Check if DKIM is properly configured."""
        return (DKIM_AVAILABLE and 
                self.dkim_private_key and 
                self.dkim_selector and 
                self.dkim_domain)
                
    def _sign_dkim(self, message: MIMEMultipart) -> MIMEMultipart:
        """Sign email message with DKIM."""
        if not self._dkim_configured():
            return message
            
        try:
            # Convert message to bytes
            message_bytes = message.as_bytes()
            
            # Sign with DKIM
            signature = dkim.sign(
                message_bytes,
                self.dkim_selector.encode(),
                self.dkim_domain.encode(),
                self.dkim_private_key.encode(),
                include_headers=[b'From', b'To', b'Subject', b'Date', b'Message-ID']
            )
            
            # Add DKIM signature header
            signature_header = signature.decode().split(':', 1)[1].strip()
            message['DKIM-Signature'] = signature_header
            
            self.logger.debug("Email signed with DKIM")
            
        except Exception as e:
            self.logger.error(f"DKIM signing failed: {e}")
            
        return message
        
    async def _send_smtp(self, message: MIMEMultipart, recipient: str) -> str:
        """Send email via SMTP."""
        def _send_sync():
            # Create SMTP connection
            if self.smtp_port == 465:
                # SSL
                server = smtplib.SMTP_SSL(self.smtp_host, self.smtp_port)
            else:
                # TLS or plain
                server = smtplib.SMTP(self.smtp_host, self.smtp_port)
                if self.use_tls:
                    server.starttls()
                    
            # Authenticate
            server.login(self.username, self.password)
            
            # Send message
            text = message.as_string()
            server.sendmail(self.from_email, recipient, text)
            server.quit()
            
            return message['Message-ID']
            
        # Run in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        message_id = await loop.run_in_executor(None, _send_sync)
        
        # Update quota counter
        self._daily_sent += 1
        
        return message_id
        
    async def _fetch_imap_messages(self, message_id: Optional[str] = None,
                                 since: Optional[datetime] = None) -> List[Message]:
        """Fetch messages from IMAP server."""
        def _fetch_sync():
            # Connect to IMAP
            if self.imap_port == 993:
                mail = imaplib.IMAP4_SSL(self.imap_host, self.imap_port)
            else:
                mail = imaplib.IMAP4(self.imap_host, self.imap_port)
                
            # Login
            mail.login(self.username, self.password)
            mail.select('INBOX')
            
            # Build search criteria
            search_criteria = ['ALL']
            if since:
                date_str = since.strftime('%d-%b-%Y')
                search_criteria = ['SINCE', date_str]
                
            # Search for messages
            status, messages = mail.search(None, *search_criteria)
            if status != 'OK':
                return []
                
            message_list = []
            message_ids = messages[0].split()
            
            # Fetch recent messages (limit to 50)
            for msg_id in message_ids[-50:]:
                try:
                    status, msg_data = mail.fetch(msg_id, '(RFC822)')
                    if status != 'OK':
                        continue
                        
                    email_body = msg_data[0][1]
                    email_message = email.message_from_bytes(email_body)
                    
                    # Extract message details
                    subject = self._decode_header(email_message['Subject'])
                    sender = self._decode_header(email_message['From'])
                    date_str = email_message['Date']
                    
                    # Get message content
                    content = self._extract_email_content(email_message)
                    
                    message_list.append(Message(
                        content=content,
                        message_type=MessageType.TEXT,
                        recipient=sender,
                        subject=subject,
                        metadata={
                            'date': date_str,
                            'message_id': email_message['Message-ID']
                        }
                    ))
                    
                except Exception as e:
                    self.logger.error(f"Error processing email {msg_id}: {e}")
                    continue
                    
            mail.close()
            mail.logout()
            return message_list
            
        # Run in thread pool
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, _fetch_sync)
        
    def _decode_header(self, header: str) -> str:
        """Decode email header."""
        if not header:
            return ""
            
        decoded_fragments = decode_header(header)
        header_text = ""
        
        for fragment, encoding in decoded_fragments:
            if isinstance(fragment, bytes):
                if encoding:
                    fragment = fragment.decode(encoding)
                else:
                    fragment = fragment.decode('utf-8', errors='ignore')
            header_text += fragment
            
        return header_text
        
    def _extract_email_content(self, email_message) -> str:
        """Extract text content from email message."""
        content = ""
        
        if email_message.is_multipart():
            for part in email_message.walk():
                content_type = part.get_content_type()
                content_disposition = str(part.get('Content-Disposition'))
                
                # Skip attachments
                if 'attachment' in content_disposition:
                    continue
                    
                if content_type == 'text/plain':
                    try:
                        payload = part.get_payload(decode=True)
                        if payload:
                            content += payload.decode('utf-8', errors='ignore')
                    except Exception:
                        pass
        else:
            try:
                payload = email_message.get_payload(decode=True)
                if payload:
                    content = payload.decode('utf-8', errors='ignore')
            except Exception:
                pass
                
        return content.strip()

