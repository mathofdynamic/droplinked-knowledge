"""Parser for extracting URLs from droplinked.com sitemap."""

import requests
from bs4 import BeautifulSoup
from typing import List
from urllib.parse import urljoin
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class SitemapParser:
    """Parses XML sitemap to extract all URLs."""
    
    def __init__(self, sitemap_url: str):
        self.sitemap_url = sitemap_url
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
    
    def fetch_sitemap(self) -> str:
        """Fetch sitemap XML content."""
        logger.info(f"Fetching sitemap from {self.sitemap_url}")
        try:
            response = self.session.get(self.sitemap_url, timeout=30)
            response.raise_for_status()
            return response.text
        except requests.RequestException as e:
            logger.error(f"Error fetching sitemap: {e}")
            raise
    
    def parse_urls(self, xml_content: str) -> List[str]:
        """Extract all URLs from sitemap XML."""
        soup = BeautifulSoup(xml_content, 'xml')
        urls = []
        
        # Find all URL tags in the sitemap
        for url_tag in soup.find_all('url'):
            loc = url_tag.find('loc')
            if loc and loc.string:
                url = loc.string.strip()
                urls.append(url)
        
        logger.info(f"Found {len(urls)} URLs in sitemap")
        return urls
    
    def get_all_urls(self) -> List[str]:
        """Main method to fetch and parse all URLs from sitemap."""
        xml_content = self.fetch_sitemap()
        urls = self.parse_urls(xml_content)
        return urls


if __name__ == "__main__":
    from config import SITEMAP_URL
    
    parser = SitemapParser(SITEMAP_URL)
    urls = parser.get_all_urls()
    print(f"\nFound {len(urls)} URLs:")
    for url in urls[:10]:  # Print first 10 as sample
        print(f"  - {url}")
    if len(urls) > 10:
        print(f"  ... and {len(urls) - 10} more")

