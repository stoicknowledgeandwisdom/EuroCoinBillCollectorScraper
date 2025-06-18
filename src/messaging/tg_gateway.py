"""
Telegram Gateway using python-telegram-bot
==========================================

Provides Telegram bot messaging capabilities using the python-telegram-bot library.
Supports:
- Text messages
- Media messages (photos, videos, documents, audio)
- Inline keyboards and reply markup
- File uploads and downloads
- Bot commands and webhooks
"""

import asyncio
import json
import aiohttp
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Union
import logging
import os

try:
    from telegram import Bot, Update, Message as TelegramMessage
    from telegram.ext import Application, ContextTypes
    TELEGRAM_AVAILABLE = True
except ImportError:
    Bot = None
    Update = None
    TelegramMessage = None
    Application = None
    ContextTypes = None
    TELEGRAM_AVAILABLE = False

from .base_gateway import BaseGateway, Message, MessageResponse, MessageType, QuotaInfo
from .rate_limiter import rate_limit

logger = logging.getLogger(__name__)

class TelegramGateway(BaseGateway):
    """
    Telegram bot messaging gateway using python-telegram-bot.
    
    Requires:
    - Telegram Bot Token from @BotFather
    - python-telegram-bot library (optional dependency)
    """
    
    REQUIRED_CONFIG = ['bot_token']
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize Telegram gateway.
        
        Required config:
        - bot_token: Telegram Bot API token
        
        Optional config:
        - webhook_url: Webhook URL for receiving updates
        - webhook_secret: Secret token for webhook security
        - parse_mode: Default parse mode (HTML, Markdown, MarkdownV2)
        """
        super().__init__(config)
        
        if not self.validate_config(self.REQUIRED_CONFIG):
            raise ValueError("Missing required Telegram configuration")
            
        self.bot_token = config['bot_token']
        self.webhook_url = config.get('webhook_url')
        self.webhook_secret = config.get('webhook_secret')
        self.parse_mode = config.get('parse_mode', 'HTML')
        
        self.base_url = f"https://api.telegram.org/bot{self.bot_token}"
        
        # Initialize bot if telegram library is available
        if TELEGRAM_AVAILABLE:
            self.bot = Bot(token=self.bot_token)
            self.application = None
        else:
            self.bot = None
            self.application = None
            self.logger.warning("python-telegram-bot not available, using HTTP API only")
            
        # Track API usage
        self._api_calls = 0
        self._reset_time = datetime.now() + timedelta(seconds=1)  # 30 messages per second limit
        
    @rate_limit('telegram')
    async def send_message(self, message: Message) -> MessageResponse:
        """
        Send Telegram message.
        
        Message types supported:
        - TEXT: Plain text or formatted message
        - IMAGE: Photo with optional caption
        - VIDEO: Video with optional caption
        - DOCUMENT: Document file
        - AUDIO: Audio file
        
        Args:
            message: Message object with content and recipient
            
        Returns:
            MessageResponse with success status and Telegram response
        """
        try:
            if not message.recipient:
                raise ValueError("Chat ID required for Telegram message")
                
            chat_id = message.recipient
            
            if message.message_type == MessageType.TEXT:
                response = await self._send_text_message(chat_id, message)
            elif message.message_type == MessageType.IMAGE:
                response = await self._send_photo(chat_id, message)
            elif message.message_type == MessageType.VIDEO:
                response = await self._send_video(chat_id, message)
            elif message.message_type == MessageType.DOCUMENT:
                response = await self._send_document(chat_id, message)
            elif message.message_type == MessageType.AUDIO:
                response = await self._send_audio(chat_id, message)
            else:
                return MessageResponse(
                    success=False,
                    error=f"Unsupported message type: {message.message_type}"
                )
                
            message_id = str(response.get('result', {}).get('message_id', ''))
            
            self.log_operation("send_message", True, f"Telegram message ID: {message_id}")
            return MessageResponse(
                success=True,
                message_id=message_id,
                platform_response=response
            )
            
        except Exception as e:
            self.log_operation("send_message", False, str(e))
            return MessageResponse(
                success=False,
                error=f"Failed to send Telegram message: {str(e)}"
            )
            
    async def fetch_replies(self, message_id: Optional[str] = None,
                          since: Optional[datetime] = None) -> List[Message]:
        """
        Fetch incoming Telegram messages.
        
        Args:
            message_id: Not applicable for Telegram
            since: Timestamp filter for updates
            
        Returns:
            List of Message objects from recent updates
        """
        try:
            updates = await self._get_updates(since)
            messages = []
            
            for update in updates:
                if 'message' in update:
                    msg = await self._parse_telegram_message(update['message'])
                    if msg:
                        messages.append(msg)
                        
            self.log_operation("fetch_replies", True, f"Fetched {len(messages)} messages")
            return messages
            
        except Exception as e:
            self.log_operation("fetch_replies", False, str(e))
            return []
            
    async def get_quota(self) -> QuotaInfo:
        """
        Get Telegram API quota information.
        
        Telegram limits:
        - 30 messages per second per bot
        - 20 messages per minute per chat
        - No daily limits for most operations
        
        Returns:
            QuotaInfo with current usage and limits
        """
        try:
            # Reset counter every second
            now = datetime.now()
            if now > self._reset_time:
                self._api_calls = 0
                self._reset_time = now + timedelta(seconds=1)
                
            # Telegram allows 30 messages per second
            limit = 30
            remaining = max(0, limit - self._api_calls)
            
            return QuotaInfo(
                remaining=remaining,
                total=limit,
                reset_time=self._reset_time,
                time_window="second"
            )
            
        except Exception as e:
            self.logger.error(f"Failed to get Telegram quota: {e}")
            return QuotaInfo(
                remaining=30,
                total=30,
                reset_time=self._reset_time,
                time_window="second"
            )
            
    async def _send_text_message(self, chat_id: str, message: Message) -> Dict[str, Any]:
        """Send a text message."""
        endpoint = f"{self.base_url}/sendMessage"
        
        payload = {
            'chat_id': chat_id,
            'text': message.content,
            'parse_mode': self.parse_mode
        }
        
        # Add reply markup if provided
        if message.metadata and 'reply_markup' in message.metadata:
            payload['reply_markup'] = json.dumps(message.metadata['reply_markup'])
            
        # Add reply to message if provided
        if message.metadata and 'reply_to_message_id' in message.metadata:
            payload['reply_to_message_id'] = message.metadata['reply_to_message_id']
            
        return await self._make_api_request('POST', endpoint, data=payload)
        
    async def _send_photo(self, chat_id: str, message: Message) -> Dict[str, Any]:
        """Send a photo message."""
        if not message.attachments:
            raise ValueError("Photo message requires attachment")
            
        endpoint = f"{self.base_url}/sendPhoto"
        photo_path = message.attachments[0]
        
        # Check if it's a URL or file path
        if photo_path.startswith(('http://', 'https://')):
            # URL
            payload = {
                'chat_id': chat_id,
                'photo': photo_path,
                'caption': message.content[:1024] if message.content else None,
                'parse_mode': self.parse_mode
            }
            return await self._make_api_request('POST', endpoint, data=payload)
        else:
            # File upload
            if not os.path.exists(photo_path):
                raise FileNotFoundError(f"Photo file not found: {photo_path}")
                
            form_data = aiohttp.FormData()
            form_data.add_field('chat_id', chat_id)
            if message.content:
                form_data.add_field('caption', message.content[:1024])
            form_data.add_field('parse_mode', self.parse_mode)
            
            with open(photo_path, 'rb') as f:
                form_data.add_field('photo', f, filename=os.path.basename(photo_path))
                return await self._make_api_request('POST', endpoint, form_data=form_data)
                
    async def _send_video(self, chat_id: str, message: Message) -> Dict[str, Any]:
        """Send a video message."""
        if not message.attachments:
            raise ValueError("Video message requires attachment")
            
        endpoint = f"{self.base_url}/sendVideo"
        video_path = message.attachments[0]
        
        # Check if it's a URL or file path
        if video_path.startswith(('http://', 'https://')):
            # URL
            payload = {
                'chat_id': chat_id,
                'video': video_path,
                'caption': message.content[:1024] if message.content else None,
                'parse_mode': self.parse_mode
            }
            return await self._make_api_request('POST', endpoint, data=payload)
        else:
            # File upload
            if not os.path.exists(video_path):
                raise FileNotFoundError(f"Video file not found: {video_path}")
                
            form_data = aiohttp.FormData()
            form_data.add_field('chat_id', chat_id)
            if message.content:
                form_data.add_field('caption', message.content[:1024])
            form_data.add_field('parse_mode', self.parse_mode)
            
            with open(video_path, 'rb') as f:
                form_data.add_field('video', f, filename=os.path.basename(video_path))
                return await self._make_api_request('POST', endpoint, form_data=form_data)
                
    async def _send_document(self, chat_id: str, message: Message) -> Dict[str, Any]:
        """Send a document message."""
        if not message.attachments:
            raise ValueError("Document message requires attachment")
            
        endpoint = f"{self.base_url}/sendDocument"
        doc_path = message.attachments[0]
        
        # Check if it's a URL or file path
        if doc_path.startswith(('http://', 'https://')):
            # URL
            payload = {
                'chat_id': chat_id,
                'document': doc_path,
                'caption': message.content[:1024] if message.content else None,
                'parse_mode': self.parse_mode
            }
            return await self._make_api_request('POST', endpoint, data=payload)
        else:
            # File upload
            if not os.path.exists(doc_path):
                raise FileNotFoundError(f"Document file not found: {doc_path}")
                
            form_data = aiohttp.FormData()
            form_data.add_field('chat_id', chat_id)
            if message.content:
                form_data.add_field('caption', message.content[:1024])
            form_data.add_field('parse_mode', self.parse_mode)
            
            with open(doc_path, 'rb') as f:
                form_data.add_field('document', f, filename=os.path.basename(doc_path))
                return await self._make_api_request('POST', endpoint, form_data=form_data)
                
    async def _send_audio(self, chat_id: str, message: Message) -> Dict[str, Any]:
        """Send an audio message."""
        if not message.attachments:
            raise ValueError("Audio message requires attachment")
            
        endpoint = f"{self.base_url}/sendAudio"
        audio_path = message.attachments[0]
        
        # Check if it's a URL or file path
        if audio_path.startswith(('http://', 'https://')):
            # URL
            payload = {
                'chat_id': chat_id,
                'audio': audio_path,
                'caption': message.content[:1024] if message.content else None,
                'parse_mode': self.parse_mode
            }
            return await self._make_api_request('POST', endpoint, data=payload)
        else:
            # File upload
            if not os.path.exists(audio_path):
                raise FileNotFoundError(f"Audio file not found: {audio_path}")
                
            form_data = aiohttp.FormData()
            form_data.add_field('chat_id', chat_id)
            if message.content:
                form_data.add_field('caption', message.content[:1024])
            form_data.add_field('parse_mode', self.parse_mode)
            
            with open(audio_path, 'rb') as f:
                form_data.add_field('audio', f, filename=os.path.basename(audio_path))
                return await self._make_api_request('POST', endpoint, form_data=form_data)
                
    async def _get_updates(self, since: Optional[datetime] = None) -> List[Dict[str, Any]]:
        """Get updates from Telegram."""
        endpoint = f"{self.base_url}/getUpdates"
        
        payload = {
            'limit': 100,
            'timeout': 10
        }
        
        # Convert since timestamp to offset (approximate)
        if since:
            # This is a simplified approach - in practice you'd store the last update_id
            payload['offset'] = int(since.timestamp())
            
        response = await self._make_api_request('GET', endpoint, params=payload)
        return response.get('result', [])
        
    async def _parse_telegram_message(self, tg_message: Dict[str, Any]) -> Optional[Message]:
        """Parse Telegram message into our Message format."""
        try:
            content = ""
            message_type = MessageType.TEXT
            attachments = []
            
            # Extract content based on message type
            if 'text' in tg_message:
                content = tg_message['text']
            elif 'photo' in tg_message:
                message_type = MessageType.IMAGE
                content = tg_message.get('caption', '')
                # Get largest photo size
                photos = tg_message['photo']
                if photos:
                    largest_photo = max(photos, key=lambda p: p.get('file_size', 0))
                    attachments.append(largest_photo['file_id'])
            elif 'video' in tg_message:
                message_type = MessageType.VIDEO
                content = tg_message.get('caption', '')
                attachments.append(tg_message['video']['file_id'])
            elif 'document' in tg_message:
                message_type = MessageType.DOCUMENT
                content = tg_message.get('caption', tg_message['document'].get('file_name', 'Document'))
                attachments.append(tg_message['document']['file_id'])
            elif 'audio' in tg_message:
                message_type = MessageType.AUDIO
                content = tg_message.get('caption', 'Audio message')
                attachments.append(tg_message['audio']['file_id'])
            elif 'voice' in tg_message:
                message_type = MessageType.AUDIO
                content = 'Voice message'
                attachments.append(tg_message['voice']['file_id'])
                
            # Extract sender info
            sender_id = str(tg_message['from']['id'])
            chat_id = str(tg_message['chat']['id'])
            
            return Message(
                content=content,
                message_type=message_type,
                recipient=sender_id,
                attachments=attachments if attachments else None,
                metadata={
                    'telegram_message_id': tg_message['message_id'],
                    'chat_id': chat_id,
                    'sender_username': tg_message['from'].get('username'),
                    'sender_first_name': tg_message['from'].get('first_name'),
                    'sender_last_name': tg_message['from'].get('last_name'),
                    'date': tg_message['date'],
                    'platform': 'telegram'
                }
            )
            
        except Exception as e:
            self.logger.error(f"Error parsing Telegram message: {e}")
            return None
            
    async def _make_api_request(self, method: str, url: str,
                              params: Optional[Dict] = None,
                              data: Optional[Dict] = None,
                              form_data: Optional[aiohttp.FormData] = None) -> Dict[str, Any]:
        """Make HTTP request to Telegram Bot API."""
        self._api_calls += 1
        
        async with aiohttp.ClientSession() as session:
            kwargs = {}
            
            if method == 'GET':
                kwargs['params'] = params
            elif form_data:
                kwargs['data'] = form_data
            else:
                kwargs['json'] = data
                
            async with session.request(method, url, **kwargs) as response:
                if response.status == 200:
                    result = await response.json()
                    
                    # Check for API errors
                    if not result.get('ok', False):
                        error_description = result.get('description', 'Unknown error')
                        raise Exception(f"Telegram API Error: {error_description}")
                        
                    return result
                else:
                    error_text = await response.text()
                    raise Exception(f"HTTP {response.status}: {error_text}")
                    
    async def set_webhook(self, webhook_url: str, secret_token: Optional[str] = None) -> bool:
        """
        Set webhook for receiving updates.
        
        Args:
            webhook_url: HTTPS URL to receive webhooks
            secret_token: Secret token for webhook security
            
        Returns:
            True if successful, False otherwise
        """
        try:
            endpoint = f"{self.base_url}/setWebhook"
            
            payload = {
                'url': webhook_url
            }
            
            if secret_token:
                payload['secret_token'] = secret_token
                
            response = await self._make_api_request('POST', endpoint, data=payload)
            return response.get('ok', False)
            
        except Exception as e:
            self.logger.error(f"Failed to set webhook: {e}")
            return False
            
    async def delete_webhook(self) -> bool:
        """
        Delete webhook and switch back to getUpdates.
        
        Returns:
            True if successful, False otherwise
        """
        try:
            endpoint = f"{self.base_url}/deleteWebhook"
            response = await self._make_api_request('POST', endpoint, data={})
            return response.get('ok', False)
            
        except Exception as e:
            self.logger.error(f"Failed to delete webhook: {e}")
            return False
            
    async def handle_webhook(self, webhook_data: Dict[str, Any]) -> List[Message]:
        """
        Process incoming webhook data from Telegram.
        
        Args:
            webhook_data: Webhook payload from Telegram
            
        Returns:
            List of Message objects from webhook events
        """
        messages = []
        
        try:
            # Telegram sends single update in webhook
            if 'message' in webhook_data:
                message = await self._parse_telegram_message(webhook_data['message'])
                if message:
                    messages.append(message)
                    
        except Exception as e:
            self.logger.error(f"Error processing Telegram webhook: {e}")
            
        return messages
        
    async def get_file_url(self, file_id: str) -> Optional[str]:
        """
        Get download URL for Telegram file.
        
        Args:
            file_id: Telegram file ID
            
        Returns:
            Download URL for the file
        """
        try:
            endpoint = f"{self.base_url}/getFile"
            
            response = await self._make_api_request('GET', endpoint, params={'file_id': file_id})
            
            if response.get('ok'):
                file_path = response['result']['file_path']
                return f"https://api.telegram.org/file/bot{self.bot_token}/{file_path}"
                
            return None
            
        except Exception as e:
            self.logger.error(f"Failed to get file URL: {e}")
            return None

