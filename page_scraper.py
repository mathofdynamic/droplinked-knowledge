"""Scraper for visiting pages and taking screenshots using Playwright."""

import asyncio
from playwright.async_api import async_playwright, Page, Browser
from pathlib import Path
from typing import Optional, Dict, List
import logging
from urllib.parse import urlparse
import json

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class PageScraper:
    """Scrapes pages using Playwright and captures screenshots."""
    
    def __init__(
        self,
        screenshots_dir: Path,
        timeout: int = 30000,
        wait_time: int = 3000,
        viewport_width: int = 1920,
        viewport_height: int = 1080
    ):
        self.screenshots_dir = screenshots_dir
        self.timeout = timeout
        self.wait_time = wait_time
        self.viewport_width = viewport_width
        self.viewport_height = viewport_height
        self.browser: Optional[Browser] = None
        self.playwright = None
    
    async def initialize(self):
        """Initialize Playwright and browser."""
        logger.info("Initializing Playwright...")
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(
            headless=True,
            args=['--no-sandbox', '--disable-setuid-sandbox']
        )
        logger.info("Playwright initialized successfully")
    
    async def close(self):
        """Close browser and Playwright."""
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()
        logger.info("Browser and Playwright closed")
    
    def _get_safe_filename(self, url: str) -> str:
        """Convert URL to safe filename."""
        parsed = urlparse(url)
        path = parsed.path.strip('/')
        if not path:
            path = 'index'
        # Replace invalid filename characters
        filename = path.replace('/', '_').replace('\\', '_')
        # Remove invalid characters
        filename = ''.join(c if c.isalnum() or c in ('_', '-', '.') else '_' for c in filename)
        return filename
    
    async def _accept_cookies(self, page: Page) -> bool:
        """Accept cookie/privacy policy banner if present.
        
        Returns:
            bool: True if cookie banner was found and accepted, False otherwise
        """
        try:
            # Wait a bit for the banner to appear
            await page.wait_for_timeout(1000)
            
            # Multiple selector strategies to find the Accept button
            # Based on the description: green button with "Accept" text
            accept_selectors = [
                # Button with "Accept" text
                'button:has-text("Accept")',
                # Look for buttons in privacy/cookie banners
                '[class*="cookie"] button:has-text("Accept")',
                '[class*="privacy"] button:has-text("Accept")',
                '[class*="consent"] button:has-text("Accept")',
                # Generic: any button containing "Accept" in privacy-related containers
                '[class*="banner"] button:has-text("Accept")',
                # Try finding by role or aria-label
                'button[aria-label*="accept" i]',
                # More generic: any clickable element with Accept text
                'a:has-text("Accept")',
                '[role="button"]:has-text("Accept")',
            ]
            
            # Try each selector strategy
            for selector in accept_selectors:
                try:
                    # Check if element exists and is visible
                    accept_button = page.locator(selector).first
                    
                    # Wait for button to be visible (with short timeout)
                    try:
                        await accept_button.wait_for(state='visible', timeout=2000)
                    except Exception:
                        continue  # Try next selector if this one doesn't match
                    
                    # Scroll into view if needed
                    await accept_button.scroll_into_view_if_needed()
                    await page.wait_for_timeout(300)  # Brief wait after scrolling
                    
                    # Check if still visible after scroll
                    if await accept_button.is_visible():
                        logger.info(f"Found cookie banner, clicking Accept button (selector: {selector})")
                        await accept_button.click(timeout=5000)
                        # Wait for banner to disappear
                        await page.wait_for_timeout(1000)
                        logger.info("Cookie banner accepted successfully")
                        return True
                except Exception as e:
                    logger.debug(f"Selector {selector} failed: {e}")
                    continue
            
            # Alternative: Try finding by text content directly in the page
            try:
                # JavaScript approach to find and click Accept button
                accept_clicked = await page.evaluate("""
                    () => {
                        // Find all buttons
                        const buttons = Array.from(document.querySelectorAll('button'));
                        
                        // Look for button with "Accept" text (case insensitive)
                        const acceptButton = buttons.find(btn => {
                            const text = btn.textContent?.trim().toLowerCase() || '';
                            return text.includes('accept') && 
                                   btn.offsetParent !== null; // Check if visible
                        });
                        
                        if (acceptButton) {
                            acceptButton.click();
                            return true;
                        }
                        
                        // Also try links/divs that might act as buttons
                        const allElements = Array.from(document.querySelectorAll('*'));
                        const acceptElement = allElements.find(el => {
                            const text = el.textContent?.trim().toLowerCase() || '';
                            const hasAccept = text.includes('accept');
                            const isClickable = el.onclick || el.style.cursor === 'pointer' || 
                                              el.tagName === 'BUTTON' || el.tagName === 'A' ||
                                              el.getAttribute('role') === 'button';
                            return hasAccept && isClickable && el.offsetParent !== null;
                        });
                        
                        if (acceptElement) {
                            acceptElement.click();
                            return true;
                        }
                        
                        return false;
                    }
                """)
                
                if accept_clicked:
                    logger.info("Cookie banner accepted via JavaScript method")
                    await page.wait_for_timeout(1000)
                    return True
            except Exception as e:
                logger.debug(f"JavaScript cookie acceptance method failed: {e}")
            
            logger.debug("No cookie banner found or already accepted")
            return False
            
        except Exception as e:
            logger.debug(f"Error checking for cookie banner: {e}")
            return False
    
    async def scrape_page(self, url: str) -> Dict[str, str]:
        """Scrape a single page and return metadata."""
        if not self.browser:
            await self.initialize()
        
        logger.info(f"Scraping page: {url}")
        
        context = await self.browser.new_context(
            viewport={'width': self.viewport_width, 'height': self.viewport_height},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        )
        
        page = await context.new_page()
        
        try:
            # Navigate to page
            await page.goto(url, wait_until='networkidle', timeout=self.timeout)
            
            # Wait additional time for CSR to fully render
            await page.wait_for_timeout(self.wait_time)
            
            # Accept cookies/privacy banner if present
            await self._accept_cookies(page)
            
            # Get page title
            page_title = await page.title()
            
            # Scroll to ensure all content loads (for lazy-loaded content)
            await page.evaluate("""
                async () => {
                    await new Promise((resolve) => {
                        let totalHeight = 0;
                        const distance = 100;
                        const timer = setInterval(() => {
                            const scrollHeight = document.body.scrollHeight;
                            window.scrollBy(0, distance);
                            totalHeight += distance;
                            
                            if(totalHeight >= scrollHeight){
                                clearInterval(timer);
                                window.scrollTo(0, 0);
                                resolve();
                            }
                        }, 100);
                    });
                }
            """)
            
            # Wait a bit more after scrolling
            await page.wait_for_timeout(1000)
            
            # Take screenshot
            filename = self._get_safe_filename(url)
            screenshot_path = self.screenshots_dir / f"{filename}.png"
            await page.screenshot(path=str(screenshot_path), full_page=True)
            
            # Get page content (text)
            page_content = await page.content()
            
            # Extract visible text
            visible_text = await page.evaluate("""
                () => {
                    const body = document.body;
                    return body ? body.innerText || body.textContent || '' : '';
                }
            """)
            
            logger.info(f"Successfully scraped {url} - Screenshot saved to {screenshot_path}")
            
            return {
                'url': url,
                'title': page_title,
                'screenshot_path': str(screenshot_path),
                'html_content': page_content,
                'text_content': visible_text,
                'filename': filename
            }
            
        except Exception as e:
            logger.error(f"Error scraping {url}: {e}")
            return {
                'url': url,
                'title': f'Error: {str(e)}',
                'screenshot_path': '',
                'html_content': '',
                'text_content': '',
                'filename': self._get_safe_filename(url),
                'error': str(e)
            }
        finally:
            await page.close()
            await context.close()
    
    async def scrape_pages(self, urls: List[str], max_concurrent: int = 3) -> List[Dict[str, str]]:
        """Scrape multiple pages with concurrency control."""
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def scrape_with_semaphore(url: str):
            async with semaphore:
                return await self.scrape_page(url)
        
        tasks = [scrape_with_semaphore(url) for url in urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Filter out exceptions and log them
        valid_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Error processing {urls[i]}: {result}")
            else:
                valid_results.append(result)
        
        return valid_results


if __name__ == "__main__":
    from config import SCREENSHOTS_DIR
    
    async def test_scraper():
        scraper = PageScraper(SCREENSHOTS_DIR)
        try:
            result = await scraper.scrape_page("https://droplinked.com/")
            print(f"\nScraped page:")
            print(f"  URL: {result['url']}")
            print(f"  Title: {result['title']}")
            print(f"  Screenshot: {result['screenshot_path']}")
        finally:
            await scraper.close()
    
    asyncio.run(test_scraper())

