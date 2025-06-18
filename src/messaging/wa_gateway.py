"""
WhatsApp Cloud API Gateway
==========================

Provides WhatsApp Business messaging capabilities through Meta's Cloud API.
Supports:
- Text messages
- Media messages (images, videos, documents)
- Template messages
- Interactive messages (buttons, lists)
- Message status tracking
"""

import aiohttp
import asyncio
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import logging

from .base_gateway import BaseGateway, Message, MessageResponse, MessageType, QuotaInfo
from .rate_limiter import rate_limit

logger = logging.getLogger(__name__)

class WhatsAppGateway(BaseGateway):
    """
    WhatsApp Business messaging gateway using Meta Cloud API.
    
    Requires:
    - WhatsApp Business Account
    - Verified phone number
    - Meta access token with whatsapp_business_messaging permission
    """
    
    REQUIRED_CONFIG = ['access_token', 'phone_number_id']
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize WhatsApp gateway.
        
        Required config:
        - access_token: Meta access token
        - phone_number_id: WhatsApp Business phone number ID
        
        Optional config:
        - webhook_verify_token: Token for webhook verification
        - business_account_id: WhatsApp Business Account ID
        - api_version: Graph API version (default v18.0)
        """
        super().__init__(config)
        
        if not self.validate_config(self.REQUIRED_CONFIG):
            raise ValueError("Missing required WhatsApp configuration")
            
        self.access_token = config['access_token']
        self.phone_number_id = config['phone_number_id']
        self.webhook_verify_token = config.get('webhook_verify_token')
        self.business_account_id = config.get('business_account_id')
        self.api_version = config.get('api_version', 'v18.0')
        
        self.base_url = f"https://graph.facebook.com/{self.api_version}"
        
        # Track API usage
        self._api_calls = 0
        self._reset_time = datetime.now() + timedelta(days=1)
        
    @rate_limit('whatsapp')
    async def send_message(self, message: Message) -> MessageResponse:
        """
        Send WhatsApp message.
        
        Message types supported:
        - TEXT: Plain text or formatted message
        - IMAGE: Image with optional caption
        - VIDEO: Video with optional caption
        - DOCUMENT: Document file
        - AUDIO: Audio file
        - TEMPLATE: Template message (requires pre-approval)
        
        Args:
            message: Message object with content and recipient
            
        Returns:
            MessageResponse with success status and WhatsApp response
        """
        try:
            if not message.recipient:
                raise ValueError("Recipient phone number required")
                
            # Clean phone number (remove + and spaces)
            recipient = message.recipient.replace('+', '').replace(' ', '').replace('-', '')
            
            if message.message_type == MessageType.TEXT:
                response = await self._send_text_message(recipient, message)
            elif message.message_type == MessageType.TEMPLATE:
                response = await self._send_template_message(recipient, message)
            elif message.message_type in [MessageType.IMAGE, MessageType.VIDEO, MessageType.DOCUMENT, MessageType.AUDIO]:
                response = await self._send_media_message(recipient, message)
            else:
                return MessageResponse(
                    success=False,
                    error=f"Unsupported message type: {message.message_type}"
                )
                
            self.log_operation("send_message", True, f"WhatsApp response: {response.get('messages', [{}])[0].get('id')}")
            return MessageResponse(
                success=True,
                message_id=response.get('messages', [{}])[0].get('id'),
                platform_response=response
            )
            
        except Exception as e:
            self.log_operation("send_message", False, str(e))
            return MessageResponse(
                success=False,
                error=f"Failed to send WhatsApp message: {str(e)}"
            )
            
    async def fetch_replies(self, message_id: Optional[str] = None,
                          since: Optional[datetime] = None) -> List[Message]:
        """
        Fetch incoming WhatsApp messages.
        
        Note: WhatsApp Cloud API primarily works through webhooks.
        This method provides basic message retrieval capabilities.
        
        Args:
            message_id: Not applicable for WhatsApp
            since: Timestamp filter (limited support)
            
        Returns:
            List of Message objects from recent webhooks
        """
        try:
            # WhatsApp Cloud API doesn't provide a direct way to fetch messages
            # This would typically be handled through webhook storage
            self.logger.warning("WhatsApp fetch_replies requires webhook implementation")
            return []
            
        except Exception as e:
            self.log_operation("fetch_replies", False, str(e))
            return []
            
    async def get_quota(self) -> QuotaInfo:
        """
        Get WhatsApp messaging quota information.
        
        WhatsApp limits based on:
        - Conversations per 24 hours
        - Message templates approved
        - Business verification status
        
        Returns:
            QuotaInfo with messaging limits
        """
        try:
            # WhatsApp has complex tiered limits based on phone number quality rating
            # Basic limit: 1000 conversations per day for new numbers
            daily_limit = self.config.get('daily_conversation_limit', 1000)
            
            # Reset daily counter
            now = datetime.now()
            if now.date() > self._reset_time.date():
                self._api_calls = 0
                self._reset_time = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
                
            remaining = max(0, daily_limit - self._api_calls)
            
            return QuotaInfo(
                remaining=remaining,
                total=daily_limit,
                reset_time=self._reset_time,
                time_window="day"
            )
            
        except Exception as e:
            self.logger.error(f"Failed to get WhatsApp quota: {e}")
            return QuotaInfo(
                remaining=1000,
                total=1000,
                reset_time=self._reset_time,
                time_window="day"
            )
            
    async def _send_text_message(self, recipient: str, message: Message) -> Dict[str, Any]:
        """Send a text message."""
        endpoint = f"{self.base_url}/{self.phone_number_id}/messages"
        
        payload = {
            'messaging_product': 'whatsapp',
            'to': recipient,
            'type': 'text',
            'text': {
                'body': message.content
            }
        }
        
        # Add preview URL setting if specified
        if message.metadata and 'preview_url' in message.metadata:
            payload['text']['preview_url'] = message.metadata['preview_url']
            
        return await self._make_api_request('POST', endpoint, json_data=payload)
        
    async def _send_template_message(self, recipient: str, message: Message) -> Dict[str, Any]:
        """Send a template message."""
        if not message.metadata or 'template_name' not in message.metadata:
            raise ValueError("Template message requires template_name in metadata")
            
        endpoint = f"{self.base_url}/{self.phone_number_id}/messages"
        
        template_data = {
            'name': message.metadata['template_name'],
            'language': {
                'code': message.metadata.get('language_code', 'en')
            }
        }
        
        # Add template parameters if provided
        if 'parameters' in message.metadata:
            template_data['components'] = [
                {
                    'type': 'body',
                    'parameters': [
                        {'type': 'text', 'text': param} 
                        for param in message.metadata['parameters']
                    ]
                }
            ]
            
        payload = {
            'messaging_product': 'whatsapp',
            'to': recipient,
            'type': 'template',
            'template': template_data
        }
        
        return await self._make_api_request('POST', endpoint, json_data=payload)
        
    async def _send_media_message(self, recipient: str, message: Message) -> Dict[str, Any]:
        """Send a media message."""
        if not message.attachments:
            raise ValueError("Media message requires attachments")
            
        media_url = message.attachments[0]
        endpoint = f"{self.base_url}/{self.phone_number_id}/messages"
        
        # Determine media type
        media_type_map = {
            MessageType.IMAGE: 'image',
            MessageType.VIDEO: 'video',
            MessageType.DOCUMENT: 'document',
            MessageType.AUDIO: 'audio'
        }
        
        media_type = media_type_map.get(message.message_type, 'document')
        
        payload = {
            'messaging_product': 'whatsapp',
            'to': recipient,
            'type': media_type,
            media_type: {
                'link': media_url
            }
        }
        
        # Add caption for image/video
        if media_type in ['image', 'video'] and message.content:
            payload[media_type]['caption'] = message.content
            
        # Add filename for documents
        if media_type == 'document' and message.metadata and 'filename' in message.metadata:
            payload[media_type]['filename'] = message.metadata['filename']
            
        return await self._make_api_request('POST', endpoint, json_data=payload)
        
    async def _make_api_request(self, method: str, url: str,
                              params: Optional[Dict] = None,
                              json_data: Optional[Dict] = None) -> Dict[str, Any]:
        """Make HTTP request to WhatsApp Cloud API."""
        self._api_calls += 1
        
        headers = {
            'Authorization': f'Bearer {self.access_token}',
            'Content-Type': 'application/json'
        }
        
        async with aiohttp.ClientSession() as session:
            kwargs = {'headers': headers}
            
            if method == 'GET':
                kwargs['params'] = params
            else:
                kwargs['json'] = json_data
                
            async with session.request(method, url, **kwargs) as response:
                if response.status == 200:
                    result = await response.json()
                    
                    # Check for API errors
                    if 'error' in result:
                        error = result['error']
                        raise Exception(f"WhatsApp API Error: {error.get('message', 'Unknown error')}")
                        
                    return result
                else:
                    error_text = await response.text()
                    raise Exception(f"HTTP {response.status}: {error_text}")
                    
    async def verify_webhook(self, verify_token: str, challenge: str) -> Optional[str]:
        """
        Verify WhatsApp webhook subscription.
        
        Args:
            verify_token: Token sent by WhatsApp
            challenge: Challenge string to echo back
            
        Returns:
            Challenge string if verification successful, None otherwise
        """
        if self.webhook_verify_token and verify_token == self.webhook_verify_token:
            return challenge
        return None
        
    async def handle_webhook(self, webhook_data: Dict[str, Any]) -> List[Message]:
        """
        Process incoming webhook data from WhatsApp.
        
        Args:
            webhook_data: Webhook payload from WhatsApp
            
        Returns:
            List of Message objects from webhook events
        """
        messages = []
        
        try:
            for entry in webhook_data.get('entry', []):
                for change in entry.get('changes', []):
                    if change.get('field') == 'messages':
                        value = change.get('value', {})
                        
                        # Process incoming messages
                        for msg in value.get('messages', []):
                            sender = msg.get('from')
                            msg_type = msg.get('type', 'text')
                            timestamp = msg.get('timestamp')
                            
                            # Extract message content based on type
                            content = ""
                            message_type = MessageType.TEXT
                            attachments = []
                            
                            if msg_type == 'text':
                                content = msg.get('text', {}).get('body', '')
                            elif msg_type == 'image':
                                message_type = MessageType.IMAGE
                                image_data = msg.get('image', {})
                                content = image_data.get('caption', '')
                                if 'id' in image_data:
                                    attachments.append(image_data['id'])
                            elif msg_type == 'video':
                                message_type = MessageType.VIDEO
                                video_data = msg.get('video', {})
                                content = video_data.get('caption', '')
                                if 'id' in video_data:
                                    attachments.append(video_data['id'])
                            elif msg_type == 'document':
                                message_type = MessageType.DOCUMENT
                                doc_data = msg.get('document', {})
                                content = doc_data.get('filename', 'Document')
                                if 'id' in doc_data:
                                    attachments.append(doc_data['id'])
                            elif msg_type == 'audio':
                                message_type = MessageType.AUDIO
                                audio_data = msg.get('audio', {})
                                content = 'Voice message'
                                if 'id' in audio_data:
                                    attachments.append(audio_data['id'])
                                    
                            message = Message(
                                content=content,
                                message_type=message_type,
                                recipient=sender,
                                attachments=attachments if attachments else None,
                                metadata={
                                    'whatsapp_message_id': msg.get('id'),
                                    'timestamp': timestamp,
                                    'message_type': msg_type,
                                    'platform': 'whatsapp'
                                }
                            )
                            messages.append(message)
                            
                        # Process message status updates
                        for status in value.get('statuses', []):
                            # Handle delivery receipts, read receipts, etc.
                            self.logger.debug(f"Message status update: {status}")
                            
        except Exception as e:
            self.logger.error(f"Error processing WhatsApp webhook: {e}")
            
        return messages
        
    async def get_media_url(self, media_id: str) -> Optional[str]:
        """
        Get download URL for WhatsApp media.
        
        Args:
            media_id: WhatsApp media ID
            
        Returns:
            Download URL for the media
        """
        try:
            # Step 1: Get media info
            endpoint = f"{self.base_url}/{media_id}"
            
            response = await self._make_api_request('GET', endpoint)
            media_url = response.get('url')
            
            if not media_url:
                return None
                
            # Step 2: Download media with auth header
            headers = {'Authorization': f'Bearer {self.access_token}'}
            
            async with aiohttp.ClientSession() as session:
                async with session.get(media_url, headers=headers) as response:
                    if response.status == 200:
                        return media_url
                        
            return None
            
        except Exception as e:
            self.logger.error(f"Failed to get media URL: {e}")
            return None
            
    async def mark_message_read(self, message_id: str) -> bool:
        """
        Mark a WhatsApp message as read.
        
        Args:
            message_id: WhatsApp message ID
            
        Returns:
            True if successful, False otherwise
        """
        try:
            endpoint = f"{self.base_url}/{self.phone_number_id}/messages"
            
            payload = {
                'messaging_product': 'whatsapp',
                'status': 'read',
                'message_id': message_id
            }
            
            await self._make_api_request('POST', endpoint, json_data=payload)
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to mark message as read: {e}")
            return False

