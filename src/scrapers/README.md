# Scraper Framework Core

A comprehensive web scraping framework designed for collecting contact information from various platforms, with a focus on collectible marketplaces, auction sites, forums, and social media.

## Features

### Core Framework
- **Abstract Base Spider**: Extensible foundation for all site-specific spiders
- **Rotating Proxies & User-Agents**: Avoid detection and rate limiting  
- **Exponential Back-off & Circuit Breaker**: Resilient request handling
- **CAPTCHA Handler**: 2Captcha API integration with Playwright fallback
- **Async SQLModel Integration**: Direct pipeline to PostgreSQL database
- **Rate Limiting**: Configurable delays between requests
- **Retry Logic**: Robust error handling and recovery

### Site Plugins

#### 1. eBay Spider (`ebay.py`)
- **Target**: eBay marketplace seller information
- **Categories**: Coins, banknotes, stamps, antiques, collectibles
- **Data Extracted**:
  - Seller names and profiles
  - Contact information from listings and descriptions
  - Feedback scores and business indicators
  - Listing titles and prices
  - Shipping information

#### 2. Catawiki Spider (`catawiki.py`)
- **Target**: Catawiki auction platform
- **Categories**: Numismatics, collectibles, vintage items
- **Data Extracted**:
  - Auction seller profiles
  - Bid and lot information
  - Member ratings and locations
  - Contact details from descriptions
  - Social media handles

#### 3. phpBB Forum Spider (`forum_phpbb.py`)
- **Target**: Collectible and numismatic forums
- **Features**:
  - Member list scraping
  - Topic and post analysis
  - Profile information extraction
  - Buy/sell/trade post identification
  - Contact info from signatures and bios

#### 4. Instagram Spider (`instagram.py`)
- **Target**: Instagram public posts and profiles
- **Focus**: Hashtag-based discovery of collectors and dealers
- **Data Extracted**:
  - Business account information
  - Bio contact details
  - Hashtag-related accounts
  - Post captions with contact info
  - Location-based businesses

## Installation

### Dependencies
```bash
# Install scraper framework requirements
pip install -r requirements_scrapers.txt

# Install Playwright browsers
playwright install
```

### Key Dependencies
- `aiohttp`: Async HTTP client
- `playwright`: Browser automation
- `beautifulsoup4`: HTML parsing
- `sqlmodel`: Database ORM
- `tenacity`: Retry logic
- `asyncpg`: PostgreSQL async driver

## Usage

### Basic Example

```python
import asyncio
from src.scrapers import create_spider, ProxyConfig

async def main():
    # Configure proxy rotation
    proxies = [
        ProxyConfig(host="proxy1.com", port=8080, username="user", password="pass"),
        ProxyConfig(host="proxy2.com", port=8080)
    ]
    
    # Create eBay spider
    spider = create_spider(
        'ebay',
        proxies=proxies,
        database_url="postgresql://user:pass@localhost/contacts",
        rate_limit=2.0,
        twocaptcha_api_key="your_api_key"
    )
    
    # Run spider
    await spider.run()
    
    print(f"Scraping completed. Failed URLs: {len(spider.failed_urls)}")

asyncio.run(main())
```

### Multi-Platform Scraping

```python
import asyncio
from src.scrapers import create_spider

async def scrape_all_platforms():
    # Create spiders for different platforms
    spiders = [
        create_spider('ebay', database_url="sqlite:///contacts.db"),
        create_spider('catawiki', database_url="sqlite:///contacts.db"),
        create_spider('forum_phpbb', database_url="sqlite:///contacts.db"),
        create_spider('instagram', database_url="sqlite:///contacts.db")
    ]
    
    # Run all concurrently
    tasks = [spider.run() for spider in spiders]
    await asyncio.gather(*tasks, return_exceptions=True)

asyncio.run(scrape_all_platforms())
```

### Custom Configuration

```python
from src.scrapers import EbaySpider, ProxyConfig

# Custom spider with advanced configuration
spider = EbaySpider(
    proxies=[ProxyConfig(host="127.0.0.1", port=8080)],
    user_agents=[
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
    ],
    database_url="postgresql://user:pass@localhost/scraper_db",
    rate_limit=1.5,
    max_retries=5,
    twocaptcha_api_key="your_2captcha_key"
)

await spider.run()
```

## Database Schema

The framework uses SQLModel with the following Contact model:

```python
class Contact(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    email: str = Field(index=True)
    name: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    source: str = Field(index=True)  # spider name
    additional_data: Optional[str] = None  # JSON data
    created_at: Optional[str] = Field(default_factory=lambda: str(time.time()))
```

### Database Support
- **PostgreSQL**: Recommended for production
- **SQLite**: Good for development and testing
- **MySQL**: Supported via SQLModel

## Configuration

### Environment Variables
```bash
# Database
DATABASE_URL=postgresql://user:pass@localhost/contacts

# 2Captcha API
TWOCAPTCHA_API_KEY=your_api_key_here

# Proxy settings
PROXY_HOST=proxy.example.com
PROXY_PORT=8080
PROXY_USERNAME=username
PROXY_PASSWORD=password
```

### Proxy Configuration
```python
proxies = [
    ProxyConfig(
        host="proxy1.example.com",
        port=8080,
        username="user",
        password="pass",
        protocol="http"  # or "socks5"
    ),
    ProxyConfig(host="proxy2.example.com", port=8080)
]
```

## Advanced Features

### Circuit Breaker Pattern
Automatically stops requests to failing domains:
- **Failure Threshold**: 5 failures trigger circuit open
- **Recovery Timeout**: 60 seconds before retry
- **States**: closed → open → half-open → closed

### CAPTCHA Handling
1. **2Captcha Service**: Automatic solving via API
2. **Playwright Fallback**: Manual intervention support
3. **Retry Logic**: Multiple attempts with delays

### Rate Limiting
- **Per-domain**: Individual limits for each target site
- **Exponential Backoff**: Increasing delays on failures
- **Configurable**: Adjust based on site requirements

### Data Pipeline
1. **Extraction**: Parse HTML/JSON for contact information
2. **Normalization**: Clean and standardize data formats
3. **Deduplication**: Prevent duplicate contacts
4. **Storage**: Async database operations
5. **Validation**: Email and phone format checking

## Error Handling

### Retry Strategy
- **Tenacity Integration**: Exponential backoff with jitter
- **Exception Types**: Network, timeout, HTTP errors
- **Max Attempts**: Configurable retry limits
- **Circuit Breaker**: Domain-level failure tracking

### Logging
```python
import logging

# Configure detailed logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Spider-specific loggers
logger = logging.getLogger('scrapers.ebay')
```

## Performance Optimization

### Concurrency Control
- **Semaphore Limiting**: Max concurrent requests
- **Rate Limiting**: Delays between requests
- **Connection Pooling**: Reuse HTTP connections

### Memory Management
- **Session Cleanup**: Automatic resource disposal
- **Stream Processing**: Handle large result sets
- **Garbage Collection**: Explicit cleanup methods

## Security Considerations

### GDPR Compliance
- **Data Minimization**: Only collect necessary information
- **Consent Tracking**: Log data collection sources
- **Right to Erasure**: Support data deletion
- **Audit Logging**: Track all data operations

### Ethical Scraping
- **Robots.txt Respect**: Check site policies
- **Rate Limiting**: Avoid overwhelming servers
- **User-Agent Rotation**: Appear as normal users
- **Public Data Only**: No private/protected content

## Testing

### Unit Tests
```bash
# Run spider tests
pytest tests/test_scrapers.py -v

# Test specific spider
pytest tests/test_ebay_spider.py
```

### Integration Tests
```bash
# Test with real URLs (use carefully)
pytest tests/integration/ --slow
```

## Monitoring

### Metrics Collection
- **Success Rate**: Percentage of successful requests
- **Response Time**: Average request duration
- **Error Rate**: Failed requests by type
- **Data Quality**: Contact validation results

### Health Checks
```python
# Check spider health
health = await spider.health_check()
print(f"Status: {health['status']}")
print(f"Active connections: {health['connections']}")
print(f"Success rate: {health['success_rate']}")
```

## Troubleshooting

### Common Issues

1. **CAPTCHA Blocks**
   - Enable 2Captcha API
   - Increase delays between requests
   - Rotate user agents more frequently

2. **Rate Limiting**
   - Reduce request rate
   - Add more proxy servers
   - Implement longer delays

3. **Connection Errors**
   - Check proxy configuration
   - Verify network connectivity
   - Increase timeout values

4. **Data Quality Issues**
   - Review parsing selectors
   - Update for site changes
   - Validate extracted data

### Debug Mode
```python
# Enable debug logging
import logging
logging.getLogger('scrapers').setLevel(logging.DEBUG)

# Test single URL
result = await spider.fetch_url("https://example.com", use_playwright=True)
```

## Contributing

### Adding New Spiders
1. Inherit from `BaseSpider`
2. Implement `parse()` and `get_start_urls()` methods
3. Add site-specific logic
4. Update `__init__.py` imports
5. Add tests and documentation

### Example Spider Template
```python
from .base_spider import BaseSpider

class NewSiteSpider(BaseSpider):
    def __init__(self, **kwargs):
        super().__init__(name="newsite", **kwargs)
        self.base_url = "https://newsite.com"
    
    def get_start_urls(self) -> List[str]:
        return [f"{self.base_url}/search?q=collectibles"]
    
    async def parse(self, content: str, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        # Implement parsing logic
        return []
```

## License

This scraper framework is designed for legitimate business intelligence and contact discovery within legal boundaries. Users are responsible for compliance with applicable laws and website terms of service.

---

**Note**: Always respect website terms of service, implement appropriate delays, and ensure compliance with data protection regulations like GDPR.

