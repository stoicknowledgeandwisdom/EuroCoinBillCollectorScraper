# Multi-Platform Messaging Gateway System

A comprehensive, rate-limited messaging system supporting multiple platforms including Email, Facebook, Instagram, X (Twitter), WhatsApp, Telegram, and eBay.

## Features

### 🚀 **Multi-Platform Support**
- **Email**: SMTP with DKIM signing, IMAP for replies
- **Facebook**: Page messaging, posts, comments via Graph API
- **Instagram**: Business posts, stories, comments via Graph API  
- **X (Twitter)**: Tweets, DMs, replies via API v2
- **WhatsApp**: Business messaging via Cloud API
- **Telegram**: Bot messaging via Bot API
- **eBay**: Member messaging via Buy/Sell API

### 📊 **Advanced Rate Limiting**
- Redis-based distributed token bucket algorithm
- Platform-specific rate limits and quotas
- Automatic rate limit compliance
- Graceful degradation without Redis

### 🔧 **Unified Interface**
- Consistent `send_message()`, `fetch_replies()`, `get_quota()` methods
- Universal message format across platforms
- Standardized response handling
- Comprehensive error management

## Quick Start

### Installation

```bash
pip install -r requirements_messaging.txt
```

### Basic Usage

```python
import asyncio
from src.messaging import EmailGateway, FacebookGateway, Message, MessageType

# Email Gateway
email_config = {
    'smtp_host': 'smtp.gmail.com',
    'smtp_port': 587,
    'username': 'your_email@gmail.com',
    'password': 'your_password',
    'from_email': 'your_email@gmail.com'
}

email_gateway = EmailGateway(email_config)

# Send an email
message = Message(
    content="Hello from the messaging gateway!",
    message_type=MessageType.TEXT,
    recipient="recipient@example.com",
    subject="Test Message"
)

async def send_email():
    response = await email_gateway.send_message(message)
    print(f"Email sent: {response.success}, ID: {response.message_id}")

asyncio.run(send_email())
```

## Platform Configuration

### Email Gateway

```python
email_config = {
    'smtp_host': 'smtp.gmail.com',
    'smtp_port': 587,
    'username': 'your_email@gmail.com', 
    'password': 'your_app_password',
    'from_email': 'your_email@gmail.com',
    'use_tls': True,
    # Optional DKIM
    'dkim_private_key': 'your_dkim_private_key',
    'dkim_selector': 'default',
    'dkim_domain': 'yourdomain.com',
    # Optional IMAP for replies
    'imap_host': 'imap.gmail.com',
    'imap_port': 993
}
```

### Facebook Gateway

```python
facebook_config = {
    'access_token': 'your_page_access_token',
    'page_id': 'your_facebook_page_id',
    'app_id': 'your_app_id',
    'app_secret': 'your_app_secret',
    'webhook_verify_token': 'your_webhook_token',
    'api_version': 'v18.0'
}
```

### Instagram Gateway  

```python
instagram_config = {
    'access_token': 'your_instagram_access_token',
    'instagram_account_id': 'your_instagram_business_id',
    'facebook_page_id': 'connected_facebook_page_id',
    'api_version': 'v18.0'
}
```

### X (Twitter) Gateway

```python
x_config = {
    'bearer_token': 'your_bearer_token',
    # Optional for OAuth 1.0a
    'api_key': 'your_api_key',
    'api_secret': 'your_api_secret', 
    'access_token': 'your_access_token',
    'access_token_secret': 'your_access_token_secret',
    'user_id': 'your_user_id'
}
```

### WhatsApp Gateway

```python
whatsapp_config = {
    'access_token': 'your_whatsapp_access_token',
    'phone_number_id': 'your_phone_number_id',
    'webhook_verify_token': 'your_webhook_token',
    'business_account_id': 'your_business_account_id',
    'api_version': 'v18.0'
}
```

### Telegram Gateway

```python
telegram_config = {
    'bot_token': 'your_bot_token',
    'webhook_url': 'https://yourdomain.com/webhook',
    'webhook_secret': 'your_webhook_secret',
    'parse_mode': 'HTML'  # or 'Markdown', 'MarkdownV2'
}
```

### eBay Gateway

```python
ebay_config = {
    'access_token': 'your_ebay_access_token',
    'app_id': 'your_ebay_app_id',
    'environment': 'production',  # or 'sandbox'
    'marketplace_id': 'EBAY_US',
    'refresh_token': 'your_refresh_token'
}
```

## Rate Limiting

### Redis Configuration

```python
from src.messaging import RateLimiter

# Configure Redis rate limiter
rate_limiter = RateLimiter(
    redis_url="redis://localhost:6379/0",
    key_prefix="messaging:ratelimit"
)

# Platform-specific rate limits are automatically applied
```

### Rate Limit Decorator

```python
from src.messaging.rate_limiter import rate_limit

class CustomGateway(BaseGateway):
    @rate_limit('email')
    async def send_message(self, message):
        # Automatically rate limited
        pass
```

## Message Types

```python
from src.messaging import MessageType

# Supported message types
MessageType.TEXT      # Plain text messages
MessageType.IMAGE     # Image with optional caption
MessageType.VIDEO     # Video with optional caption  
MessageType.AUDIO     # Audio files
MessageType.DOCUMENT  # Document attachments
MessageType.LOCATION  # Location sharing
MessageType.CONTACT   # Contact information
MessageType.TEMPLATE  # Template messages (WhatsApp)
```

## Advanced Usage

### Media Messages

```python
# Image message
image_message = Message(
    content="Check out this image!",
    message_type=MessageType.IMAGE,
    recipient="user@example.com",
    attachments=["path/to/image.jpg"]
)

# Video message
video_message = Message(
    content="Here's a video",
    message_type=MessageType.VIDEO,
    recipient="chat_id",
    attachments=["https://example.com/video.mp4"]
)
```

### Template Messages (WhatsApp)

```python
template_message = Message(
    content="Template body",
    message_type=MessageType.TEMPLATE,
    recipient="1234567890",
    metadata={
        'template_name': 'hello_world',
        'language_code': 'en',
        'parameters': ['John', 'Doe']
    }
)
```

### Webhook Handling

```python
# Process incoming webhooks
async def handle_webhook(platform_gateway, webhook_data):
    messages = await platform_gateway.handle_webhook(webhook_data)
    
    for message in messages:
        print(f"Received: {message.content} from {message.recipient}")
        
        # Auto-reply
        reply = Message(
            content="Thanks for your message!",
            message_type=MessageType.TEXT,
            recipient=message.recipient
        )
        await platform_gateway.send_message(reply)
```

### Quota Monitoring

```python
# Check quota for all gateways
async def check_quotas(gateways):
    for name, gateway in gateways.items():
        quota = await gateway.get_quota()
        print(f"{name}: {quota.remaining}/{quota.total} remaining")
        
        if quota.remaining < 10:
            print(f"⚠️ Low quota for {name}")
```

### Batch Operations

```python
# Send to multiple platforms
async def broadcast_message(content, gateways, recipients):
    message = Message(content=content, message_type=MessageType.TEXT)
    
    tasks = []
    for platform, gateway in gateways.items():
        message.recipient = recipients[platform]
        tasks.append(gateway.send_message(message))
    
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    for platform, result in zip(gateways.keys(), results):
        if isinstance(result, Exception):
            print(f"❌ {platform}: {result}")
        else:
            print(f"✅ {platform}: {result.message_id}")
```

## Platform-Specific Features

### Email
- DKIM signature validation
- HTML and plain text support
- Attachment handling
- IMAP reply fetching

### Facebook/Instagram
- Page posting and messaging
- Story creation
- Comment management
- Webhook integration

### X (Twitter)
- Tweet creation and replies
- Media uploads (chunked)
- Direct messaging
- Mention tracking

### WhatsApp
- Business messaging
- Template messages
- Media sharing
- Read receipts

### Telegram
- Rich formatting (HTML/Markdown)
- Inline keyboards
- File uploads/downloads
- Bot commands

### eBay
- Member messaging
- Item inquiries
- Order communications
- Attachment support

## Error Handling

```python
try:
    response = await gateway.send_message(message)
    if response.success:
        print(f"Message sent: {response.message_id}")
    else:
        print(f"Failed: {response.error}")
except Exception as e:
    print(f"Gateway error: {e}")
```

## Testing

```bash
# Run tests
pytest src/messaging/tests/

# Test specific gateway
pytest src/messaging/tests/test_email_gateway.py

# Test with coverage
pytest --cov=src.messaging src/messaging/tests/
```

## Platform Setup Requirements

### Facebook/Instagram
1. Create Meta Developer account
2. Create Facebook App
3. Add Instagram Basic Display product
4. Request app review for messaging permissions
5. Generate Page access tokens

### X (Twitter)  
1. Apply for Twitter Developer account
2. Create Twitter App
3. Generate API keys and tokens
4. Configure OAuth settings
5. Request elevated access if needed

### WhatsApp
1. Create Meta Business account
2. Set up WhatsApp Business Account
3. Add phone number
4. Request Cloud API access
5. Configure webhooks

### Telegram
1. Create bot with @BotFather
2. Get bot token
3. Configure bot settings
4. Set up webhooks (optional)

### eBay
1. Create eBay Developer account
2. Register application
3. Configure OAuth settings
4. Get production access
5. Generate user tokens

## Rate Limits Summary

| Platform | Limit | Window | Notes |
|----------|-------|--------|-------|
| Email | 100 | Hour | Varies by provider |
| Facebook | 200 | Hour | App review increases limits |
| Instagram | 200 | Hour | Shared with Facebook |
| X (Twitter) | 300 | 15 min | Per endpoint |
| WhatsApp | 1000 | Day | Tiered based on quality |
| Telegram | 30 | Second | Per bot |
| eBay | 5000 | Day | Per application |

## Security Considerations

- Store API keys and tokens securely
- Use environment variables for sensitive data
- Implement webhook signature verification
- Enable 2FA on developer accounts
- Regularly rotate access tokens
- Monitor API usage and quota

## Troubleshooting

### Common Issues

1. **Rate Limiting**: Check quota with `get_quota()` method
2. **Authentication**: Verify tokens and permissions
3. **Webhooks**: Ensure HTTPS and proper verification
4. **Media Upload**: Check file size and format limits
5. **Templates**: Verify WhatsApp template approval

### Debug Mode

```python
import logging
logging.basicConfig(level=logging.DEBUG)

# Enable detailed logging
gateway.logger.setLevel(logging.DEBUG)
```

## Contributing

1. Fork the repository
2. Create feature branch
3. Add tests for new functionality
4. Ensure all tests pass
5. Submit pull request

## License

MIT License - see LICENSE file for details.

---

For detailed API documentation and examples, see the individual gateway files in the `src/messaging/` directory.

