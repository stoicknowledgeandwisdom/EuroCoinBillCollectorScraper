"""
Catawiki Spider Plugin

Scrapes Catawiki auction platform for seller contact information.
Focuses on collectible auctions including coins, banknotes, and vintage items.
"""

import re
import json
from typing import Dict, List, Any
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
from .base_spider import BaseSpider


class CatawikiSpider(BaseSpider):
    """
    Catawiki spider for scraping auction seller information and collectible listings
    """
    
    def __init__(self, **kwargs):
        super().__init__(name="catawiki", **kwargs)
        self.base_url = "https://www.catawiki.com"
        self.search_categories = [
            "coins",
            "banknotes",
            "stamps",
            "antiques",
            "collectibles",
            "vintage",
            "numismatics"
        ]
        
        # Common collectible keywords for auction searches
        self.search_keywords = [
            "euro coins",
            "rare banknotes",
            "vintage currency",
            "commemorative coins",
            "paper money",
            "collectible bills",
            "numismatic collection",
            "world coins",
            "antique money"
        ]
    
    def get_start_urls(self) -> List[str]:
        """Generate Catawiki auction URLs for collectible categories"""
        urls = []
        
        # Category-based searches
        for category in self.search_categories:
            urls.append(f"{self.base_url}/en/c/{category}")
            urls.append(f"{self.base_url}/en/c/{category}?page=1")
        
        # Search-based URLs
        for keyword in self.search_keywords:
            encoded_keyword = keyword.replace(" ", "%20")
            urls.append(f"{self.base_url}/en/search?q={encoded_keyword}")
        
        return urls
    
    async def should_use_playwright(self, url: str) -> bool:
        """Catawiki uses heavy JavaScript for dynamic content loading"""
        return True
    
    async def parse(self, content: str, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Parse Catawiki pages to extract seller information and auctions
        """
        soup = BeautifulSoup(content, 'html.parser')
        results = []
        
        # Determine page type and parse accordingly
        url = metadata.get('url', '')
        
        if "/search" in url or "/c/" in url:
            results.extend(await self._parse_auction_listings(soup, metadata))
        elif "/l/" in url:  # Individual auction/lot page
            results.extend(await self._parse_auction_page(soup, metadata))
        elif "/u/" in url:  # User profile page
            results.extend(await self._parse_user_profile(soup, metadata))
        
        return results
    
    async def _parse_auction_listings(self, soup: BeautifulSoup, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Parse auction listing pages"""
        results = []
        
        # Find auction items
        auction_items = soup.find_all('div', class_='lot-tile') or soup.find_all('a', class_='lot-link')
        
        for item in auction_items:
            try:
                # Extract auction URL
                link_elem = item if item.name == 'a' else item.find('a')
                if not link_elem:
                    continue
                
                auction_url = link_elem.get('href')
                if auction_url and not auction_url.startswith('http'):
                    auction_url = urljoin(self.base_url, auction_url)
                
                # Extract title
                title_elem = item.find('h3') or item.find('div', class_='lot-title')
                title = title_elem.get_text(strip=True) if title_elem else ""
                
                # Extract price information
                price_elem = item.find('div', class_='current-bid') or item.find('span', class_='price')
                price = price_elem.get_text(strip=True) if price_elem else ""
                
                # Extract time remaining
                time_elem = item.find('div', class_='time-left') or item.find('time')
                time_remaining = time_elem.get_text(strip=True) if time_elem else ""
                
                if auction_url and title:
                    results.append({
                        'type': 'auction_listing',
                        'title': title,
                        'current_bid': price,
                        'time_remaining': time_remaining,
                        'auction_url': auction_url,
                        'source_url': metadata.get('url', ''),
                        'platform': 'catawiki'
                    })
                
            except Exception as e:
                logger.error(f"Error parsing auction item: {e}")
                continue
        
        return results
    
    async def _parse_auction_page(self, soup: BeautifulSoup, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Parse individual auction page for seller details"""
        results = []
        
        try:
            # Extract auction details
            title_elem = soup.find('h1', class_='lot-title') or soup.find('h1')
            title = title_elem.get_text(strip=True) if title_elem else ""
            
            # Current bid/price
            price_elem = soup.find('div', class_='current-bid') or soup.find('span', class_='bid-amount')
            current_bid = price_elem.get_text(strip=True) if price_elem else ""
            
            # Extract seller information
            seller_info = {}
            
            # Seller name and profile link
            seller_elem = soup.find('a', class_='seller-link') or soup.find('div', class_='seller-name')
            if seller_elem:
                seller_info['name'] = seller_elem.get_text(strip=True)
                if seller_elem.name == 'a':
                    profile_url = seller_elem.get('href')
                    if profile_url and not profile_url.startswith('http'):
                        seller_info['profile_url'] = urljoin(self.base_url, profile_url)
            
            # Seller location
            location_elem = soup.find('div', class_='seller-location') or soup.find('span', class_='location')
            if location_elem:
                seller_info['location'] = location_elem.get_text(strip=True)
            
            # Seller rating/feedback
            rating_elem = soup.find('div', class_='seller-rating') or soup.find('span', class_='rating')
            if rating_elem:
                rating_text = rating_elem.get_text(strip=True)
                seller_info['rating'] = rating_text
            
            # Extract description for contact clues
            description_elem = soup.find('div', class_='lot-description') or soup.find('div', class_='description')
            description = ""
            if description_elem:
                description = description_elem.get_text()
                
                # Look for contact information in description
                contacts = self._extract_contact_from_text(description)
                seller_info.update(contacts)
            
            # Shipping information
            shipping_elem = soup.find('div', class_='shipping-info') or soup.find('div', class_='delivery')
            shipping_info = ""
            if shipping_elem:
                shipping_info = shipping_elem.get_text(strip=True)
            
            # Extract lot details
            lot_details = {}
            details_section = soup.find('div', class_='lot-details') or soup.find('div', class_='specifications')
            if details_section:
                detail_rows = details_section.find_all('div', class_='detail-row') or details_section.find_all('tr')
                for row in detail_rows:
                    try:
                        cells = row.find_all(['td', 'span', 'div'])
                        if len(cells) >= 2:
                            key = cells[0].get_text(strip=True)
                            value = cells[1].get_text(strip=True)
                            lot_details[key] = value
                    except:
                        continue
            
            # Build result
            if seller_info.get('name'):
                result = {
                    'name': seller_info.get('name', ''),
                    'email': seller_info.get('email', ''),
                    'phone': seller_info.get('phone', ''),
                    'address': seller_info.get('location', ''),
                    'platform': 'catawiki',
                    'auction_title': title,
                    'current_bid': current_bid,
                    'auction_url': metadata.get('url', ''),
                    'profile_url': seller_info.get('profile_url', ''),
                    'seller_rating': seller_info.get('rating', ''),
                    'description_snippet': description[:500] if description else '',
                    'shipping_info': shipping_info,
                    'lot_details': json.dumps(lot_details) if lot_details else '',
                    'website': seller_info.get('website', '')
                }
                results.append(result)
            
        except Exception as e:
            logger.error(f"Error parsing auction page: {e}")
        
        return results
    
    async def _parse_user_profile(self, soup: BeautifulSoup, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Parse user profile page for additional contact information"""
        results = []
        
        try:
            # Extract profile information
            profile_info = {}
            
            # Username
            username_elem = soup.find('h1', class_='username') or soup.find('div', class_='profile-name')
            if username_elem:
                profile_info['name'] = username_elem.get_text(strip=True)
            
            # Location
            location_elem = soup.find('div', class_='user-location') or soup.find('span', class_='location')
            if location_elem:
                profile_info['location'] = location_elem.get_text(strip=True)
            
            # Member since
            member_elem = soup.find('div', class_='member-since') or soup.find('span', class_='join-date')
            if member_elem:
                profile_info['member_since'] = member_elem.get_text(strip=True)
            
            # Rating/Reviews
            rating_elem = soup.find('div', class_='user-rating') or soup.find('div', class_='reviews')
            if rating_elem:
                profile_info['rating'] = rating_elem.get_text(strip=True)
            
            # Bio/About section
            bio_elem = soup.find('div', class_='user-bio') or soup.find('div', class_='about')
            bio_text = ""
            if bio_elem:
                bio_text = bio_elem.get_text()
                contacts = self._extract_contact_from_text(bio_text)
                profile_info.update(contacts)
            
            # Extract recent listings for additional context
            listings_section = soup.find('div', class_='user-listings') or soup.find('div', class_='lots')
            recent_listings = []
            if listings_section:
                listing_items = listings_section.find_all('a')[:5]  # Get first 5 listings
                for item in listing_items:
                    title_elem = item.find('h3') or item.find('span', class_='title')
                    if title_elem:
                        recent_listings.append(title_elem.get_text(strip=True))
            
            # Build result
            if profile_info.get('name'):
                result = {
                    'name': profile_info.get('name', ''),
                    'email': profile_info.get('email', ''),
                    'phone': profile_info.get('phone', ''),
                    'address': profile_info.get('location', ''),
                    'platform': 'catawiki',
                    'profile_url': metadata.get('url', ''),
                    'member_since': profile_info.get('member_since', ''),
                    'rating': profile_info.get('rating', ''),
                    'bio_snippet': bio_text[:300] if bio_text else '',
                    'recent_listings': json.dumps(recent_listings) if recent_listings else '',
                    'website': profile_info.get('website', '')
                }
                results.append(result)
            
        except Exception as e:
            logger.error(f"Error parsing user profile: {e}")
        
        return results
    
    def _extract_contact_from_text(self, text: str) -> Dict[str, str]:
        """Extract potential contact information from text"""
        contacts = {}
        
        # Email patterns
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        emails = re.findall(email_pattern, text, re.IGNORECASE)
        if emails:
            contacts['email'] = emails[0]
        
        # Phone patterns (international focus for European platform)
        phone_patterns = [
            r'\+\d{1,3}[-.\s]?\d{1,4}[-.\s]?\d{1,4}[-.\s]?\d{1,9}',  # International format
            r'\b\d{2,4}[-.\s]?\d{2,4}[-.\s]?\d{2,4}[-.\s]?\d{2,4}\b'  # European format
        ]
        
        for pattern in phone_patterns:
            phones = re.findall(pattern, text)
            if phones:
                contacts['phone'] = phones[0]
                break
        
        # Website patterns
        website_pattern = r'https?://(?:[-\w.])+(?:[:\d]+)?(?:/(?:[\w/_.])*(?:\?(?:[\w&=%.])*)?(?:#(?:[\w.])*)?)?'
        websites = re.findall(website_pattern, text)
        if websites:
            contacts['website'] = websites[0]
        
        # Look for social media handles
        social_patterns = {
            'instagram': r'@[A-Za-z0-9_.]+|instagram\.com/[A-Za-z0-9_.]+',
            'facebook': r'facebook\.com/[A-Za-z0-9_.]+',
            'twitter': r'@[A-Za-z0-9_]+|twitter\.com/[A-Za-z0-9_]+'
        }
        
        for platform, pattern in social_patterns.items():
            matches = re.findall(pattern, text, re.IGNORECASE)
            if matches:
                contacts[f'{platform}_handle'] = matches[0]
        
        return contacts

