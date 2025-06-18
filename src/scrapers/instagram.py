"""
Instagram Spider Plugin

Scrapes Instagram for public posts and contact information from collectible-related accounts.
Focuses on hashtags and accounts related to coin collecting, banknote collecting, etc.
"""

import re
import json
import time
from typing import Dict, List, Any
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
from .base_spider import BaseSpider


class InstagramSpider(BaseSpider):
    """
    Instagram spider for scraping public posts and contact information
    """
    
    def __init__(self, **kwargs):
        super().__init__(name="instagram", **kwargs)
        self.base_url = "https://www.instagram.com"
        
        # Collectible-related hashtags to search
        self.hashtags = [
            "coincollecting",
            "coinlover",
            "numismatic",
            "banknotes",
            "papermoney",
            "rarcoins",
            "coincollection",
            "numismatics",
            "collectiblecoins",
            "vintagecoins",
            "eurocoins",
            "dollarbills",
            "currencycollector",
            "moneycollection",
            "collectibles",
            "vintage",
            "antiquemoney",
            "worldcoins",
            "commemorativecoins",
            "coindealer"
        ]
        
        # Known collector and dealer accounts (examples)
        self.collector_accounts = [
            "coinmaster_official",
            "rare_coin_collector",
            "vintage_currency",
            "numismatic_world",
            "coin_auction_house",
            "collectible_coins_expert",
            "banknote_collector",
            "currency_exchange_pro",
            "antique_money_shop",
            "world_coin_collection"
        ]
    
    def get_start_urls(self) -> List[str]:
        """Generate Instagram URLs for hashtags and accounts"""
        urls = []
        
        # Hashtag-based searches
        for hashtag in self.hashtags:
            urls.append(f"{self.base_url}/explore/tags/{hashtag}/")
        
        # User account URLs
        for account in self.collector_accounts:
            urls.append(f"{self.base_url}/{account}/")
        
        # Location-based searches for coin shops/dealers
        location_searches = [
            "coin+shop",
            "numismatic+store",
            "currency+exchange",
            "collectible+store"
        ]
        
        for location in location_searches:
            urls.append(f"{self.base_url}/explore/locations/search/?query={location}")
        
        return urls
    
    async def should_use_playwright(self, url: str) -> bool:
        """Instagram heavily relies on JavaScript"""
        return True
    
    async def parse(self, content: str, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Parse Instagram pages to extract user information and posts
        """
        soup = BeautifulSoup(content, 'html.parser')
        results = []
        
        url = metadata.get('url', '')
        
        # Determine page type and parse accordingly
        if "/explore/tags/" in url:
            results.extend(await self._parse_hashtag_page(soup, metadata))
        elif "/explore/locations/" in url:
            results.extend(await self._parse_location_page(soup, metadata))
        elif "/p/" in url:  # Individual post
            results.extend(await self._parse_post_page(soup, metadata))
        else:  # Profile page
            results.extend(await self._parse_profile_page(soup, metadata))
        
        return results
    
    async def _parse_hashtag_page(self, soup: BeautifulSoup, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Parse hashtag page for posts and users"""
        results = []
        
        # Extract hashtag info
        hashtag_match = re.search(r'/explore/tags/([^/]+)/', metadata.get('url', ''))
        hashtag = hashtag_match.group(1) if hashtag_match else ""
        
        # Look for JSON data in script tags (Instagram embeds data this way)
        script_tags = soup.find_all('script', type='text/javascript')
        
        for script in script_tags:
            script_content = script.string or ""
            
            # Look for user mentions and post data
            if 'ProfilePage' in script_content or 'PostPage' in script_content:
                try:
                    # Extract user handles from the content
                    user_handles = re.findall(r'"username":"([^"]+)"', script_content)
                    for handle in set(user_handles):  # Remove duplicates
                        if self._is_relevant_account(handle):
                            results.append({
                                'name': handle,
                                'platform': 'instagram',
                                'profile_url': f"{self.base_url}/{handle}/",
                                'found_via_hashtag': hashtag,
                                'source_url': metadata.get('url', ''),
                                'account_type': 'hashtag_user'
                            })
                    
                    # Extract full names if available
                    full_names = re.findall(r'"full_name":"([^"]+)"', script_content)
                    for i, full_name in enumerate(full_names):
                        if i < len(user_handles):
                            # Match full name with username
                            results.append({
                                'name': user_handles[i],
                                'full_name': full_name,
                                'platform': 'instagram',
                                'profile_url': f"{self.base_url}/{user_handles[i]}/",
                                'found_via_hashtag': hashtag,
                                'source_url': metadata.get('url', ''),
                                'account_type': 'hashtag_user'
                            })
                
                except Exception as e:
                    logger.error(f"Error parsing script content: {e}")
                    continue
        
        # Alternative: Look for visible post links
        post_links = soup.find_all('a', href=re.compile(r'/p/[A-Za-z0-9_-]+/'))
        for link in post_links[:20]:  # Limit to first 20 posts
            href = link.get('href')
            if href:
                post_url = urljoin(self.base_url, href)
                results.append({
                    'type': 'post_reference',
                    'post_url': post_url,
                    'found_via_hashtag': hashtag,
                    'platform': 'instagram',
                    'source_url': metadata.get('url', '')
                })
        
        return results
    
    async def _parse_profile_page(self, soup: BeautifulSoup, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Parse user profile page"""
        results = []
        
        # Extract username from URL
        username_match = re.search(r'instagram\.com/([^/]+)/?', metadata.get('url', ''))
        username = username_match.group(1) if username_match else ""
        
        # Look for JSON data in script tags
        script_tags = soup.find_all('script', type='text/javascript')
        
        profile_info = {'name': username, 'platform': 'instagram'}
        
        for script in script_tags:
            script_content = script.string or ""
            
            if 'ProfilePage' in script_content:
                try:
                    # Extract profile information
                    full_name_match = re.search(r'"full_name":"([^"]+)"', script_content)
                    if full_name_match:
                        profile_info['full_name'] = full_name_match.group(1)
                    
                    # Extract biography
                    bio_match = re.search(r'"biography":"([^"]+)"', script_content)
                    if bio_match:
                        bio = bio_match.group(1)
                        profile_info['bio'] = bio
                        
                        # Extract contact information from bio
                        contacts = self._extract_contact_from_text(bio)
                        profile_info.update(contacts)
                    
                    # Extract external URL
                    external_url_match = re.search(r'"external_url":"([^"]+)"', script_content)
                    if external_url_match:
                        profile_info['website'] = external_url_match.group(1)
                    
                    # Extract follower count
                    followers_match = re.search(r'"edge_followed_by":{"count":(\d+)}', script_content)
                    if followers_match:
                        profile_info['followers'] = int(followers_match.group(1))
                    
                    # Extract following count
                    following_match = re.search(r'"edge_follow":{"count":(\d+)}', script_content)
                    if following_match:
                        profile_info['following'] = int(following_match.group(1))
                    
                    # Extract post count
                    posts_match = re.search(r'"edge_owner_to_timeline_media":{"count":(\d+)}', script_content)
                    if posts_match:
                        profile_info['post_count'] = int(posts_match.group(1))
                    
                    # Check if account is business
                    business_match = re.search(r'"is_business_account":(true|false)', script_content)
                    if business_match:
                        profile_info['is_business'] = business_match.group(1) == 'true'
                    
                    # Extract business contact info if available
                    if profile_info.get('is_business'):
                        email_match = re.search(r'"business_email":"([^"]+)"', script_content)
                        if email_match:
                            profile_info['email'] = email_match.group(1)
                        
                        phone_match = re.search(r'"business_phone_number":"([^"]+)"', script_content)
                        if phone_match:
                            profile_info['phone'] = phone_match.group(1)
                        
                        address_match = re.search(r'"business_address_json":"([^"]+)"', script_content)
                        if address_match:
                            try:
                                address_data = json.loads(address_match.group(1))
                                if address_data:
                                    profile_info['address'] = json.dumps(address_data)
                            except:
                                pass
                
                except Exception as e:
                    logger.error(f"Error parsing profile script: {e}")
                    continue
        
        # Check if this is a relevant collector/dealer account
        if self._is_relevant_account(username, profile_info.get('bio', ''), profile_info.get('full_name', '')):
            profile_info.update({
                'profile_url': metadata.get('url', ''),
                'source_url': metadata.get('url', ''),
                'account_type': 'collector_profile',
                'relevance_score': self._calculate_relevance_score(profile_info)
            })
            results.append(profile_info)
        
        return results
    
    async def _parse_post_page(self, soup: BeautifulSoup, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Parse individual post page"""
        results = []
        
        # Look for JSON data in script tags
        script_tags = soup.find_all('script', type='text/javascript')
        
        for script in script_tags:
            script_content = script.string or ""
            
            if 'PostPage' in script_content:
                try:
                    # Extract post owner information
                    owner_match = re.search(r'"owner":{"id":"[^"]+","username":"([^"]+)"', script_content)
                    if owner_match:
                        username = owner_match.group(1)
                        
                        # Extract caption for contact information
                        caption_match = re.search(r'"edge_media_to_caption":{"edges":\[{"node":{"text":"([^"]+)"', script_content)
                        caption = ""
                        if caption_match:
                            caption = caption_match.group(1)
                        
                        # Check if post is collector-related
                        if self._is_collector_post(caption):
                            post_info = {
                                'name': username,
                                'platform': 'instagram',
                                'profile_url': f"{self.base_url}/{username}/",
                                'post_url': metadata.get('url', ''),
                                'post_caption': caption[:500] if caption else '',
                                'source_url': metadata.get('url', ''),
                                'account_type': 'post_author'
                            }
                            
                            # Extract contact information from caption
                            contacts = self._extract_contact_from_text(caption)
                            post_info.update(contacts)
                            
                            results.append(post_info)
                
                except Exception as e:
                    logger.error(f"Error parsing post script: {e}")
                    continue
        
        return results
    
    async def _parse_location_page(self, soup: BeautifulSoup, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Parse location-based search results"""
        results = []
        
        # Look for business/location information
        script_tags = soup.find_all('script', type='text/javascript')
        
        for script in script_tags:
            script_content = script.string or ""
            
            # Look for location data and associated accounts
            location_matches = re.findall(r'"name":"([^"]+)".*?"username":"([^"]+)"', script_content)
            
            for location_name, username in location_matches:
                if any(keyword in location_name.lower() for keyword in ['coin', 'currency', 'collectible', 'antique', 'numismatic']):
                    results.append({
                        'name': username,
                        'business_name': location_name,
                        'platform': 'instagram',
                        'profile_url': f"{self.base_url}/{username}/",
                        'source_url': metadata.get('url', ''),
                        'account_type': 'location_business'
                    })
        
        return results
    
    def _is_relevant_account(self, username: str, bio: str = "", full_name: str = "") -> bool:
        """Check if an account is relevant to collecting"""
        relevant_keywords = [
            'coin', 'currency', 'collectible', 'numismatic', 'banknote', 
            'paper money', 'vintage', 'antique', 'rare', 'collector',
            'dealer', 'auction', 'mint', 'euro', 'dollar', 'bills'
        ]
        
        text_to_check = f"{username} {bio} {full_name}".lower()
        
        return any(keyword in text_to_check for keyword in relevant_keywords)
    
    def _is_collector_post(self, caption: str) -> bool:
        """Check if a post is related to collecting"""
        if not caption:
            return False
        
        collector_keywords = [
            'coin', 'currency', 'collectible', 'numismatic', 'banknote',
            'for sale', 'selling', 'buy', 'trade', 'collection', 'rare',
            'vintage', 'antique', 'auction', 'dealer', 'mint'
        ]
        
        caption_lower = caption.lower()
        return any(keyword in caption_lower for keyword in collector_keywords)
    
    def _calculate_relevance_score(self, profile_info: Dict[str, Any]) -> float:
        """Calculate relevance score for a profile"""
        score = 0.0
        
        # Business account bonus
        if profile_info.get('is_business'):
            score += 0.3
        
        # Follower count factor
        followers = profile_info.get('followers', 0)
        if 100 <= followers <= 10000:  # Sweet spot for individual collectors/small dealers
            score += 0.2
        elif 10000 <= followers <= 100000:  # Established dealers
            score += 0.3
        
        # Bio content relevance
        bio = profile_info.get('bio', '').lower()
        relevant_terms = ['coin', 'currency', 'collectible', 'numismatic', 'dealer', 'collector']
        term_matches = sum(1 for term in relevant_terms if term in bio)
        score += min(term_matches * 0.1, 0.3)
        
        # Contact information availability
        if profile_info.get('email'):
            score += 0.1
        if profile_info.get('phone'):
            score += 0.1
        if profile_info.get('website'):
            score += 0.1
        
        return min(score, 1.0)
    
    def _extract_contact_from_text(self, text: str) -> Dict[str, str]:
        """Extract potential contact information from text"""
        contacts = {}
        
        if not text:
            return contacts
        
        # Email patterns
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        emails = re.findall(email_pattern, text, re.IGNORECASE)
        if emails:
            contacts['email'] = emails[0]
        
        # Phone patterns
        phone_patterns = [
            r'(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}',  # US format
            r'\+\d{1,3}[-.\s]?\d{1,4}[-.\s]?\d{1,4}[-.\s]?\d{1,9}'   # International format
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
        
        # WhatsApp patterns
        whatsapp_pattern = r'(?:whatsapp|wa\.me)[:\s/]*(?:\+?\d{1,3}[-.\s]?\d{1,4}[-.\s]?\d{1,4}[-.\s]?\d{1,9})'
        whatsapp_matches = re.findall(whatsapp_pattern, text, re.IGNORECASE)
        if whatsapp_matches:
            contacts['whatsapp'] = whatsapp_matches[0]
        
        # Telegram patterns
        telegram_pattern = r'(?:telegram|t\.me)[:\s/]*@?([A-Za-z0-9_]+)'
        telegram_matches = re.findall(telegram_pattern, text, re.IGNORECASE)
        if telegram_matches:
            contacts['telegram'] = telegram_matches[0]
        
        # Location mentions
        location_pattern = r'(?:located in|based in|from|shipping from)[:\s]*([A-Za-z\s,]+)'
        location_matches = re.findall(location_pattern, text, re.IGNORECASE)
        if location_matches:
            contacts['location_mention'] = location_matches[0].strip()
        
        return contacts

