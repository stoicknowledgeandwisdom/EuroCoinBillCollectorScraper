"""
eBay Gateway using Buy/Sell API
===============================

Provides eBay marketplace messaging capabilities through eBay's Buy and Sell APIs.
Supports:
- Member-to-member messaging
- Item inquiry messaging
- Order-related messaging
- Message thread management
- Attachment handling
"""

import aiohttp
import asyncio
import json
import base64
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import logging

from .base_gateway import BaseGateway, Message, MessageResponse, MessageType, QuotaInfo
from .rate_limiter import rate_limit

logger = logging.getLogger(__name__)

class EbayGateway(BaseGateway):
    """
    eBay messaging gateway using eBay Buy/Sell APIs.
    
    Requires:
    - eBay Developer account
    - OAuth 2.0 application credentials
    - User access token for messaging operations
    """
    
    REQUIRED_CONFIG = ['access_token', 'app_id']
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize eBay gateway.
        
        Required config:
        - access_token: eBay OAuth 2.0 access token
        - app_id: eBay Application ID
        
        Optional config:
        - environment: eBay environment ('sandbox' or 'production')
        - marketplace_id: eBay marketplace ID (default EBAY_US)
        - refresh_token: OAuth refresh token for token renewal
        """
        super().__init__(config)
        
        if not self.validate_config(self.REQUIRED_CONFIG):
            raise ValueError("Missing required eBay configuration")
            
        self.access_token = config['access_token']
        self.app_id = config['app_id']
        self.environment = config.get('environment', 'production')
        self.marketplace_id = config.get('marketplace_id', 'EBAY_US')
        self.refresh_token = config.get('refresh_token')
        
        # Set base URLs based on environment
        if self.environment == 'sandbox':
            self.base_url = "https://api.sandbox.ebay.com"
        else:
            self.base_url = "https://api.ebay.com"
            
        # Track API usage
        self._api_calls = 0
        self._reset_time = datetime.now() + timedelta(days=1)
        
    @rate_limit('ebay')
    async def send_message(self, message: Message) -> MessageResponse:
        """
        Send eBay message.
        
        Message types supported:
        - TEXT: Plain text message
        - DOCUMENT: Document attachment (limited support)
        
        Args:
            message: Message object with content and recipient
            
        Returns:
            MessageResponse with success status and eBay response
        """
        try:
            if not message.recipient:
                raise ValueError("Recipient member ID required for eBay message")
                
            if message.message_type == MessageType.TEXT:
                response = await self._send_member_message(message)
            elif message.message_type == MessageType.DOCUMENT:
                response = await self._send_message_with_attachment(message)
            else:
                return MessageResponse(
                    success=False,
                    error=f"Unsupported message type: {message.message_type}"
                )
                
            message_id = response.get('messageId', '')
            
            self.log_operation("send_message", True, f"eBay message ID: {message_id}")
            return MessageResponse(
                success=True,
                message_id=message_id,
                platform_response=response
            )
            
        except Exception as e:
            self.log_operation("send_message", False, str(e))
            return MessageResponse(
                success=False,
                error=f"Failed to send eBay message: {str(e)}"
            )
            
    async def fetch_replies(self, message_id: Optional[str] = None,
                          since: Optional[datetime] = None) -> List[Message]:
        """
        Fetch eBay messages and replies.
        
        Args:
            message_id: Specific message thread ID to fetch
            since: Fetch messages since this timestamp
            
        Returns:
            List of Message objects representing eBay messages
        """
        try:
            if message_id:
                # Fetch specific message thread
                messages = await self._fetch_message_thread(message_id)
            else:
                # Fetch all recent messages
                messages = await self._fetch_all_messages(since)
                
            self.log_operation("fetch_replies", True, f"Fetched {len(messages)} messages")
            return messages
            
        except Exception as e:
            self.log_operation("fetch_replies", False, str(e))
            return []
            
    async def get_quota(self) -> QuotaInfo:
        """
        Get eBay API quota information.
        
        eBay limits vary by endpoint:
        - Member messaging: 5000 calls per day
        - Buy API: 100,000 calls per day
        - Sell API: 5,000 calls per day
        
        Returns:
            QuotaInfo with current usage and limits
        """
        try:
            # Reset daily counter
            now = datetime.now()
            if now.date() > self._reset_time.date():
                self._api_calls = 0
                self._reset_time = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
                
            # eBay typically allows 5000 messaging calls per day
            daily_limit = self.config.get('daily_limit', 5000)
            remaining = max(0, daily_limit - self._api_calls)
            
            return QuotaInfo(
                remaining=remaining,
                total=daily_limit,
                reset_time=self._reset_time,
                time_window="day"
            )
            
        except Exception as e:
            self.logger.error(f"Failed to get eBay quota: {e}")
            return QuotaInfo(
                remaining=5000,
                total=5000,
                reset_time=self._reset_time,
                time_window="day"
            )
            
    async def _send_member_message(self, message: Message) -> Dict[str, Any]:
        """Send a message to an eBay member."""
        endpoint = f"{self.base_url}/post-order/v2/inquiry"
        
        # Determine inquiry type based on metadata
        inquiry_type = "GENERAL"
        if message.metadata:
            inquiry_type = message.metadata.get('inquiry_type', 'GENERAL')
            
        payload = {
            'inquiryType': inquiry_type,
            'recipientId': message.recipient,
            'subject': message.subject or "Message",
            'text': message.content
        }
        
        # Add item ID if this is an item-related inquiry
        if message.metadata and 'item_id' in message.metadata:
            payload['itemId'] = message.metadata['item_id']
            
        # Add transaction ID if this is order-related
        if message.metadata and 'transaction_id' in message.metadata:
            payload['transactionId'] = message.metadata['transaction_id']
            
        return await self._make_api_request('POST', endpoint, json_data=payload)
        
    async def _send_message_with_attachment(self, message: Message) -> Dict[str, Any]:
        """Send a message with document attachment."""
        if not message.attachments:
            raise ValueError("Document message requires attachments")
            
        # First, upload the attachment
        attachment_id = await self._upload_attachment(message.attachments[0])
        
        # Then send message with attachment reference
        endpoint = f"{self.base_url}/post-order/v2/inquiry"
        
        payload = {
            'inquiryType': 'GENERAL',
            'recipientId': message.recipient,
            'subject': message.subject or "Message with attachment",
            'text': message.content,
            'attachments': [
                {
                    'attachmentId': attachment_id,
                    'fileName': message.metadata.get('filename', 'attachment')
                }
            ]
        }
        
        return await self._make_api_request('POST', endpoint, json_data=payload)
        
    async def _upload_attachment(self, file_path: str) -> str:
        """Upload an attachment and return the attachment ID."""
        endpoint = f"{self.base_url}/post-order/v2/inquiry/upload_attachment"
        
        if not file_path.startswith(('http://', 'https://')):
            # Local file upload
            import os
            if not os.path.exists(file_path):
                raise FileNotFoundError(f"Attachment file not found: {file_path}")
                
            form_data = aiohttp.FormData()
            with open(file_path, 'rb') as f:
                form_data.add_field('file', f, filename=os.path.basename(file_path))
                
                response = await self._make_api_request('POST', endpoint, form_data=form_data)
                return response.get('attachmentId', '')
        else:
            # URL-based attachment (not typically supported by eBay)
            raise ValueError("eBay does not support URL-based attachments")
            
    async def _fetch_message_thread(self, message_id: str) -> List[Message]:
        """Fetch messages from a specific thread."""
        endpoint = f"{self.base_url}/post-order/v2/inquiry/{message_id}"
        
        response = await self._make_api_request('GET', endpoint)
        
        messages = []
        for msg in response.get('inquiryDetails', []):
            messages.append(self._parse_ebay_message(msg))
            
        return messages
        
    async def _fetch_all_messages(self, since: Optional[datetime] = None) -> List[Message]:
        """Fetch all recent messages."""
        endpoint = f"{self.base_url}/post-order/v2/inquiry/search"
        
        params = {
            'limit': 50,
            'marketplace_ids': self.marketplace_id
        }
        
        # Add date filter if provided
        if since:
            params['creation_date_range_from'] = since.isoformat()
            
        response = await self._make_api_request('GET', endpoint, params=params)
        
        messages = []
        for inquiry in response.get('inquiries', []):
            for msg in inquiry.get('inquiryDetails', []):
                messages.append(self._parse_ebay_message(msg, inquiry))
                
        return messages
        
    def _parse_ebay_message(self, msg_data: Dict[str, Any], 
                           inquiry_data: Optional[Dict[str, Any]] = None) -> Message:
        """Parse eBay message data into our Message format."""
        content = msg_data.get('text', '')
        sender_id = msg_data.get('author', '')
        
        # Extract subject from inquiry if available
        subject = ""
        if inquiry_data:
            subject = inquiry_data.get('subject', '')
            
        # Handle attachments
        attachments = []
        for attachment in msg_data.get('attachments', []):
            attachments.append(attachment.get('attachmentId', ''))
            
        return Message(
            content=content,
            message_type=MessageType.DOCUMENT if attachments else MessageType.TEXT,
            recipient=sender_id,
            subject=subject,
            attachments=attachments if attachments else None,
            metadata={
                'message_id': msg_data.get('messageId', ''),
                'inquiry_id': inquiry_data.get('inquiryId', '') if inquiry_data else '',
                'creation_date': msg_data.get('creationDate', ''),
                'author': sender_id,
                'item_id': inquiry_data.get('itemId', '') if inquiry_data else '',
                'transaction_id': inquiry_data.get('transactionId', '') if inquiry_data else '',
                'inquiry_type': inquiry_data.get('inquiryType', '') if inquiry_data else '',
                'platform': 'ebay'
            }
        )
        
    async def _make_api_request(self, method: str, url: str,
                              params: Optional[Dict] = None,
                              json_data: Optional[Dict] = None,
                              form_data: Optional[aiohttp.FormData] = None) -> Dict[str, Any]:
        """Make HTTP request to eBay API."""
        self._api_calls += 1
        
        headers = {
            'Authorization': f'Bearer {self.access_token}',
            'Content-Type': 'application/json',
            'X-EBAY-C-MARKETPLACE-ID': self.marketplace_id
        }
        
        # Remove Content-Type for form data uploads
        if form_data:
            del headers['Content-Type']
            
        async with aiohttp.ClientSession() as session:
            kwargs = {'headers': headers}
            
            if method == 'GET':
                kwargs['params'] = params
            elif form_data:
                kwargs['data'] = form_data
            else:
                kwargs['json'] = json_data
                
            async with session.request(method, url, **kwargs) as response:
                if response.status in [200, 201]:
                    try:
                        return await response.json()
                    except Exception:
                        # Some eBay endpoints return plain text
                        text_response = await response.text()
                        return {'response': text_response}
                else:
                    error_text = await response.text()
                    raise Exception(f"eBay API Error {response.status}: {error_text}")
                    
    async def get_member_info(self, member_id: str) -> Dict[str, Any]:
        """
        Get information about an eBay member.
        
        Args:
            member_id: eBay member ID
            
        Returns:
            Member information dictionary
        """
        try:
            endpoint = f"{self.base_url}/commerce/identity/v1/user/{member_id}"
            
            return await self._make_api_request('GET', endpoint)
            
        except Exception as e:
            self.logger.error(f"Failed to get member info: {e}")
            return {}
            
    async def get_item_details(self, item_id: str) -> Dict[str, Any]:
        """
        Get details about an eBay item.
        
        Args:
            item_id: eBay item ID
            
        Returns:
            Item details dictionary
        """
        try:
            endpoint = f"{self.base_url}/buy/browse/v1/item/{item_id}"
            
            return await self._make_api_request('GET', endpoint)
            
        except Exception as e:
            self.logger.error(f"Failed to get item details: {e}")
            return {}
            
    async def search_items(self, query: str, category_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Search for eBay items.
        
        Args:
            query: Search query string
            category_id: Optional category ID to filter results
            
        Returns:
            List of item summary dictionaries
        """
        try:
            endpoint = f"{self.base_url}/buy/browse/v1/item_summary/search"
            
            params = {
                'q': query,
                'limit': 50
            }
            
            if category_id:
                params['category_ids'] = category_id
                
            response = await self._make_api_request('GET', endpoint, params=params)
            return response.get('itemSummaries', [])
            
        except Exception as e:
            self.logger.error(f"Failed to search items: {e}")
            return []
            
    async def refresh_access_token(self) -> bool:
        """
        Refresh the OAuth access token using refresh token.
        
        Returns:
            True if successful, False otherwise
        """
        if not self.refresh_token:
            self.logger.error("No refresh token available")
            return False
            
        try:
            endpoint = "https://api.ebay.com/identity/v1/oauth2/token"
            
            # Prepare OAuth refresh request
            client_credentials = f"{self.app_id}:{self.config.get('app_secret', '')}"
            auth_header = base64.b64encode(client_credentials.encode()).decode()
            
            headers = {
                'Authorization': f'Basic {auth_header}',
                'Content-Type': 'application/x-www-form-urlencoded'
            }
            
            data = {
                'grant_type': 'refresh_token',
                'refresh_token': self.refresh_token,
                'scope': 'https://api.ebay.com/oauth/api_scope'
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.post(endpoint, headers=headers, data=data) as response:
                    if response.status == 200:
                        token_data = await response.json()
                        self.access_token = token_data['access_token']
                        
                        # Update refresh token if provided
                        if 'refresh_token' in token_data:
                            self.refresh_token = token_data['refresh_token']
                            
                        return True
                    else:
                        error_text = await response.text()
                        self.logger.error(f"Failed to refresh token: {error_text}")
                        return False
                        
        except Exception as e:
            self.logger.error(f"Error refreshing access token: {e}")
            return False

