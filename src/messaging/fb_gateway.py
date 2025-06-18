"""
Facebook Gateway using Meta Graph API
=====================================

Provides Facebook messaging capabilities through Meta Graph API.
Includes features for:
- Page messaging 
- Comment posting
- Story/post creation
- Webhook handling for replies
- App review compliance features
"""

import aiohttp
import asyncio
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import logging
from urllib.parse import urlencode

from .base_gateway import BaseGateway, Message, MessageResponse, MessageType, QuotaInfo
from .rate_limiter import rate_limit

logger = logging.getLogger(__name__)

class FacebookGateway(BaseGateway):
    """
    Facebook messaging gateway using Meta Graph API.
    
    Requires Facebook App with appropriate permissions:
    - pages_messaging: Send messages through Pages
    - pages_manage_posts: Post to Pages
    - pages_read_engagement: Read comments and engagement
    
    Note: Most messaging features require app review by Meta.
    """
    
    REQUIRED_CONFIG = ['access_token', 'page_id']
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize Facebook gateway.
        
        Required config:
        - access_token: Facebook Page access token
        - page_id: Facebook Page ID to send messages from
        
        Optional config:
        - app_id: Facebook App ID
        - app_secret: Facebook App Secret  
        - webhook_verify_token: Token for webhook verification
        - api_version: Graph API version (default v18.0)
        """
        super().__init__(config)
        
        if not self.validate_config(self.REQUIRED_CONFIG):
            raise ValueError("Missing required Facebook configuration")
            
        self.access_token = config['access_token']
        self.page_id = config['page_id']
        self.app_id = config.get('app_id')
        self.app_secret = config.get('app_secret')
        self.webhook_verify_token = config.get('webhook_verify_token')
        self.api_version = config.get('api_version', 'v18.0')
        
        self.base_url = f"https://graph.facebook.com/{self.api_version}"
        
        # Track API usage for quota management
        self._api_calls = 0
        self._reset_time = datetime.now() + timedelta(hours=1)
        
    @rate_limit('facebook')
    async def send_message(self, message: Message) -> MessageResponse:
        """
        Send message through Facebook.
        
        Message types supported:
        - TEXT: Send as page message or post
        - IMAGE: Post image with caption
        - VIDEO: Post video with caption
        
        Args:
            message: Message object with content and recipient
            
        Returns:
            MessageResponse with success status and Facebook response
        """
        try:
            if message.message_type == MessageType.TEXT:
                if message.recipient:
                    # Send private message (requires special permissions)
                    response = await self._send_private_message(message)
                else:
                    # Post to page timeline
                    response = await self._create_page_post(message)
            elif message.message_type in [MessageType.IMAGE, MessageType.VIDEO]:
                response = await self._create_media_post(message)
            else:
                return MessageResponse(
                    success=False,
                    error=f"Unsupported message type: {message.message_type}"
                )
                
            self.log_operation("send_message", True, f"Facebook response: {response.get('id')}")
            return MessageResponse(
                success=True,
                message_id=response.get('id'),
                platform_response=response
            )
            
        except Exception as e:
            self.log_operation("send_message", False, str(e))
            return MessageResponse(
                success=False,
                error=f"Failed to send Facebook message: {str(e)}"
            )
            
    async def fetch_replies(self, message_id: Optional[str] = None,
                          since: Optional[datetime] = None) -> List[Message]:
        """
        Fetch replies and comments from Facebook.
        
        Args:
            message_id: Specific post ID to fetch comments for
            since: Fetch comments since this timestamp
            
        Returns:
            List of Message objects representing replies/comments
        """
        try:
            if message_id:
                # Fetch comments for specific post
                replies = await self._fetch_post_comments(message_id)
            else:
                # Fetch recent activity on page
                replies = await self._fetch_page_activity(since)
                
            self.log_operation("fetch_replies", True, f"Fetched {len(replies)} replies")
            return replies
            
        except Exception as e:
            self.log_operation("fetch_replies", False, str(e))
            return []
            
    async def get_quota(self) -> QuotaInfo:
        """
        Get Facebook API quota information.
        
        Facebook uses rate limiting based on:
        - App-level calls per hour
        - Page-level calls per hour  
        - User-level calls per hour
        
        Returns:
            QuotaInfo with current usage and limits
        """
        try:
            # Get current app usage from Graph API
            usage_info = await self._get_api_usage()
            
            # Facebook typically allows 200 calls per hour per user
            # Plus additional calls based on app usage
            base_limit = 200
            current_usage = usage_info.get('call_count', self._api_calls)
            remaining = max(0, base_limit - current_usage)
            
            return QuotaInfo(
                remaining=remaining,
                total=base_limit,
                reset_time=self._reset_time,
                time_window="hour"
            )
            
        except Exception as e:
            self.logger.error(f"Failed to get Facebook quota: {e}")
            # Fallback to local tracking
            remaining = max(0, 200 - self._api_calls)
            return QuotaInfo(
                remaining=remaining,
                total=200,
                reset_time=self._reset_time,
                time_window="hour"
            )
            
    async def _send_private_message(self, message: Message) -> Dict[str, Any]:
        """
        Send private message to user.
        
        Note: Requires pages_messaging permission and app review.
        Most apps are limited to responding to users who message first.
        """
        if not message.recipient:
            raise ValueError("Recipient required for private message")
            
        endpoint = f"{self.base_url}/{self.page_id}/messages"
        
        payload = {
            'recipient': {'id': message.recipient},
            'message': {'text': message.content},
            'access_token': self.access_token
        }
        
        return await self._make_api_request('POST', endpoint, data=payload)
        
    async def _create_page_post(self, message: Message) -> Dict[str, Any]:
        """Create a post on the Facebook page."""
        endpoint = f"{self.base_url}/{self.page_id}/feed"
        
        payload = {
            'message': message.content,
            'access_token': self.access_token
        }
        
        # Add link if provided in metadata
        if message.metadata and 'link' in message.metadata:
            payload['link'] = message.metadata['link']
            
        return await self._make_api_request('POST', endpoint, data=payload)
        
    async def _create_media_post(self, message: Message) -> Dict[str, Any]:
        """Create a media post (photo/video) on the page."""
        if not message.attachments:
            raise ValueError("Media message requires attachments")
            
        media_file = message.attachments[0]  # Use first attachment
        
        if message.message_type == MessageType.IMAGE:
            endpoint = f"{self.base_url}/{self.page_id}/photos"
        elif message.message_type == MessageType.VIDEO:
            endpoint = f"{self.base_url}/{self.page_id}/videos"
        else:
            raise ValueError(f"Unsupported media type: {message.message_type}")
            
        # For file uploads, we need multipart form data
        form_data = aiohttp.FormData()
        form_data.add_field('access_token', self.access_token)
        form_data.add_field('message', message.content)
        
        try:
            with open(media_file, 'rb') as f:
                if message.message_type == MessageType.IMAGE:
                    form_data.add_field('source', f, filename='image.jpg')
                else:
                    form_data.add_field('source', f, filename='video.mp4')
                    
                return await self._make_api_request('POST', endpoint, data=form_data)
        except FileNotFoundError:
            raise ValueError(f"Media file not found: {media_file}")
            
    async def _fetch_post_comments(self, post_id: str) -> List[Message]:
        """Fetch comments for a specific post."""
        endpoint = f"{self.base_url}/{post_id}/comments"
        
        params = {
            'access_token': self.access_token,
            'fields': 'id,message,from,created_time,like_count',
            'limit': 50
        }
        
        response = await self._make_api_request('GET', endpoint, params=params)
        comments = response.get('data', [])
        
        messages = []
        for comment in comments:
            messages.append(Message(
                content=comment.get('message', ''),
                message_type=MessageType.TEXT,
                recipient=comment.get('from', {}).get('id'),
                metadata={
                    'comment_id': comment['id'],
                    'author_name': comment.get('from', {}).get('name'),
                    'created_time': comment.get('created_time'),
                    'like_count': comment.get('like_count', 0),
                    'post_id': post_id
                }
            ))
            
        return messages
        
    async def _fetch_page_activity(self, since: Optional[datetime] = None) -> List[Message]:
        """Fetch recent activity on the page."""
        endpoint = f"{self.base_url}/{self.page_id}/feed"
        
        params = {
            'access_token': self.access_token,
            'fields': 'id,message,from,created_time,comments{message,from,created_time}',
            'limit': 25
        }
        
        if since:
            params['since'] = int(since.timestamp())
            
        response = await self._make_api_request('GET', endpoint, params=params)
        posts = response.get('data', [])
        
        messages = []
        
        # Process posts and their comments
        for post in posts:
            # Add comments as messages
            comments = post.get('comments', {}).get('data', [])
            for comment in comments:
                messages.append(Message(
                    content=comment.get('message', ''),
                    message_type=MessageType.TEXT,
                    recipient=comment.get('from', {}).get('id'),
                    metadata={
                        'comment_id': comment.get('id'),
                        'author_name': comment.get('from', {}).get('name'),
                        'created_time': comment.get('created_time'),
                        'post_id': post['id']
                    }
                ))
                
        return messages
        
    async def _get_api_usage(self) -> Dict[str, Any]:
        """Get current API usage from Facebook."""
        endpoint = f"{self.base_url}/{self.app_id}"
        
        params = {
            'access_token': self.access_token,
            'fields': 'rate_limit'
        }
        
        try:
            response = await self._make_api_request('GET', endpoint, params=params)
            return response.get('rate_limit', {})
        except Exception:
            return {}
            
    async def _make_api_request(self, method: str, url: str, 
                              params: Optional[Dict] = None,
                              data: Optional[Any] = None) -> Dict[str, Any]:
        """Make HTTP request to Facebook Graph API."""
        self._api_calls += 1
        
        # Reset counter every hour
        if datetime.now() > self._reset_time:
            self._api_calls = 0
            self._reset_time = datetime.now() + timedelta(hours=1)
            
        async with aiohttp.ClientSession() as session:
            kwargs = {}
            
            if method == 'GET':
                kwargs['params'] = params
            else:
                if isinstance(data, aiohttp.FormData):
                    kwargs['data'] = data
                else:
                    kwargs['json'] = data
                    
            async with session.request(method, url, **kwargs) as response:
                if response.status == 200:
                    result = await response.json()
                    
                    # Check for API errors
                    if 'error' in result:
                        error = result['error']
                        raise Exception(f"Facebook API Error: {error.get('message', 'Unknown error')}")
                        
                    return result
                else:
                    error_text = await response.text()
                    raise Exception(f"HTTP {response.status}: {error_text}")
                    
    async def verify_webhook(self, verify_token: str, challenge: str) -> Optional[str]:
        """
        Verify Facebook webhook subscription.
        
        Args:
            verify_token: Token sent by Facebook
            challenge: Challenge string to echo back
            
        Returns:
            Challenge string if verification successful, None otherwise
        """
        if self.webhook_verify_token and verify_token == self.webhook_verify_token:
            return challenge
        return None
        
    async def handle_webhook(self, webhook_data: Dict[str, Any]) -> List[Message]:
        """
        Process incoming webhook data from Facebook.
        
        Args:
            webhook_data: Webhook payload from Facebook
            
        Returns:
            List of Message objects from webhook events
        """
        messages = []
        
        try:
            for entry in webhook_data.get('entry', []):
                # Handle messaging events
                for messaging_event in entry.get('messaging', []):
                    if 'message' in messaging_event:
                        message_data = messaging_event['message']
                        sender_id = messaging_event['sender']['id']
                        
                        message = Message(
                            content=message_data.get('text', ''),
                            message_type=MessageType.TEXT,
                            recipient=sender_id,
                            metadata={
                                'timestamp': messaging_event.get('timestamp'),
                                'message_id': message_data.get('mid'),
                                'platform': 'facebook'
                            }
                        )
                        messages.append(message)
                        
                # Handle feed events (posts, comments)
                for change in entry.get('changes', []):
                    if change.get('field') == 'feed':
                        value = change.get('value', {})
                        
                        if value.get('item') == 'comment':
                            message = Message(
                                content=value.get('message', ''),
                                message_type=MessageType.TEXT,
                                recipient=value.get('from', {}).get('id'),
                                metadata={
                                    'comment_id': value.get('comment_id'),
                                    'post_id': value.get('post_id'),
                                    'created_time': value.get('created_time'),
                                    'platform': 'facebook'
                                }
                            )
                            messages.append(message)
                            
        except Exception as e:
            self.logger.error(f"Error processing Facebook webhook: {e}")
            
        return messages

