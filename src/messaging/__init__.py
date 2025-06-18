"""
Multi-Platform Messaging Gateway System
=======================================

This package provides a unified interface for sending messages across multiple platforms
including Email, Facebook, Instagram, X (Twitter), WhatsApp, Telegram, and eBay.

Each gateway implements:
- send_message(): Send messages to the platform
- fetch_replies(): Retrieve responses/replies  
- get_quota(): Check remaining API quota/rate limits

Features:
- Rate limiting with Redis token bucket
- Unified message interface
- Platform-specific optimizations
- Comprehensive error handling
"""

from .base_gateway import BaseGateway, MessageType, MessageResponse
from .rate_limiter import rate_limit, RateLimiter
from .email_gateway import EmailGateway
from .fb_gateway import FacebookGateway
from .ig_gateway import InstagramGateway
from .x_gateway import XGateway
from .wa_gateway import WhatsAppGateway
from .tg_gateway import TelegramGateway
from .ebay_gateway import EbayGateway

__all__ = [
    'BaseGateway',
    'MessageType', 
    'MessageResponse',
    'rate_limit',
    'RateLimiter',
    'EmailGateway',
    'FacebookGateway', 
    'InstagramGateway',
    'XGateway',
    'WhatsAppGateway',
    'TelegramGateway',
    'EbayGateway'
]

__version__ = "1.0.0"

