"""
Example Usage of the Scraper Framework

This script demonstrates how to use the various spiders for collecting
contact information from different platforms.
"""

import asyncio
import logging
from typing import List
from src.scrapers import (
    create_spider, 
    ProxyConfig,
    EbaySpider, 
    CatawikiSpider, 
    ForumPhpbbSpider, 
    InstagramSpider
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def example_ebay_scraping():
    """Example of using the eBay spider"""
    logger.info("Starting eBay scraping example...")
    
    # Configure proxy if available
    proxies = [
        ProxyConfig(host="proxy1.example.com", port=8080, username="user", password="pass"),
        ProxyConfig(host="proxy2.example.com", port=8080)
    ]
    
    # Create eBay spider
    spider = create_spider(
        'ebay',
        proxies=proxies,
        twocaptcha_api_key="your_2captcha_api_key",  # Optional
        database_url="postgresql://user:pass@localhost/contacts",
        rate_limit=2.0  # 2 seconds between requests
    )
    
    # Run the spider
    await spider.run()
    
    logger.info(f"eBay scraping completed. Failed URLs: {len(spider.failed_urls)}")


async def example_catawiki_scraping():
    """Example of using the Catawiki spider"""
    logger.info("Starting Catawiki scraping example...")
    
    spider = CatawikiSpider(
        database_url="sqlite:///catawiki_contacts.db",
        rate_limit=1.5
    )
    
    await spider.run()
    
    logger.info(f"Catawiki scraping completed. Failed URLs: {len(spider.failed_urls)}")


async def example_forum_scraping():
    """Example of using the phpBB forum spider"""
    logger.info("Starting forum scraping example...")
    
    # Custom forum URLs
    custom_forums = [
        "https://www.coincollectorsforum.com/",
        "https://www.numismaticforums.net/",
        "https://www.collectingworld.com/forum/"
    ]
    
    spider = ForumPhpbbSpider(
        forum_urls=custom_forums,
        database_url="sqlite:///forum_contacts.db",
        rate_limit=1.0
    )
    
    await spider.run()
    
    logger.info(f"Forum scraping completed. Failed URLs: {len(spider.failed_urls)}")


async def example_instagram_scraping():
    """Example of using the Instagram spider"""
    logger.info("Starting Instagram scraping example...")
    
    spider = InstagramSpider(
        database_url="sqlite:///instagram_contacts.db",
        rate_limit=3.0  # Instagram is more strict
    )
    
    await spider.run()
    
    logger.info(f"Instagram scraping completed. Failed URLs: {len(spider.failed_urls)}")


async def example_multi_platform_scraping():
    """Example of running multiple spiders concurrently"""
    logger.info("Starting multi-platform scraping...")
    
    # Create all spiders
    ebay_spider = create_spider('ebay', database_url="sqlite:///all_contacts.db")
    catawiki_spider = create_spider('catawiki', database_url="sqlite:///all_contacts.db")
    forum_spider = create_spider('forum_phpbb', database_url="sqlite:///all_contacts.db")
    instagram_spider = create_spider('instagram', database_url="sqlite:///all_contacts.db")
    
    # Run all spiders concurrently
    tasks = [
        ebay_spider.run(),
        catawiki_spider.run(),
        forum_spider.run(),
        instagram_spider.run()
    ]
    
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    for i, result in enumerate(results):
        spider_names = ['eBay', 'Catawiki', 'Forum', 'Instagram']
        if isinstance(result, Exception):
            logger.error(f"{spider_names[i]} spider failed: {result}")
        else:
            logger.info(f"{spider_names[i]} spider completed successfully")


async def example_custom_configuration():
    """Example with custom configuration and error handling"""
    logger.info("Starting custom configuration example...")
    
    try:
        # Custom user agents
        custom_user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        ]
        
        # Custom proxy configuration
        proxies = [
            ProxyConfig(host="127.0.0.1", port=8080, protocol="http"),
            ProxyConfig(host="127.0.0.1", port=8081, protocol="socks5")
        ]
        
        spider = EbaySpider(
            proxies=proxies,
            user_agents=custom_user_agents,
            database_url="postgresql://user:pass@localhost/scraper_db",
            rate_limit=1.5,
            max_retries=5,
            twocaptcha_api_key="your_api_key_here"
        )
        
        # Get start URLs (can be customized)
        start_urls = spider.get_start_urls()
        logger.info(f"Spider will process {len(start_urls)} URLs")
        
        # Run spider
        await spider.run()
        
        # Check results
        logger.info(f"Scraping completed. Failed URLs: {len(spider.failed_urls)}")
        if spider.failed_urls:
            logger.warning(f"Failed URLs: {list(spider.failed_urls)[:5]}...")  # Show first 5
        
    except Exception as e:
        logger.error(f"Custom configuration example failed: {e}")


def example_database_query():
    """Example of querying the collected data"""
    from sqlmodel import create_engine, Session, select
    from src.scrapers import Contact
    
    logger.info("Querying collected contacts...")
    
    engine = create_engine("sqlite:///all_contacts.db")
    
    with Session(engine) as session:
        # Get all contacts
        contacts = session.exec(select(Contact)).all()
        logger.info(f"Total contacts in database: {len(contacts)}")
        
        # Get contacts by platform
        ebay_contacts = session.exec(
            select(Contact).where(Contact.source == "ebay")
        ).all()
        logger.info(f"eBay contacts: {len(ebay_contacts)}")
        
        # Get contacts with email addresses
        email_contacts = session.exec(
            select(Contact).where(Contact.email != "")
        ).all()
        logger.info(f"Contacts with email: {len(email_contacts)}")
        
        # Get contacts with phone numbers
        phone_contacts = session.exec(
            select(Contact).where(Contact.phone != "")
        ).all()
        logger.info(f"Contacts with phone: {len(phone_contacts)}")
        
        # Show sample contacts
        if contacts:
            logger.info("Sample contacts:")
            for contact in contacts[:3]:
                logger.info(f"  - {contact.name} ({contact.source}): {contact.email}")


async def main():
    """Main function to run examples"""
    logger.info("=== Scraper Framework Examples ===")
    
    # Choose which example to run
    examples = {
        "1": ("eBay Scraping", example_ebay_scraping),
        "2": ("Catawiki Scraping", example_catawiki_scraping), 
        "3": ("Forum Scraping", example_forum_scraping),
        "4": ("Instagram Scraping", example_instagram_scraping),
        "5": ("Multi-Platform Scraping", example_multi_platform_scraping),
        "6": ("Custom Configuration", example_custom_configuration),
        "7": ("Database Query", lambda: example_database_query())
    }
    
    print("\nAvailable examples:")
    for key, (name, _) in examples.items():
        print(f"{key}. {name}")
    
    # For demo purposes, run the custom configuration example
    # In practice, you would uncomment the desired example
    
    # await example_custom_configuration()
    
    # Or run all examples sequentially:
    # for name, func in examples.values():
    #     logger.info(f"\n--- Running {name} ---")
    #     try:
    #         if asyncio.iscoroutinefunction(func):
    #             await func()
    #         else:
    #             func()
    #     except Exception as e:
    #         logger.error(f"Example failed: {e}")
    
    logger.info("Example script completed!")


if __name__ == "__main__":
    # Run the examples
    asyncio.run(main())

