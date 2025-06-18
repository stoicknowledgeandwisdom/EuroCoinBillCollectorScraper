"""
phpBB Forum Spider Plugin

Scrapes phpBB-based forums for member contact information.
Focuses on collectible and numismatic forums where collectors gather.
"""

import re
import json
from typing import Dict, List, Any
from urllib.parse import urljoin, urlparse, parse_qs
from bs4 import BeautifulSoup
from .base_spider import BaseSpider


class ForumPhpbbSpider(BaseSpider):
    """
    phpBB forum spider for scraping member information from collectible forums
    """
    
    def __init__(self, forum_urls: List[str] = None, **kwargs):
        super().__init__(name="forum_phpbb", **kwargs)
        
        # Popular collectible and numismatic forums (examples)
        self.default_forums = [
            "https://www.coincommunity.com/forum/",
            "https://www.collectors-society.com/",
            "https://www.numismaticforums.com/",
            "https://www.collectingworld.com/",
            "https://www.coincollectorsforum.com/"
        ]
        
        self.forum_urls = forum_urls or self.default_forums
        
        # Common phpBB URL patterns
        self.phpbb_patterns = [
            "/viewforum.php",
            "/viewtopic.php",
            "/memberlist.php",
            "/profile.php",
            "/search.php"
        ]
        
        # Keywords for collector-related content
        self.collector_keywords = [
            "coin collection",
            "rare coins",
            "banknotes",
            "paper money",
            "numismatic",
            "collectible",
            "vintage currency",
            "auction",
            "buy sell trade",
            "BST",
            "for sale",
            "wanted"
        ]
    
    def get_start_urls(self) -> List[str]:
        """Generate forum URLs for scraping"""
        urls = []
        
        for forum_url in self.forum_urls:
            # Add main forum pages
            urls.append(forum_url)
            urls.append(urljoin(forum_url, "index.php"))
            urls.append(urljoin(forum_url, "memberlist.php"))
            urls.append(urljoin(forum_url, "search.php"))
            
            # Add specific forum sections
            for i in range(1, 10):  # Check first 9 forum sections
                urls.append(urljoin(forum_url, f"viewforum.php?f={i}"))
            
            # Add search URLs for collector keywords
            for keyword in self.collector_keywords[:5]:  # Limit to first 5 keywords
                encoded_keyword = keyword.replace(" ", "+")
                urls.append(urljoin(forum_url, f"search.php?keywords={encoded_keyword}"))
        
        return urls
    
    async def should_use_playwright(self, url: str) -> bool:
        """Most phpBB forums work well with simple HTTP requests"""
        return False
    
    async def parse(self, content: str, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Parse phpBB forum pages to extract member information
        """
        soup = BeautifulSoup(content, 'html.parser')
        results = []
        
        url = metadata.get('url', '')
        
        # Determine page type and parse accordingly
        if "memberlist.php" in url:
            results.extend(await self._parse_memberlist(soup, metadata))
        elif "viewtopic.php" in url:
            results.extend(await self._parse_topic(soup, metadata))
        elif "profile.php" in url or "/profile/" in url:
            results.extend(await self._parse_profile(soup, metadata))
        elif "viewforum.php" in url:
            results.extend(await self._parse_forum(soup, metadata))
        elif "search.php" in url:
            results.extend(await self._parse_search_results(soup, metadata))
        else:
            results.extend(await self._parse_general_forum(soup, metadata))
        
        return results
    
    async def _parse_memberlist(self, soup: BeautifulSoup, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Parse member list page"""
        results = []
        
        # Common phpBB member list table selectors
        member_tables = soup.find_all('table', class_=['table1', 'memberlist'])
        
        for table in member_tables:
            rows = table.find_all('tr')[1:]  # Skip header row
            
            for row in rows:
                try:
                    cells = row.find_all(['td', 'th'])
                    if len(cells) < 2:
                        continue
                    
                    member_info = {}
                    
                    # Extract username (usually first cell)
                    username_cell = cells[0]
                    username_link = username_cell.find('a')
                    if username_link:
                        member_info['name'] = username_link.get_text(strip=True)
                        profile_url = username_link.get('href')
                        if profile_url and not profile_url.startswith('http'):
                            member_info['profile_url'] = urljoin(metadata.get('url', ''), profile_url)
                    
                    # Extract additional info from other cells
                    for i, cell in enumerate(cells[1:], 1):
                        cell_text = cell.get_text(strip=True)
                        
                        # Look for email patterns
                        if '@' in cell_text and '.' in cell_text:
                            emails = re.findall(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', cell_text)
                            if emails:
                                member_info['email'] = emails[0]
                        
                        # Look for location information
                        if any(keyword in cell_text.lower() for keyword in ['location', 'from', 'country', 'city']):
                            member_info['address'] = cell_text
                        
                        # Look for registration date
                        if 'joined' in cell_text.lower() or re.search(r'\d{1,2}[-/]\d{1,2}[-/]\d{2,4}', cell_text):
                            member_info['join_date'] = cell_text
                        
                        # Look for post count
                        if re.search(r'\d+', cell_text) and ('post' in cell_text.lower()):
                            member_info['post_count'] = cell_text
                    
                    if member_info.get('name'):
                        member_info.update({
                            'platform': 'phpbb_forum',
                            'source_url': metadata.get('url', ''),
                            'member_type': 'forum_member'
                        })
                        results.append(member_info)
                
                except Exception as e:
                    logger.error(f"Error parsing member row: {e}")
                    continue
        
        return results
    
    async def _parse_topic(self, soup: BeautifulSoup, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Parse forum topic/thread page"""
        results = []
        
        # Find post containers
        posts = soup.find_all(['div', 'table'], class_=['post', 'postbody', 'bg1', 'bg2'])
        
        for post in posts:
            try:
                member_info = {}
                
                # Extract username
                username_elem = post.find('a', class_=['username', 'username-coloured']) or \
                               post.find('dt') or \
                               post.find('strong', class_='username')
                
                if username_elem:
                    member_info['name'] = username_elem.get_text(strip=True)
                    if username_elem.name == 'a':
                        profile_url = username_elem.get('href')
                        if profile_url and not profile_url.startswith('http'):
                            member_info['profile_url'] = urljoin(metadata.get('url', ''), profile_url)
                
                # Extract user details from profile box
                profile_box = post.find('dl', class_='postprofile') or post.find('div', class_='postprofile')
                if profile_box:
                    profile_text = profile_box.get_text()
                    
                    # Look for location
                    location_match = re.search(r'Location[:\s]*([^\n\r]+)', profile_text, re.IGNORECASE)
                    if location_match:
                        member_info['address'] = location_match.group(1).strip()
                    
                    # Look for join date
                    joined_match = re.search(r'Joined[:\s]*([^\n\r]+)', profile_text, re.IGNORECASE)
                    if joined_match:
                        member_info['join_date'] = joined_match.group(1).strip()
                    
                    # Look for contact info
                    contacts = self._extract_contact_from_text(profile_text)
                    member_info.update(contacts)
                
                # Extract post content for additional contact clues
                post_content = post.find('div', class_=['content', 'postbody', 'message'])
                if post_content:
                    content_text = post_content.get_text()
                    
                    # Look for collector-specific information
                    if any(keyword in content_text.lower() for keyword in self.collector_keywords):
                        # Look for contact information in posts about buying/selling
                        if any(term in content_text.lower() for term in ['for sale', 'selling', 'buy', 'contact', 'pm me', 'email']):
                            contacts = self._extract_contact_from_text(content_text)
                            member_info.update(contacts)
                            member_info['collector_interest'] = True
                            member_info['post_snippet'] = content_text[:300]
                
                if member_info.get('name'):
                    member_info.update({
                        'platform': 'phpbb_forum',
                        'source_url': metadata.get('url', ''),
                        'topic_url': metadata.get('url', ''),
                        'member_type': 'forum_poster'
                    })
                    results.append(member_info)
            
            except Exception as e:
                logger.error(f"Error parsing forum post: {e}")
                continue
        
        return results
    
    async def _parse_profile(self, soup: BeautifulSoup, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Parse user profile page"""
        results = []
        
        try:
            member_info = {}
            
            # Extract username
            username_elem = soup.find('h1') or soup.find('h2', class_='username') or soup.find('div', class_='username')
            if username_elem:
                member_info['name'] = username_elem.get_text(strip=True)
            
            # Extract profile fields
            profile_fields = soup.find_all('dl', class_='left-box') + soup.find_all('dl', class_='details')
            
            for field_group in profile_fields:
                dt_elements = field_group.find_all('dt')
                dd_elements = field_group.find_all('dd')
                
                for dt, dd in zip(dt_elements, dd_elements):
                    field_name = dt.get_text(strip=True).lower()
                    field_value = dd.get_text(strip=True)
                    
                    if 'location' in field_name or 'from' in field_name:
                        member_info['address'] = field_value
                    elif 'email' in field_name:
                        member_info['email'] = field_value
                    elif 'website' in field_name or 'homepage' in field_name:
                        member_info['website'] = field_value
                    elif 'joined' in field_name or 'registration' in field_name:
                        member_info['join_date'] = field_value
                    elif 'post' in field_name and 'count' in field_name:
                        member_info['post_count'] = field_value
                    elif 'interests' in field_name or 'hobbies' in field_name:
                        member_info['interests'] = field_value
            
            # Extract signature for additional contact info
            signature = soup.find('div', class_=['signature', 'sig'])
            if signature:
                sig_text = signature.get_text()
                contacts = self._extract_contact_from_text(sig_text)
                member_info.update(contacts)
                member_info['signature'] = sig_text[:200]
            
            # Extract bio/about section
            bio_section = soup.find('div', class_=['bio', 'about', 'profile-bio'])
            if bio_section:
                bio_text = bio_section.get_text()
                contacts = self._extract_contact_from_text(bio_text)
                member_info.update(contacts)
                member_info['bio_snippet'] = bio_text[:300]
            
            if member_info.get('name'):
                member_info.update({
                    'platform': 'phpbb_forum',
                    'source_url': metadata.get('url', ''),
                    'profile_url': metadata.get('url', ''),
                    'member_type': 'forum_profile'
                })
                results.append(member_info)
        
        except Exception as e:
            logger.error(f"Error parsing profile page: {e}")
        
        return results
    
    async def _parse_forum(self, soup: BeautifulSoup, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Parse forum section page"""
        results = []
        
        # Find topic/thread links for potential follow-up
        topic_links = soup.find_all('a', class_=['topictitle', 'forumtitle'])
        
        for link in topic_links[:10]:  # Limit to first 10 topics
            try:
                title = link.get_text(strip=True)
                
                # Check if topic is related to collecting/selling
                if any(keyword in title.lower() for keyword in self.collector_keywords):
                    topic_url = link.get('href')
                    if topic_url and not topic_url.startswith('http'):
                        topic_url = urljoin(metadata.get('url', ''), topic_url)
                    
                    # Add topic URL to results for potential scraping
                    results.append({
                        'type': 'topic_reference',
                        'title': title,
                        'topic_url': topic_url,
                        'platform': 'phpbb_forum',
                        'source_url': metadata.get('url', ''),
                        'collector_related': True
                    })
            
            except Exception as e:
                logger.error(f"Error parsing forum topic link: {e}")
                continue
        
        return results
    
    async def _parse_search_results(self, soup: BeautifulSoup, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Parse search results page"""
        results = []
        
        # Find search result items
        search_results = soup.find_all(['div', 'tr'], class_=['search', 'searchresults', 'forumlist'])
        
        for result in search_results:
            try:
                # Extract topic/post title and link
                title_link = result.find('a', class_=['topictitle', 'searchtitle'])
                if title_link:
                    title = title_link.get_text(strip=True)
                    result_url = title_link.get('href')
                    
                    if result_url and not result_url.startswith('http'):
                        result_url = urljoin(metadata.get('url', ''), result_url)
                    
                    # Extract author information
                    author_elem = result.find('a', class_=['username', 'author']) or \
                                 result.find('span', class_='author')
                    
                    if author_elem:
                        author_name = author_elem.get_text(strip=True)
                        author_profile = ""
                        
                        if author_elem.name == 'a':
                            author_profile = author_elem.get('href')
                            if author_profile and not author_profile.startswith('http'):
                                author_profile = urljoin(metadata.get('url', ''), author_profile)
                        
                        results.append({
                            'name': author_name,
                            'profile_url': author_profile,
                            'platform': 'phpbb_forum',
                            'source_url': metadata.get('url', ''),
                            'topic_title': title,
                            'topic_url': result_url,
                            'member_type': 'search_result_author',
                            'found_via_search': True
                        })
            
            except Exception as e:
                logger.error(f"Error parsing search result: {e}")
                continue
        
        return results
    
    async def _parse_general_forum(self, soup: BeautifulSoup, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Parse general forum pages for any member links"""
        results = []
        
        # Find any username links on the page
        username_links = soup.find_all('a', class_=['username', 'username-coloured', 'author'])
        
        for link in username_links:
            try:
                username = link.get_text(strip=True)
                profile_url = link.get('href')
                
                if profile_url and not profile_url.startswith('http'):
                    profile_url = urljoin(metadata.get('url', ''), profile_url)
                
                if username and profile_url:
                    results.append({
                        'name': username,
                        'profile_url': profile_url,
                        'platform': 'phpbb_forum',
                        'source_url': metadata.get('url', ''),
                        'member_type': 'general_forum_member'
                    })
            
            except Exception as e:
                logger.error(f"Error parsing username link: {e}")
                continue
        
        return results
    
    def _extract_contact_from_text(self, text: str) -> Dict[str, str]:
        """Extract potential contact information from text"""
        contacts = {}
        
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
        
        # Social media patterns
        social_patterns = {
            'instagram': r'(?:instagram\.com/|@)([A-Za-z0-9_.]+)',
            'facebook': r'facebook\.com/([A-Za-z0-9_.]+)',
            'twitter': r'(?:twitter\.com/|@)([A-Za-z0-9_]+)'
        }
        
        for platform, pattern in social_patterns.items():
            matches = re.findall(pattern, text, re.IGNORECASE)
            if matches:
                contacts[f'{platform}_handle'] = matches[0]
        
        return contacts

