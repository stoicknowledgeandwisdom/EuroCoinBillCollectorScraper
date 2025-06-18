"""
X (Twitter) Gateway using Twitter API v2
========================================

Provides X (formerly Twitter) messaging and content creation capabilities.
Supports:
- Tweet creation and management
- Direct messaging
- Media uploads (images, videos, GIFs)
- Reply and mention tracking
- Rate limiting compliance
"""

import aiohttp
import asyncio
import json
import base64
import hashlib
import hmac
import time
import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import logging
from urllib.parse import quote, urlencode

from .base_gateway import BaseGateway, Message, MessageResponse, MessageType, QuotaInfo
from .rate_limiter import rate_limit

logger = logging.getLogger(__name__)

class XGateway(BaseGateway):
    """
    X (Twitter) messaging gateway using Twitter API v2.
    
    Requires:
    - Twitter Developer account
    - App with OAuth 2.0 or OAuth 1.0a authentication
    - Appropriate scopes for desired functionality
    """
    
    REQUIRED_CONFIG = ['bearer_token']
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize X gateway.
        
        Required config:
        - bearer_token: Twitter API Bearer Token
        
        Optional config:
        - api_key: Twitter API Key (for OAuth 1.0a)
        - api_secret: Twitter API Secret
        - access_token: User Access Token
        - access_token_secret: User Access Token Secret
        - user_id: Twitter User ID
        """
        super().__init__(config)
        
        if not self.validate_config(self.REQUIRED_CONFIG):
            raise ValueError("Missing required X/Twitter configuration")
            
        self.bearer_token = config['bearer_token']
        self.api_key = config.get('api_key')
        self.api_secret = config.get('api_secret')
        self.access_token = config.get('access_token')
        self.access_token_secret = config.get('access_token_secret')
        self.user_id = config.get('user_id')
        
        self.base_url = "https://api.twitter.com/2"
        self.upload_url = "https://upload.twitter.com/1.1"
        
        # Track API usage for rate limiting
        self._api_calls = {}  # endpoint -> call count
        self._reset_times = {}  # endpoint -> reset time
        
    @rate_limit('x')
    async def send_message(self, message: Message) -> MessageResponse:
        """
        Send content to X (Twitter).
        
        Message types supported:
        - TEXT: Create tweet
        - IMAGE: Tweet with image
        - VIDEO: Tweet with video
        
        Args:
            message: Message object with content
            
        Returns:
            MessageResponse with success status and tweet response
        """
        try:
            if message.recipient and not message.recipient.startswith('@'):
                # Direct message
                response = await self._send_direct_message(message)
            else:
                # Public tweet
                response = await self._create_tweet(message)
                
            self.log_operation("send_message", True, f"X response: {response.get('data', {}).get('id')}")
            return MessageResponse(
                success=True,
                message_id=response.get('data', {}).get('id'),
                platform_response=response
            )
            
        except Exception as e:
            self.log_operation("send_message", False, str(e))
            return MessageResponse(
                success=False,
                error=f"Failed to send X message: {str(e)}"
            )
            
    async def fetch_replies(self, message_id: Optional[str] = None,
                          since: Optional[datetime] = None) -> List[Message]:
        """
        Fetch replies and mentions from X.
        
        Args:
            message_id: Specific tweet ID to fetch replies for
            since: Fetch tweets since this timestamp
            
        Returns:
            List of Message objects representing replies/mentions
        """
        try:
            if message_id:
                # Fetch replies to specific tweet
                replies = await self._fetch_tweet_replies(message_id)
            else:
                # Fetch mentions and timeline
                replies = await self._fetch_mentions_and_timeline(since)
                
            self.log_operation("fetch_replies", True, f"Fetched {len(replies)} replies")
            return replies
            
        except Exception as e:
            self.log_operation("fetch_replies", False, str(e))
            return []
            
    async def get_quota(self) -> QuotaInfo:
        """
        Get X API quota information.
        
        Twitter API v2 rate limits (per 15-minute window):
        - Tweet creation: 300 requests
        - User timeline: 75 requests
        - Search: 300 requests
        - Direct messages: 300 requests
        
        Returns:
            QuotaInfo with current usage and limits
        """
        try:
            # Check rate limit for tweets endpoint
            endpoint = 'tweets'
            current_calls = self._api_calls.get(endpoint, 0)
            reset_time = self._reset_times.get(endpoint, datetime.now() + timedelta(minutes=15))
            
            # Twitter typically allows 300 tweets per 15 minutes
            limit = 300
            remaining = max(0, limit - current_calls)
            
            return QuotaInfo(
                remaining=remaining,
                total=limit,
                reset_time=reset_time,
                time_window="15min"
            )
            
        except Exception as e:
            self.logger.error(f"Failed to get X quota: {e}")
            return QuotaInfo(
                remaining=300,
                total=300,
                reset_time=datetime.now() + timedelta(minutes=15),
                time_window="15min"
            )
            
    async def _create_tweet(self, message: Message) -> Dict[str, Any]:
        """Create a tweet."""
        endpoint = f"{self.base_url}/tweets"
        
        payload = {
            'text': message.content
        }
        
        # Handle media attachments
        if message.attachments:
            media_ids = await self._upload_media(message.attachments)
            if media_ids:
                payload['media'] = {'media_ids': media_ids}
                
        # Handle reply
        if message.metadata and 'reply_to' in message.metadata:
            payload['reply'] = {'in_reply_to_tweet_id': message.metadata['reply_to']}
            
        # Handle quote tweet
        if message.metadata and 'quote_tweet_id' in message.metadata:
            payload['quote_tweet_id'] = message.metadata['quote_tweet_id']
            
        return await self._make_api_request('POST', endpoint, json_data=payload, auth_required=True)
        
    async def _send_direct_message(self, message: Message) -> Dict[str, Any]:
        """Send a direct message."""
        if not message.recipient:
            raise ValueError("Recipient required for direct message")
            
        endpoint = f"{self.base_url}/dm_conversations/with/{message.recipient}/messages"
        
        payload = {
            'text': message.content
        }
        
        # Handle media in DMs
        if message.attachments and message.message_type in [MessageType.IMAGE, MessageType.VIDEO]:
            media_ids = await self._upload_media(message.attachments)
            if media_ids:
                payload['media_id'] = media_ids[0]  # DMs support single media
                
        return await self._make_api_request('POST', endpoint, json_data=payload, auth_required=True)
        
    async def _upload_media(self, attachments: List[str]) -> List[str]:
        """Upload media files and return media IDs."""
        media_ids = []
        
        for attachment in attachments:
            try:
                media_id = await self._upload_single_media(attachment)
                if media_id:
                    media_ids.append(media_id)
            except Exception as e:
                self.logger.error(f"Failed to upload media {attachment}: {e}")
                
        return media_ids
        
    async def _upload_single_media(self, file_path: str) -> Optional[str]:
        """Upload a single media file."""
        import os
        
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Media file not found: {file_path}")
            
        # Get file info
        file_size = os.path.getsize(file_path)
        file_type = self._get_media_type(file_path)
        
        # Step 1: Initialize upload
        init_endpoint = f"{self.upload_url}/media/upload.json"
        init_params = {
            'command': 'INIT',
            'total_bytes': file_size,
            'media_type': file_type
        }
        
        init_response = await self._make_api_request('POST', init_endpoint, params=init_params, auth_required=True)
        media_id = init_response['media_id_string']
        
        # Step 2: Upload in chunks
        chunk_size = 5 * 1024 * 1024  # 5MB chunks
        segment_index = 0
        
        with open(file_path, 'rb') as f:
            while True:
                chunk = f.read(chunk_size)
                if not chunk:
                    break
                    
                append_endpoint = f"{self.upload_url}/media/upload.json"
                append_data = {
                    'command': 'APPEND',
                    'media_id': media_id,
                    'segment_index': segment_index
                }
                
                # Upload chunk as multipart form data
                form_data = aiohttp.FormData()
                for key, value in append_data.items():
                    form_data.add_field(key, str(value))
                form_data.add_field('media', chunk)
                
                await self._make_api_request('POST', append_endpoint, form_data=form_data, auth_required=True)
                segment_index += 1
                
        # Step 3: Finalize upload
        finalize_endpoint = f"{self.upload_url}/media/upload.json"
        finalize_params = {
            'command': 'FINALIZE',
            'media_id': media_id
        }
        
        finalize_response = await self._make_api_request('POST', finalize_endpoint, params=finalize_params, auth_required=True)
        
        # Step 4: Check processing status (for videos)
        if file_type.startswith('video'):
            await self._wait_for_media_processing(media_id)
            
        return media_id
        
    async def _wait_for_media_processing(self, media_id: str, max_wait: int = 300) -> bool:
        """Wait for media processing to complete."""
        status_endpoint = f"{self.upload_url}/media/upload.json"
        
        wait_time = 0
        while wait_time < max_wait:
            params = {
                'command': 'STATUS',
                'media_id': media_id
            }
            
            response = await self._make_api_request('GET', status_endpoint, params=params, auth_required=True)
            
            processing_info = response.get('processing_info', {})
            state = processing_info.get('state', 'succeeded')
            
            if state == 'succeeded':
                return True
            elif state == 'failed':
                raise Exception(f"Media processing failed: {processing_info.get('error')}")
                
            check_after = processing_info.get('check_after_secs', 5)
            await asyncio.sleep(check_after)
            wait_time += check_after
            
        raise Exception("Media processing timeout")
        
    def _get_media_type(self, file_path: str) -> str:
        """Get MIME type for media file."""
        import os
        
        ext = os.path.splitext(file_path)[1].lower()
        
        if ext in ['.jpg', '.jpeg']:
            return 'image/jpeg'
        elif ext == '.png':
            return 'image/png'
        elif ext == '.gif':
            return 'image/gif'
        elif ext == '.mp4':
            return 'video/mp4'
        elif ext == '.mov':
            return 'video/quicktime'
        else:
            return 'application/octet-stream'
            
    async def _fetch_tweet_replies(self, tweet_id: str) -> List[Message]:
        """Fetch replies to a specific tweet."""
        # Search for tweets that reply to the given tweet
        endpoint = f"{self.base_url}/tweets/search/recent"
        
        params = {
            'query': f'conversation_id:{tweet_id}',
            'tweet.fields': 'author_id,created_at,conversation_id,in_reply_to_user_id,public_metrics',
            'user.fields': 'username,name',
            'expansions': 'author_id',
            'max_results': 100
        }
        
        response = await self._make_api_request('GET', endpoint, params=params)
        
        tweets = response.get('data', [])
        users = {user['id']: user for user in response.get('includes', {}).get('users', [])}
        
        messages = []
        for tweet in tweets:
            if tweet['id'] != tweet_id:  # Exclude original tweet
                author = users.get(tweet['author_id'], {})
                
                messages.append(Message(
                    content=tweet['text'],
                    message_type=MessageType.TEXT,
                    recipient=author.get('username'),
                    metadata={
                        'tweet_id': tweet['id'],
                        'author_id': tweet['author_id'],
                        'author_name': author.get('name'),
                        'created_at': tweet['created_at'],
                        'conversation_id': tweet.get('conversation_id'),
                        'public_metrics': tweet.get('public_metrics', {}),
                        'platform': 'x'
                    }
                ))
                
        return messages
        
    async def _fetch_mentions_and_timeline(self, since: Optional[datetime] = None) -> List[Message]:
        """Fetch mentions and timeline activity."""
        messages = []
        
        if self.user_id:
            # Get mentions
            mentions_endpoint = f"{self.base_url}/users/{self.user_id}/mentions"
            
            params = {
                'tweet.fields': 'author_id,created_at,conversation_id,public_metrics',
                'user.fields': 'username,name',
                'expansions': 'author_id',
                'max_results': 100
            }
            
            if since:
                params['start_time'] = since.isoformat()
                
            try:
                response = await self._make_api_request('GET', mentions_endpoint, params=params)
                
                tweets = response.get('data', [])
                users = {user['id']: user for user in response.get('includes', {}).get('users', [])}
                
                for tweet in tweets:
                    author = users.get(tweet['author_id'], {})
                    
                    messages.append(Message(
                        content=tweet['text'],
                        message_type=MessageType.TEXT,
                        recipient=author.get('username'),
                        metadata={
                            'tweet_id': tweet['id'],
                            'author_id': tweet['author_id'],
                            'author_name': author.get('name'),
                            'created_at': tweet['created_at'],
                            'conversation_id': tweet.get('conversation_id'),
                            'public_metrics': tweet.get('public_metrics', {}),
                            'is_mention': True,
                            'platform': 'x'
                        }
                    ))
                    
            except Exception as e:
                self.logger.error(f"Failed to fetch mentions: {e}")
                
        return messages
        
    async def _make_api_request(self, method: str, url: str,
                              params: Optional[Dict] = None,
                              json_data: Optional[Dict] = None,
                              form_data: Optional[aiohttp.FormData] = None,
                              auth_required: bool = False) -> Dict[str, Any]:
        """Make HTTP request to X API."""
        
        # Track API usage
        endpoint = url.split('/')[-1]
        if endpoint not in self._api_calls:
            self._api_calls[endpoint] = 0
            self._reset_times[endpoint] = datetime.now() + timedelta(minutes=15)
            
        # Reset counter every 15 minutes
        if datetime.now() > self._reset_times[endpoint]:
            self._api_calls[endpoint] = 0
            self._reset_times[endpoint] = datetime.now() + timedelta(minutes=15)
            
        self._api_calls[endpoint] += 1
        
        headers = {}
        
        if auth_required and self.access_token and self.access_token_secret:
            # OAuth 1.0a authentication
            headers['Authorization'] = self._get_oauth_header(method, url, params or {})
        else:
            # Bearer token authentication
            headers['Authorization'] = f'Bearer {self.bearer_token}'
            
        if json_data:
            headers['Content-Type'] = 'application/json'
            
        async with aiohttp.ClientSession() as session:
            kwargs = {'headers': headers}
            
            if method == 'GET':
                kwargs['params'] = params
            elif form_data:
                kwargs['data'] = form_data
            elif json_data:
                kwargs['json'] = json_data
            elif params:
                kwargs['data'] = params
                
            async with session.request(method, url, **kwargs) as response:
                if response.status in [200, 201]:
                    # Update rate limit info from headers
                    if 'x-rate-limit-remaining' in response.headers:
                        remaining = int(response.headers['x-rate-limit-remaining'])
                        reset_timestamp = int(response.headers.get('x-rate-limit-reset', time.time() + 900))
                        self._reset_times[endpoint] = datetime.fromtimestamp(reset_timestamp)
                        
                    return await response.json()
                else:
                    error_text = await response.text()
                    raise Exception(f"X API Error {response.status}: {error_text}")
                    
    def _get_oauth_header(self, method: str, url: str, params: Dict[str, Any]) -> str:
        """Generate OAuth 1.0a authorization header."""
        oauth_params = {
            'oauth_consumer_key': self.api_key,
            'oauth_token': self.access_token,
            'oauth_signature_method': 'HMAC-SHA1',
            'oauth_timestamp': str(int(time.time())),
            'oauth_nonce': base64.b64encode(os.urandom(32)).decode('utf-8').replace('=', ''),
            'oauth_version': '1.0'
        }
        
        # Combine OAuth and request parameters
        all_params = {**params, **oauth_params}
        
        # Create signature base string
        normalized_params = '&'.join(f'{quote(str(k))}={quote(str(v))}' 
                                   for k, v in sorted(all_params.items()))
        signature_base = f'{method.upper()}&{quote(url)}&{quote(normalized_params)}'
        
        # Create signing key
        signing_key = f'{quote(self.api_secret)}&{quote(self.access_token_secret)}'
        
        # Generate signature
        signature = base64.b64encode(
            hmac.new(signing_key.encode(), signature_base.encode(), hashlib.sha1).digest()
        ).decode()
        
        oauth_params['oauth_signature'] = signature
        
        # Build authorization header
        auth_parts = [f'{quote(str(k))}="{quote(str(v))}"' for k, v in oauth_params.items()]
        return f'OAuth {", ".join(auth_parts)}'

