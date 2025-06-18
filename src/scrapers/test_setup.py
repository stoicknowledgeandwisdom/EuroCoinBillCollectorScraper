"""
Simple test to verify the scraper framework is properly set up
"""

import asyncio
import logging
from src.scrapers import create_spider, get_available_spiders

# Configure basic logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def test_imports():
    """Test that all modules can be imported correctly"""
    try:
        from src.scrapers import (
            BaseSpider, ProxyConfig, CaptchaHandler,
            EbaySpider, CatawikiSpider, ForumPhpbbSpider, InstagramSpider
        )
        logger.info("✓ All imports successful")
        return True
    except ImportError as e:
        logger.error(f"✗ Import failed: {e}")
        return False


def test_spider_creation():
    """Test spider factory function"""
    try:
        # Test available spiders
        available = get_available_spiders()
        logger.info(f"✓ Available spiders: {available}")
        
        # Test spider creation
        for spider_type in available:
            spider = create_spider(spider_type, database_url="sqlite:///test.db")
            logger.info(f"✓ Created {spider_type} spider: {type(spider).__name__}")
        
        return True
    except Exception as e:
        logger.error(f"✗ Spider creation failed: {e}")
        return False


def test_spider_configuration():
    """Test spider configuration options"""
    try:
        from src.scrapers import ProxyConfig, EbaySpider
        
        # Test proxy configuration
        proxy = ProxyConfig(host="127.0.0.1", port=8080)
        logger.info(f"✓ Proxy config: {proxy.to_url()}")
        
        # Test spider with custom config
        spider = EbaySpider(
            proxies=[proxy],
            database_url="sqlite:///test.db",
            rate_limit=1.0
        )
        
        # Test getting start URLs
        urls = spider.get_start_urls()
        logger.info(f"✓ Generated {len(urls)} start URLs")
        
        return True
    except Exception as e:
        logger.error(f"✗ Configuration test failed: {e}")
        return False


async def test_async_functionality():
    """Test async functionality without actual web requests"""
    try:
        from src.scrapers import EbaySpider
        
        spider = EbaySpider(database_url="sqlite:///test.db")
        
        # Test should_use_playwright method
        use_playwright = await spider.should_use_playwright("https://example.com")
        logger.info(f"✓ should_use_playwright: {use_playwright}")
        
        # Test parse method with empty content
        results = await spider.parse("", {"url": "https://example.com"})
        logger.info(f"✓ Parse method returns: {type(results)}")
        
        return True
    except Exception as e:
        logger.error(f"✗ Async test failed: {e}")
        return False


async def main():
    """Run all tests"""
    logger.info("=== Scraper Framework Setup Test ===")
    
    tests = [
        ("Import Test", test_imports),
        ("Spider Creation Test", test_spider_creation),
        ("Configuration Test", test_spider_configuration),
        ("Async Functionality Test", test_async_functionality)
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        logger.info(f"\n--- {test_name} ---")
        try:
            if asyncio.iscoroutinefunction(test_func):
                result = await test_func()
            else:
                result = test_func()
            
            if result:
                passed += 1
                logger.info(f"✓ {test_name} PASSED")
            else:
                logger.error(f"✗ {test_name} FAILED")
        except Exception as e:
            logger.error(f"✗ {test_name} ERROR: {e}")
    
    logger.info(f"\n=== Test Results ===")
    logger.info(f"Passed: {passed}/{total}")
    
    if passed == total:
        logger.info("🎉 All tests passed! Scraper framework is ready.")
    else:
        logger.warning("⚠️  Some tests failed. Check the logs above.")


if __name__ == "__main__":
    asyncio.run(main())

