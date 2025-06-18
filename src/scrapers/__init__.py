"""
Scraper Framework Package

This package provides a comprehensive web scraping framework with:
- Base spider class with advanced features
- Site-specific plugins for eBay, Catawiki, phpBB forums, and Instagram
- Rotating proxies and User-Agents
- Exponential back-off and circuit-breaker patterns
- CAPTCHA handling with 2Captcha/Playwright fallback
- Async SQLModel integration for PostgreSQL
"""

from .base_spider import (
    BaseSpider,
    ProxyConfig,
    CircuitBreakerState,
    CaptchaHandler,
    ContactPipeline,
    Contact,
    ScrapingStatus
)

from .ebay import EbaySpider
from .catawiki import CatawikiSpider
from .forum_phpbb import ForumPhpbbSpider
from .instagram import InstagramSpider

__version__ = "1.0.0"

__all__ = [
    "BaseSpider",
    "ProxyConfig", 
    "CircuitBreakerState",
    "CaptchaHandler",
    "ContactPipeline",
    "Contact",
    "ScrapingStatus",
    "EbaySpider",
    "CatawikiSpider", 
    "ForumPhpbbSpider",
    "InstagramSpider"
]


def create_spider(spider_type: str, **kwargs):
    """
    Factory function to create spider instances
    
    Args:
        spider_type: Type of spider to create ('ebay', 'catawiki', 'forum_phpbb', 'instagram')
        **kwargs: Additional arguments to pass to spider constructor
    
    Returns:
        Spider instance
    """
    spider_classes = {
        'ebay': EbaySpider,
        'catawiki': CatawikiSpider,
        'forum_phpbb': ForumPhpbbSpider,
        'instagram': InstagramSpider
    }
    
    if spider_type not in spider_classes:
        raise ValueError(f"Unknown spider type: {spider_type}. Available: {list(spider_classes.keys())}")
    
    return spider_classes[spider_type](**kwargs)


def get_available_spiders():
    """Get list of available spider types"""
    return ['ebay', 'catawiki', 'forum_phpbb', 'instagram']

