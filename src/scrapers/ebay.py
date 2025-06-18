"""
eBay Spider Plugin

Scrapes eBay for seller contact information and listing details.
Focuses on collectible categories like coins, bills, stamps, etc.
"""

import re
import json
import logging
from typing import Dict, List, Any
from urllib.parse import urljoin, urlparse, parse_qs
from bs4 import BeautifulSoup
from .base_spider import BaseSpider, ProxyConfig

logger = logging.getLogger(__name__)


class EbaySpider(BaseSpider):
    """
    eBay spider for scraping seller information and collectible listings
    """
    
    def __init__(self, **kwargs):
        super().__init__(name="ebay", **kwargs)
        self.base_url = "https://www.ebay.com"
        self.search_categories = [
            "11116",  # Coins: World
            "11117",  # Coins: US
            "11118",  # Paper Money: World
            "11119",  # Paper Money: US
            "260",    # Stamps
            "1281",   # Antiques
        ]
        self.search_keywords = [
            "coin collection",
            "rare coins",
            "vintage bills",
            "paper money",
            "collectible currency",
            "numismatic",
            "banknotes",
            "commemorative coins"
        ]
    
    def get_start_urls(self) -> List[str]:
        """Generate eBay search URLs for collectible categories"""
        urls = []
        
        # Category-based searches
        for category in self.search_categories:
            urls.append(f"{self.base_url}/sch/i.html?_nkw=&_sacat={category}&_from=R40&_trksid=p2380057.m570.l1313")
        
        # Keyword-based searches
        for keyword in self.search_keywords:
            encoded_keyword = keyword.replace(" ", "+")
            urls.append(f"{self.base_url}/sch/i.html?_nkw={encoded_keyword}&_sacat=0&_from=R40")
        
        return urls
    
    async def should_use_playwright(self, url: str) -> bool:
        """eBay often requires JavaScript for full functionality"""
        return True
    
    async def parse(self, content: str, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Parse eBay pages to extract seller information and listings
        """
        soup = BeautifulSoup(content, 'html.parser')
        results = []
        
        # Check if we're on a search results page or individual listing
        if "/sch/" in metadata.get('url', ''):
            results.extend(await self._parse_search_results(soup, metadata))
        elif "/itm/" in metadata.get('url', ''):
            results.extend(await self._parse_listing_page(soup, metadata))
        
        return results
    
    async def _parse_search_results(self, soup: BeautifulSoup, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Parse search results page"""
        results = []
        
        # Find listing items
        listing_items = soup.find_all('div', class_='s-item__wrapper')
        
        for item in listing_items:
            try:
                # Extract listing URL
                link_elem = item.find('a', class_='s-item__link')
                if not link_elem:
                    continue
                
                listing_url = link_elem.get('href')
                if not listing_url:
                    continue
                
                # Extract basic info
                title_elem = item.find('h3', class_='s-item__title')
                title = title_elem.get_text(strip=True) if title_elem else ""
                
                price_elem = item.find('span', class_='s-item__price')
                price = price_elem.get_text(strip=True) if price_elem else ""
                
                # Extract seller info if available
                seller_elem = item.find('span', class_='s-item__seller-info-text')
                seller_name = ""
                if seller_elem:
                    seller_name = seller_elem.get_text(strip=True)
                
                # Skip if no useful info
                if not title or not listing_url:
                    continue
                
                results.append({
                    'type': 'listing',
                    'title': title,
                    'price': price,
                    'seller_name': seller_name,
                    'listing_url': listing_url,
                    'source_url': metadata.get('url', ''),
                    'platform': 'ebay'
                })
                
            except Exception as e:
                logger.error(f"Error parsing listing item: {e}")
                continue
        
        return results
    
    async def _parse_listing_page(self, soup: BeautifulSoup, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Parse individual listing page for detailed seller info"""
        results = []
        
        try:
            # Extract listing details
            title_elem = soup.find('h1', {'id': 'x-item-title-label'})
            title = title_elem.get_text(strip=True) if title_elem else ""
            
            price_elem = soup.find('span', class_='notranslate')
            price = price_elem.get_text(strip=True) if price_elem else ""
            
            # Extract seller information
            seller_info = {}
            
            # Seller name
            seller_elem = soup.find('span', class_='mbg-nw')
            if seller_elem:
                seller_info['name'] = seller_elem.get_text(strip=True)
            
            # Seller feedback
            feedback_elem = soup.find('span', class_='mbg-l')
            if feedback_elem:
                feedback_text = feedback_elem.get_text(strip=True)
                feedback_match = re.search(r'\((\d+)\)', feedback_text)
                if feedback_match:
                    seller_info['feedback_count'] = feedback_match.group(1)
            
            # Seller location
            location_elem = soup.find('div', class_='u-flL condText')
            if location_elem:
                seller_info['location'] = location_elem.get_text(strip=True)
            
            # Extract contact clues from description
            description_elem = soup.find('div', {'id': 'desc_div'}) or soup.find('div', class_='x-item-description-text')
            description = ""
            if description_elem:
                description = description_elem.get_text()
                
                # Look for contact information in description
                email_matches = re.findall(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', description)
                phone_matches = re.findall(r'(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}', description)
                
                if email_matches:
                    seller_info['email'] = email_matches[0]
                if phone_matches:
                    seller_info['phone'] = phone_matches[0]
            
            # Shipping information (may contain location details)
            shipping_elem = soup.find('div', {'id': 'shipping-section'})
            shipping_info = ""
            if shipping_elem:
                shipping_info = shipping_elem.get_text()
            
            # Item specifics (may contain collector information)
            specifics = {}
            specifics_section = soup.find('div', class_='u-flL condText')
            if specifics_section:
                rows = specifics_section.find_all('div', class_='u-flL ux-layout-row')
                for row in rows:
                    cells = row.find_all('div', class_='u-flL ux-layout-cell')
                    if len(cells) >= 2:
                        key = cells[0].get_text(strip=True)
                        value = cells[1].get_text(strip=True)
                        specifics[key] = value
            
            # Build result
            if seller_info.get('name'):
                result = {
                    'name': seller_info.get('name', ''),
                    'email': seller_info.get('email', ''),
                    'phone': seller_info.get('phone', ''),
                    'address': seller_info.get('location', ''),
                    'platform': 'ebay',
                    'listing_title': title,
                    'listing_price': price,
                    'listing_url': metadata.get('url', ''),
                    'feedback_count': seller_info.get('feedback_count', ''),
                    'description_snippet': description[:500] if description else '',
                    'shipping_info': shipping_info[:200] if shipping_info else '',
                    'item_specifics': json.dumps(specifics) if specifics else '',
                    'seller_type': 'individual' if int(seller_info.get('feedback_count', '0')) < 100 else 'business'
                }
                results.append(result)
            
        except Exception as e:
            logger.error(f"Error parsing listing page: {e}")
        
        return results
    
    async def _extract_seller_profile_url(self, soup: BeautifulSoup) -> str:
        """Extract seller profile URL for additional information"""
        try:
            profile_elem = soup.find('a', {'class': 'mbg-nw'})
            if profile_elem:
                href = profile_elem.get('href')
                if href:
                    return urljoin(self.base_url, href)
        except:
            pass
        return ""
    
    def _extract_contact_from_text(self, text: str) -> Dict[str, str]:
        """Extract potential contact information from text"""
        contacts = {}
        
        # Email patterns
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        emails = re.findall(email_pattern, text)
        if emails:
            contacts['email'] = emails[0]
        
        # Phone patterns
        phone_pattern = r'(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}'
        phones = re.findall(phone_pattern, text)
        if phones:
            contacts['phone'] = phones[0]
        
        # Website patterns
        website_pattern = r'https?://(?:[-\w.])+(?:[:\d]+)?(?:/(?:[\w/_.])*(?:\?(?:[\w&=%.])*)?(?:#(?:[\w.])*)?)?'
        websites = re.findall(website_pattern, text)
        if websites:
            contacts['website'] = websites[0]
        
        return contacts

