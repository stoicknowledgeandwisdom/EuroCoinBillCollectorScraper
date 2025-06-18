"""
Base Spider Framework for Web Scraping with Advanced Features

This module provides an abstract base class for web scraping with:
- Rotating proxies and User-Agents
- Exponential back-off and circuit-breaker patterns
- CAPTCHA handling with 2Captcha/Playwright fallback
- Async SQLModel integration for PostgreSQL
"""

import asyncio
import json
import logging
import random
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple, Union
from urllib.parse import urljoin, urlparse
import aiohttp
import playwright
from playwright.async_api import async_playwright, Page, Browser, BrowserContext
from sqlmodel import SQLModel, Field, create_engine, Session, select
import requests
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type


# Logging setup
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ScrapingStatus(Enum):
    """Enumeration for scraping status"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress" 
    SUCCESS = "success"
    FAILED = "failed"
    CAPTCHA_REQUIRED = "captcha_required"
    BLOCKED = "blocked"
    RATE_LIMITED = "rate_limited"


@dataclass
class ProxyConfig:
    """Configuration for proxy settings"""
    host: str
    port: int
    username: Optional[str] = None
    password: Optional[str] = None
    protocol: str = "http"
    
    def to_url(self) -> str:
        if self.username and self.password:
            return f"{self.protocol}://{self.username}:{self.password}@{self.host}:{self.port}"
        return f"{self.protocol}://{self.host}:{self.port}"


@dataclass
class CircuitBreakerState:
    """Circuit breaker state management"""
    failure_count: int = 0
    last_failure_time: Optional[float] = None
    state: str = "closed"  # closed, open, half-open
    failure_threshold: int = 5
    recovery_timeout: int = 60
    
    def should_attempt(self) -> bool:
        if self.state == "closed":
            return True
        elif self.state == "open":
            if time.time() - (self.last_failure_time or 0) > self.recovery_timeout:
                self.state = "half-open"
                return True
            return False
        else:  # half-open
            return True
    
    def record_success(self):
        self.failure_count = 0
        self.state = "closed"
        self.last_failure_time = None
    
    def record_failure(self):
        self.failure_count += 1
        self.last_failure_time = time.time()
        if self.failure_count >= self.failure_threshold:
            self.state = "open"


class CaptchaHandler:
    """Handles CAPTCHA solving with 2Captcha and Playwright fallback"""
    
    def __init__(self, twocaptcha_api_key: Optional[str] = None):
        self.twocaptcha_api_key = twocaptcha_api_key
        self.twocaptcha_base_url = "http://2captcha.com"
    
    async def solve_recaptcha(self, site_key: str, page_url: str, page: Optional[Page] = None) -> Optional[str]:
        """Solve reCAPTCHA using 2Captcha or Playwright fallback"""
        if self.twocaptcha_api_key:
            try:
                return await self._solve_with_2captcha(site_key, page_url)
            except Exception as e:
                logger.warning(f"2Captcha failed: {e}, falling back to Playwright")
        
        if page:
            return await self._solve_with_playwright(page)
        
        return None
    
    async def _solve_with_2captcha(self, site_key: str, page_url: str) -> Optional[str]:
        """Solve CAPTCHA using 2Captcha service"""
        # Submit CAPTCHA
        submit_data = {
            'key': self.twocaptcha_api_key,
            'method': 'userrecaptcha',
            'googlekey': site_key,
            'pageurl': page_url,
            'json': 1
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(f"{self.twocaptcha_base_url}/in.php", data=submit_data) as response:
                result = await response.json()
                if result['status'] != 1:
                    raise Exception(f"Failed to submit CAPTCHA: {result.get('error_text', 'Unknown error')}")
                
                captcha_id = result['request']
        
        # Poll for result
        for _ in range(30):  # 5 minutes max wait
            await asyncio.sleep(10)
            
            result_url = f"{self.twocaptcha_base_url}/res.php?key={self.twocaptcha_api_key}&action=get&id={captcha_id}&json=1"
            async with aiohttp.ClientSession() as session:
                async with session.get(result_url) as response:
                    result = await response.json()
                    
                    if result['status'] == 1:
                        return result['request']
                    elif result['error_text'] != 'CAPCHA_NOT_READY':
                        raise Exception(f"CAPTCHA solving failed: {result.get('error_text', 'Unknown error')}")
        
        raise Exception("CAPTCHA solving timeout")
    
    async def _solve_with_playwright(self, page: Page) -> Optional[str]:
        """Fallback CAPTCHA solving using Playwright interaction"""
        try:
            # Wait for CAPTCHA iframe and handle basic interaction
            await page.wait_for_selector('iframe[src*="recaptcha"]', timeout=5000)
            logger.info("CAPTCHA detected - manual intervention may be required")
            
            # For demonstration - in production you'd implement more sophisticated handling
            await page.wait_for_timeout(30000)  # Wait 30s for manual solving
            return "manual_solve_required"
            
        except Exception as e:
            logger.error(f"Playwright CAPTCHA handling failed: {e}")
            return None


class ContactPipeline:
    """Pipeline for processing and storing contact information"""
    
    def __init__(self, database_url: str):
        self.engine = create_engine(database_url)
        SQLModel.metadata.create_all(self.engine)
    
    async def process_contact(self, contact_data: Dict[str, Any], source: str) -> bool:
        """Process and store contact information"""
        try:
            # Validate and normalize contact data
            normalized_contact = self._normalize_contact(contact_data, source)
            
            # Store in database
            with Session(self.engine) as session:
                # Check for duplicates
                existing = session.exec(
                    select(Contact).where(Contact.email == normalized_contact.get('email'))
                ).first()
                
                if not existing:
                    contact = Contact(**normalized_contact)
                    session.add(contact)
                    session.commit()
                    logger.info(f"Stored new contact from {source}: {contact.email}")
                    return True
                else:
                    logger.info(f"Duplicate contact skipped: {normalized_contact.get('email')}")
                    return False
                    
        except Exception as e:
            logger.error(f"Failed to process contact: {e}")
            return False
    
    def _normalize_contact(self, data: Dict[str, Any], source: str) -> Dict[str, Any]:
        """Normalize contact data format"""
        return {
            'email': data.get('email', '').lower().strip(),
            'name': data.get('name', '').strip(),
            'phone': data.get('phone', '').strip(),
            'address': data.get('address', '').strip(),
            'source': source,
            'additional_data': json.dumps({k: v for k, v in data.items() 
                                        if k not in ['email', 'name', 'phone', 'address']})
        }


class Contact(SQLModel, table=True):
    """Contact model for database storage"""
    id: Optional[int] = Field(default=None, primary_key=True)
    email: str = Field(index=True)
    name: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    source: str = Field(index=True)
    additional_data: Optional[str] = None
    created_at: Optional[str] = Field(default_factory=lambda: str(time.time()))


class BaseSpider(ABC):
    """
    Abstract base class for web spiders with advanced features
    """
    
    def __init__(
        self,
        name: str,
        proxies: Optional[List[ProxyConfig]] = None,
        user_agents: Optional[List[str]] = None,
        twocaptcha_api_key: Optional[str] = None,
        database_url: str = "sqlite:///contacts.db",
        rate_limit: float = 1.0,
        max_retries: int = 3,
        **kwargs
    ):
        self.name = name
        self.proxies = proxies or []
        self.user_agents = user_agents or self._default_user_agents()
        self.rate_limit = rate_limit
        self.max_retries = max_retries
        
        # Circuit breaker per domain
        self.circuit_breakers: Dict[str, CircuitBreakerState] = {}
        
        # CAPTCHA handler
        self.captcha_handler = CaptchaHandler(twocaptcha_api_key)
        
        # Contact pipeline
        self.contact_pipeline = ContactPipeline(database_url)
        
        # Session management
        self.session: Optional[aiohttp.ClientSession] = None
        self.browser: Optional[Browser] = None
        self.playwright_context = None
        
        # Request tracking
        self.request_count = 0
        self.last_request_time = 0
        self.failed_urls: Set[str] = set()
        
        logger.info(f"Initialized spider: {self.name}")
    
    def _default_user_agents(self) -> List[str]:
        """Default user agents for rotation"""
        return [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:121.0) Gecko/20100101 Firefox/121.0',
        ]
    
    def _get_random_proxy(self) -> Optional[ProxyConfig]:
        """Get a random proxy from the configured list"""
        return random.choice(self.proxies) if self.proxies else None
    
    def _get_random_user_agent(self) -> str:
        """Get a random user agent"""
        return random.choice(self.user_agents)
    
    def _get_domain(self, url: str) -> str:
        """Extract domain from URL"""
        return urlparse(url).netloc
    
    def _get_circuit_breaker(self, url: str) -> CircuitBreakerState:
        """Get or create circuit breaker for domain"""
        domain = self._get_domain(url)
        if domain not in self.circuit_breakers:
            self.circuit_breakers[domain] = CircuitBreakerState()
        return self.circuit_breakers[domain]
    
    async def _enforce_rate_limit(self):
        """Enforce rate limiting between requests"""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        
        if time_since_last < self.rate_limit:
            sleep_time = self.rate_limit - time_since_last
            await asyncio.sleep(sleep_time)
        
        self.last_request_time = time.time()
    
    async def _init_session(self):
        """Initialize aiohttp session with proxy and headers"""
        if self.session and not self.session.closed:
            return
        
        proxy = self._get_random_proxy()
        headers = {
            'User-Agent': self._get_random_user_agent(),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        }
        
        connector = aiohttp.TCPConnector(limit=10, limit_per_host=5)
        timeout = aiohttp.ClientTimeout(total=30, connect=10)
        
        self.session = aiohttp.ClientSession(
            headers=headers,
            connector=connector,
            timeout=timeout,
            proxy=proxy.to_url() if proxy else None
        )
    
    async def _init_playwright(self):
        """Initialize Playwright browser context"""
        if self.browser:
            return
            
        self.playwright_context = await async_playwright().start()
        proxy = self._get_random_proxy()
        
        self.browser = await self.playwright_context.chromium.launch(
            headless=True,
            proxy={'server': proxy.to_url()} if proxy else None
        )
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type((aiohttp.ClientError, asyncio.TimeoutError))
    )
    async def fetch_url(self, url: str, use_playwright: bool = False) -> Optional[Tuple[str, Dict[str, Any]]]:
        """
        Fetch URL with circuit breaker, retry logic, and CAPTCHA handling
        
        Returns:
            Tuple of (content, metadata) or None if failed
        """
        circuit_breaker = self._get_circuit_breaker(url)
        
        if not circuit_breaker.should_attempt():
            logger.warning(f"Circuit breaker open for {self._get_domain(url)}")
            return None
        
        await self._enforce_rate_limit()
        
        try:
            if use_playwright:
                return await self._fetch_with_playwright(url)
            else:
                return await self._fetch_with_aiohttp(url)
                
        except Exception as e:
            circuit_breaker.record_failure()
            logger.error(f"Failed to fetch {url}: {e}")
            raise
    
    async def _fetch_with_aiohttp(self, url: str) -> Optional[Tuple[str, Dict[str, Any]]]:
        """Fetch URL using aiohttp"""
        await self._init_session()
        
        async with self.session.get(url) as response:
            if response.status == 200:
                content = await response.text()
                metadata = {
                    'status_code': response.status,
                    'headers': dict(response.headers),
                    'url': str(response.url),
                    'method': 'aiohttp'
                }
                self._get_circuit_breaker(url).record_success()
                return content, metadata
            else:
                raise aiohttp.ClientError(f"HTTP {response.status}")
    
    async def _fetch_with_playwright(self, url: str) -> Optional[Tuple[str, Dict[str, Any]]]:
        """Fetch URL using Playwright with CAPTCHA handling"""
        await self._init_playwright()
        
        context = await self.browser.new_context(
            user_agent=self._get_random_user_agent(),
            viewport={'width': 1920, 'height': 1080}
        )
        
        page = await context.new_page()
        
        try:
            response = await page.goto(url, wait_until='networkidle')
            
            # Check for CAPTCHA
            captcha_selectors = [
                'iframe[src*="recaptcha"]',
                '.g-recaptcha',
                '#captcha',
                '.captcha-container'
            ]
            
            for selector in captcha_selectors:
                try:
                    await page.wait_for_selector(selector, timeout=2000)
                    logger.info(f"CAPTCHA detected on {url}")
                    
                    # Attempt to solve CAPTCHA
                    captcha_solution = await self.captcha_handler.solve_recaptcha(
                        site_key="", # Would need to extract from page
                        page_url=url,
                        page=page
                    )
                    
                    if captcha_solution:
                        logger.info("CAPTCHA solved, continuing...")
                        await page.wait_for_timeout(2000)
                    else:
                        logger.warning("CAPTCHA could not be solved")
                        return None
                        
                    break
                except:
                    continue
            
            content = await page.content()
            metadata = {
                'status_code': response.status if response else 200,
                'url': page.url,
                'method': 'playwright'
            }
            
            self._get_circuit_breaker(url).record_success()
            return content, metadata
            
        finally:
            await context.close()
    
    @abstractmethod
    async def parse(self, content: str, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Parse content and extract data
        
        Args:
            content: Raw HTML/text content
            metadata: Request metadata (headers, url, etc.)
            
        Returns:
            List of extracted data dictionaries
        """
        pass
    
    @abstractmethod
    def get_start_urls(self) -> List[str]:
        """
        Get list of starting URLs for the spider
        
        Returns:
            List of URLs to scrape
        """
        pass
    
    async def run(self):
        """Main spider execution method"""
        logger.info(f"Starting spider: {self.name}")
        
        try:
            start_urls = self.get_start_urls()
            logger.info(f"Processing {len(start_urls)} URLs")
            
            # Process URLs concurrently with semaphore for rate limiting
            semaphore = asyncio.Semaphore(5)  # Max 5 concurrent requests
            
            async def process_url(url: str):
                async with semaphore:
                    try:
                        # Determine if Playwright is needed (can be overridden in subclasses)
                        use_playwright = await self.should_use_playwright(url)
                        
                        result = await self.fetch_url(url, use_playwright=use_playwright)
                        if result:
                            content, metadata = result
                            parsed_data = await self.parse(content, metadata)
                            
                            # Process each contact through the pipeline
                            for data in parsed_data:
                                await self.contact_pipeline.process_contact(data, self.name)
                            
                            logger.info(f"Processed {len(parsed_data)} items from {url}")
                        else:
                            self.failed_urls.add(url)
                            
                    except Exception as e:
                        logger.error(f"Error processing {url}: {e}")
                        self.failed_urls.add(url)
            
            # Execute all URL processing tasks
            tasks = [process_url(url) for url in start_urls]
            await asyncio.gather(*tasks, return_exceptions=True)
            
            logger.info(f"Spider {self.name} completed. Failed URLs: {len(self.failed_urls)}")
            
        finally:
            await self.cleanup()
    
    async def should_use_playwright(self, url: str) -> bool:
        """
        Determine if Playwright should be used for this URL
        Override in subclasses for site-specific logic
        """
        return False
    
    async def cleanup(self):
        """Cleanup resources"""
        if self.session and not self.session.closed:
            await self.session.close()
        
        if self.browser:
            await self.browser.close()
        
        if self.playwright_context:
            await self.playwright_context.stop()
        
        logger.info(f"Cleaned up spider: {self.name}")

