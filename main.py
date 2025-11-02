"""Main script to orchestrate the knowledge extraction process."""

import asyncio
import logging
from pathlib import Path
from typing import List, Dict
import json
from datetime import datetime

from config import (
    SITEMAP_URL,
    COMPANY_DESCRIPTION_FILE,
    SCREENSHOTS_DIR,
    MARKDOWN_DIR,
    FINAL_OUTPUT_DIR,
    OUTPUT_DIR
)
from sitemap_parser import SitemapParser
from page_scraper import PageScraper
from ai_integration import AIAnalyzer

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class KnowledgeExtractor:
    """Main orchestrator for knowledge extraction."""
    
    def __init__(self):
        # Load company description
        self.company_description = COMPANY_DESCRIPTION_FILE.read_text(encoding='utf-8')
        logger.info("Company description loaded")
        
        # Initialize components
        self.sitemap_parser = SitemapParser(SITEMAP_URL)
        self.page_scraper = PageScraper(SCREENSHOTS_DIR)
        self.ai_analyzer = AIAnalyzer(self.company_description)
        
        # Track progress
        self.progress_file = OUTPUT_DIR / "progress.json"
    
    def reset_output(self):
        """Reset/Clean all previously generated output files and directories."""
        logger.info("Resetting output directories...")
        
        # Delete all screenshots
        if SCREENSHOTS_DIR.exists():
            screenshot_count = 0
            for file in SCREENSHOTS_DIR.iterdir():
                if file.is_file():
                    try:
                        file.unlink()
                        screenshot_count += 1
                    except Exception as e:
                        logger.warning(f"Could not delete screenshot {file.name}: {e}")
            if screenshot_count > 0:
                logger.info(f"Deleted {screenshot_count} screenshot(s)")
        
        # Delete all markdown files
        if MARKDOWN_DIR.exists():
            markdown_count = 0
            for file in MARKDOWN_DIR.iterdir():
                if file.is_file() and file.suffix == '.md':
                    try:
                        file.unlink()
                        markdown_count += 1
                    except Exception as e:
                        logger.warning(f"Could not delete markdown {file.name}: {e}")
            if markdown_count > 0:
                logger.info(f"Deleted {markdown_count} markdown file(s)")
        
        # Delete all final output files
        if FINAL_OUTPUT_DIR.exists():
            final_count = 0
            for file in FINAL_OUTPUT_DIR.iterdir():
                if file.is_file():
                    try:
                        file.unlink()
                        final_count += 1
                    except Exception as e:
                        logger.warning(f"Could not delete final output {file.name}: {e}")
            if final_count > 0:
                logger.info(f"Deleted {final_count} final output file(s)")
        
        # Delete progress file
        if self.progress_file.exists():
            try:
                self.progress_file.unlink()
                logger.info("Deleted progress.json")
            except Exception as e:
                logger.warning(f"Could not delete progress.json: {e}")
        
        logger.info("Output reset complete")
    
    def load_progress(self) -> dict:
        """Load previous progress if exists."""
        if self.progress_file.exists():
            try:
                return json.loads(self.progress_file.read_text(encoding='utf-8'))
            except Exception as e:
                logger.warning(f"Could not load progress file: {e}")
        return {
            'processed_urls': [],
            'failed_urls': [],
            'completed': False
        }
    
    def save_progress(self, progress: dict):
        """Save current progress."""
        try:
            self.progress_file.write_text(
                json.dumps(progress, indent=2),
                encoding='utf-8'
            )
        except Exception as e:
            logger.error(f"Could not save progress: {e}")
    
    async def extract_urls(self) -> List[str]:
        """Extract all URLs from sitemap."""
        logger.info("Step 1: Extracting URLs from sitemap...")
        urls = self.sitemap_parser.get_all_urls()
        logger.info(f"Found {len(urls)} URLs")
        return urls
    
    async def scrape_pages(self, urls: List[str]) -> List[dict]:
        """Scrape all pages and take screenshots."""
        logger.info("Step 2: Scraping pages and taking screenshots...")
        
        # Load progress
        progress = self.load_progress()
        processed_urls = set(progress.get('processed_urls', []))
        
        # Filter out already processed URLs
        urls_to_process = [url for url in urls if url not in processed_urls]
        
        if not urls_to_process:
            logger.info("All URLs already processed")
            return []
        
        logger.info(f"Processing {len(urls_to_process)} new URLs...")
        
        # Initialize scraper
        await self.page_scraper.initialize()
        
        try:
            # Scrape pages (with concurrency limit)
            results = await self.page_scraper.scrape_pages(urls_to_process, max_concurrent=3)
            
            # Update progress
            for result in results:
                if 'error' not in result:
                    progress['processed_urls'].append(result['url'])
                else:
                    progress['failed_urls'].append(result['url'])
            
            self.save_progress(progress)
            
            return results
        finally:
            await self.page_scraper.close()
    
    def generate_markdowns(self, page_results: List[dict]) -> List[Path]:
        """Generate markdown files for each page."""
        logger.info("Step 3: Generating markdown files...")
        
        markdown_files = []
        
        for result in page_results:
            if 'error' in result:
                logger.warning(f"Skipping {result['url']} due to error")
                continue
            
            # Analyze page with AI
            markdown_content = self.ai_analyzer.analyze_page(result)
            
            # Save markdown file
            filename = f"{result['filename']}.md"
            markdown_path = MARKDOWN_DIR / filename
            
            try:
                # Add metadata header
                full_markdown = f"""---
url: {result['url']}
title: {result.get('title', 'Unknown')}
screenshot: {result.get('screenshot_path', '')}
---

{markdown_content}
"""
                markdown_path.write_text(full_markdown, encoding='utf-8')
                markdown_files.append(markdown_path)
                logger.info(f"Generated markdown: {filename}")
            except Exception as e:
                logger.error(f"Error generating markdown for {result['url']}: {e}")
        
        logger.info(f"Generated {len(markdown_files)} markdown files")
        return markdown_files
    
    def generate_final_summary(self, markdown_files: List[Path]):
        """Generate final comprehensive summary."""
        logger.info("Step 4: Generating final summary...")
        
        # Get all markdown files (including any previously generated)
        all_markdown_files = list(MARKDOWN_DIR.glob("*.md"))
        
        if not all_markdown_files:
            logger.warning("No markdown files found for summary")
            return
        
        # Generate summary using AI
        summary_content = self.ai_analyzer.create_summary(all_markdown_files)
        
        # Save final summary
        final_summary_path = FINAL_OUTPUT_DIR / "droplinked_comprehensive_guide.md"
        
        try:
            # Add header with metadata
            full_summary = f"""# Comprehensive Guide to droplinked Platform

**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

This document provides a comprehensive overview of the droplinked platform based on analysis of {len(all_markdown_files)} pages.

---

{summary_content}

---

## Appendix: All Pages

"""
            for md_file in sorted(all_markdown_files):
                full_summary += f"- [{md_file.stem}](./markdown/{md_file.name})\n"
            
            final_summary_path.write_text(full_summary, encoding='utf-8')
            logger.info(f"Final summary saved: {final_summary_path}")
        except Exception as e:
            logger.error(f"Error generating final summary: {e}")
    
    async def run(self):
        """Run the complete extraction process."""
        logger.info("Starting droplinked knowledge extraction...")
        
        # Reset all previously generated resources
        self.reset_output()
        
        try:
            # Step 1: Extract URLs from sitemap
            urls = await self.extract_urls()
            
            # Step 2: Scrape pages and take screenshots
            page_results = await self.scrape_pages(urls)
            
            # Step 3: Generate markdown files for each page
            markdown_files = self.generate_markdowns(page_results)
            
            # Step 4: Generate final summary
            self.generate_final_summary(markdown_files)
            
            logger.info("Knowledge extraction completed successfully!")
            logger.info(f"Results saved in: {OUTPUT_DIR}")
            
        except Exception as e:
            logger.error(f"Error during extraction: {e}", exc_info=True)
            raise


async def main():
    """Main entry point."""
    extractor = KnowledgeExtractor()
    await extractor.run()


if __name__ == "__main__":
    asyncio.run(main())

