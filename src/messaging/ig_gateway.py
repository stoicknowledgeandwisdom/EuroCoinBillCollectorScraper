"""
Instagram Gateway using Meta Graph API
======================================

Provides Instagram messaging and content creation capabilities through Meta Graph API.
Supports:
- Instagram Business/Creator accounts
- Story creation
- Post creation with media
- Comment management  
- Direct messaging (limited)
"""

import aiohttp
import asyncio
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import logging
import os

from .base_gateway import BaseGateway, Message, MessageResponse, MessageType, QuotaInfo
from .rate_limiter import rate_limit

logger = logging.getLogger(__name__)

class InstagramGateway(BaseGateway):
    """
    Instagram messaging gateway using Meta Graph API.
    
    Requires:
    - Instagram Business or Creator account
    - Facebook Page connected to Instagram account
    - App with instagram_basic, instagram_content_publish permissions
    
    Note: Direct messaging requires special permissions and app review.
    """
    
    REQUIRED_CONFIG = ['access_token', 'instagram_account_id']
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize Instagram gateway.
        
        Required config:
        - access_token: Instagram access token (from Facebook)
        - instagram_account_id: Instagram Business/Creator account ID
        
        Optional config:
        - facebook_page_id: Connected Facebook Page ID
        - api_version: Graph API version (default v18.0)
        """
        super().__init__(config)
        
        if not self.validate_config(self.REQUIRED_CONFIG):
            raise ValueError("Missing required Instagram configuration")
            
        self.access_token = config['access_token']
        self.instagram_account_id = config['instagram_account_id']
        self.facebook_page_id = config.get('facebook_page_id')
        self.api_version = config.get('api_version', 'v18.0')
        
        self.base_url = f"https://graph.facebook.com/{self.api_version}"
        
        # Track API usage
        self._api_calls = 0
        self._reset_time = datetime.now() + timedelta(hours=1)
        
    @rate_limit('instagram')
    async def send_message(self, message: Message) -> MessageResponse:
        """
        Send content to Instagram.
        
        Message types supported:
        - TEXT: Create text story or carousel post
        - IMAGE: Create image post or story
        - VIDEO: Create video post or story
        
        Args:
            message: Message object with content and media
            
        Returns:
            MessageResponse with success status and Instagram response
        """
        try:
            if message.message_type == MessageType.TEXT:
                # Text content - create as story or post
                if message.metadata and message.metadata.get('story', False):
                    response = await self._create_story(message)
                else:
                    response = await self._create_text_post(message)
            elif message.message_type == MessageType.IMAGE:
                response = await self._create_image_post(message)
            elif message.message_type == MessageType.VIDEO:
                response = await self._create_video_post(message)
            else:
                return MessageResponse(
                    success=False,
                    error=f"Unsupported message type: {message.message_type}"
                )
                
            self.log_operation("send_message", True, f"Instagram response: {response.get('id')}")
            return MessageResponse(
                success=True,
                message_id=response.get('id'),
                platform_response=response
            )
            
        except Exception as e:
            self.log_operation("send_message", False, str(e))
            return MessageResponse(
                success=False,
                error=f"Failed to send Instagram content: {str(e)}"
            )
            
    async def fetch_replies(self, message_id: Optional[str] = None,
                          since: Optional[datetime] = None) -> List[Message]:
        """
        Fetch comments and replies from Instagram.
        
        Args:
            message_id: Specific media ID to fetch comments for
            since: Fetch comments since this timestamp
            
        Returns:
            List of Message objects representing comments/replies
        """
        try:
            if message_id:
                # Fetch comments for specific media
                replies = await self._fetch_media_comments(message_id)
            else:
                # Fetch recent activity across account
                replies = await self._fetch_account_activity(since)
                
            self.log_operation("fetch_replies", True, f"Fetched {len(replies)} replies")
            return replies
            
        except Exception as e:
            self.log_operation("fetch_replies", False, str(e))
            return []
            
    async def get_quota(self) -> QuotaInfo:
        """
        Get Instagram API quota information.
        
        Instagram shares rate limits with Facebook Graph API:
        - 200 calls per hour per user
        - Additional limits based on app usage
        
        Returns:
            QuotaInfo with current usage and limits
        """
        try:
            # Instagram uses same rate limiting as Facebook
            base_limit = 200
            remaining = max(0, base_limit - self._api_calls)
            
            return QuotaInfo(
                remaining=remaining,
                total=base_limit,
                reset_time=self._reset_time,
                time_window="hour"
            )
            
        except Exception as e:
            self.logger.error(f"Failed to get Instagram quota: {e}")
            remaining = max(0, 200 - self._api_calls)
            return QuotaInfo(
                remaining=remaining,
                total=200,
                reset_time=self._reset_time,
                time_window="hour"
            )
            
    async def _create_text_post(self, message: Message) -> Dict[str, Any]:
        """
        Create a text-based Instagram post.
        
        Note: Instagram doesn't support text-only posts.
        This creates a carousel post with a solid color background.
        """
        # Create container for carousel post
        container_endpoint = f"{self.base_url}/{self.instagram_account_id}/media"
        
        container_payload = {
            'children': [],  # Will add text slide
            'caption': message.content,
            'access_token': self.access_token
        }
        
        # For text posts, we'd need to create an image with text overlay
        # This is a simplified version - in practice, you'd generate an image
        raise NotImplementedError("Text-only posts require image generation")
        
    async def _create_image_post(self, message: Message) -> Dict[str, Any]:
        """Create an Instagram image post."""
        if not message.attachments:
            raise ValueError("Image post requires attachment")
            
        image_url = message.attachments[0]
        
        # Step 1: Create media container
        container_endpoint = f"{self.base_url}/{self.instagram_account_id}/media"
        
        container_payload = {
            'image_url': image_url,
            'caption': message.content,
            'access_token': self.access_token
        }
        
        container_response = await self._make_api_request('POST', container_endpoint, data=container_payload)
        creation_id = container_response['id']
        
        # Step 2: Publish the media
        publish_endpoint = f"{self.base_url}/{self.instagram_account_id}/media_publish"
        
        publish_payload = {
            'creation_id': creation_id,
            'access_token': self.access_token
        }
        
        return await self._make_api_request('POST', publish_endpoint, data=publish_payload)
        
    async def _create_video_post(self, message: Message) -> Dict[str, Any]:
        """Create an Instagram video post."""
        if not message.attachments:
            raise ValueError("Video post requires attachment")
            
        video_url = message.attachments[0]
        
        # Step 1: Create video container
        container_endpoint = f"{self.base_url}/{self.instagram_account_id}/media"
        
        container_payload = {
            'video_url': video_url,
            'caption': message.content,
            'media_type': 'VIDEO',
            'access_token': self.access_token
        }
        
        # Add thumbnail if provided
        if len(message.attachments) > 1:
            container_payload['thumb_offset'] = 0  # or specify custom thumbnail
            
        container_response = await self._make_api_request('POST', container_endpoint, data=container_payload)
        creation_id = container_response['id']
        
        # Step 2: Wait for video processing (may take time)
        await self._wait_for_video_processing(creation_id)
        
        # Step 3: Publish the video
        publish_endpoint = f"{self.base_url}/{self.instagram_account_id}/media_publish"
        
        publish_payload = {
            'creation_id': creation_id,
            'access_token': self.access_token
        }
        
        return await self._make_api_request('POST', publish_endpoint, data=publish_payload)
        
    async def _create_story(self, message: Message) -> Dict[str, Any]:
        """Create an Instagram story."""
        if not message.attachments:
            raise ValueError("Story requires media attachment")
            
        media_url = message.attachments[0]
        
        # Determine media type
        if message.message_type == MessageType.IMAGE:
            media_type = 'IMAGE'
        elif message.message_type == MessageType.VIDEO:
            media_type = 'VIDEO'
        else:
            raise ValueError(f"Unsupported story media type: {message.message_type}")
            
        endpoint = f"{self.base_url}/{self.instagram_account_id}/media"
        
        payload = {
            'image_url' if media_type == 'IMAGE' else 'video_url': media_url,
            'media_type': 'STORIES',
            'access_token': self.access_token
        }
        
        # Add story-specific features if provided in metadata
        if message.metadata:
            if 'sticker_text' in message.metadata:
                payload['text'] = message.metadata['sticker_text']
            if 'background_color' in message.metadata:
                payload['background_color'] = message.metadata['background_color']
                
        container_response = await self._make_api_request('POST', endpoint, data=payload)
        creation_id = container_response['id']
        
        # Publish story
        publish_endpoint = f"{self.base_url}/{self.instagram_account_id}/media_publish"
        
        publish_payload = {
            'creation_id': creation_id,
            'access_token': self.access_token
        }
        
        return await self._make_api_request('POST', publish_endpoint, data=publish_payload)
        
    async def _wait_for_video_processing(self, creation_id: str, max_wait: int = 300) -> bool:
        """Wait for video processing to complete."""
        endpoint = f"{self.base_url}/{creation_id}"
        
        params = {
            'fields': 'status_code',
            'access_token': self.access_token
        }
        
        wait_time = 0
        while wait_time < max_wait:
            response = await self._make_api_request('GET', endpoint, params=params)
            status = response.get('status_code')
            
            if status == 'FINISHED':
                return True
            elif status == 'ERROR':
                raise Exception("Video processing failed")
                
            await asyncio.sleep(5)
            wait_time += 5
            
        raise Exception("Video processing timeout")
        
    async def _fetch_media_comments(self, media_id: str) -> List[Message]:
        """Fetch comments for specific media."""
        endpoint = f"{self.base_url}/{media_id}/comments"
        
        params = {
            'access_token': self.access_token,
            'fields': 'id,text,username,timestamp,like_count,replies{text,username,timestamp}',
            'limit': 50
        }
        
        response = await self._make_api_request('GET', endpoint, params=params)
        comments = response.get('data', [])
        
        messages = []
        for comment in comments:
            # Add main comment
            messages.append(Message(
                content=comment.get('text', ''),
                message_type=MessageType.TEXT,
                recipient=comment.get('username'),
                metadata={
                    'comment_id': comment['id'],
                    'timestamp': comment.get('timestamp'),
                    'like_count': comment.get('like_count', 0),
                    'media_id': media_id,
                    'platform': 'instagram'
                }
            ))
            
            # Add replies to comment
            replies = comment.get('replies', {}).get('data', [])
            for reply in replies:
                messages.append(Message(
                    content=reply.get('text', ''),
                    message_type=MessageType.TEXT,
                    recipient=reply.get('username'),
                    metadata={
                        'comment_id': reply.get('id'),
                        'parent_comment_id': comment['id'],
                        'timestamp': reply.get('timestamp'),
                        'media_id': media_id,
                        'platform': 'instagram'
                    }
                ))
                
        return messages
        
    async def _fetch_account_activity(self, since: Optional[datetime] = None) -> List[Message]:
        """Fetch recent activity across the account."""
        # Get recent media
        media_endpoint = f"{self.base_url}/{self.instagram_account_id}/media"
        
        media_params = {
            'access_token': self.access_token,
            'fields': 'id,comments_count,like_count,timestamp',
            'limit': 25
        }
        
        if since:
            media_params['since'] = int(since.timestamp())
            
        media_response = await self._make_api_request('GET', media_endpoint, params=media_params)
        media_items = media_response.get('data', [])
        
        messages = []
        
        # Fetch comments for each recent media item
        for media in media_items[-10:]:  # Limit to 10 most recent
            if media.get('comments_count', 0) > 0:
                media_comments = await self._fetch_media_comments(media['id'])
                messages.extend(media_comments)
                
        return messages
        
    async def _make_api_request(self, method: str, url: str,
                              params: Optional[Dict] = None,
                              data: Optional[Dict] = None) -> Dict[str, Any]:
        """Make HTTP request to Instagram Graph API."""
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
                kwargs['json'] = data
                
            async with session.request(method, url, **kwargs) as response:
                if response.status == 200:
                    result = await response.json()
                    
                    # Check for API errors
                    if 'error' in result:
                        error = result['error']
                        raise Exception(f"Instagram API Error: {error.get('message', 'Unknown error')}")
                        
                    return result
                else:
                    error_text = await response.text()
                    raise Exception(f"HTTP {response.status}: {error_text}")
                    
    async def get_account_info(self) -> Dict[str, Any]:
        """Get Instagram account information."""
        endpoint = f"{self.base_url}/{self.instagram_account_id}"
        
        params = {
            'access_token': self.access_token,
            'fields': 'id,username,account_type,media_count,followers_count'
        }
        
        return await self._make_api_request('GET', endpoint, params=params)
        
    async def get_media_insights(self, media_id: str) -> Dict[str, Any]:
        """Get insights for specific media."""
        endpoint = f"{self.base_url}/{media_id}/insights"
        
        params = {
            'access_token': self.access_token,
            'metric': 'impressions,reach,likes,comments,saves'
        }
        
        return await self._make_api_request('GET', endpoint, params=params)

