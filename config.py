"""Configuration file for the droplinked knowledge extractor."""

import os
from pathlib import Path

# Base directory for the project
BASE_DIR = Path(__file__).parent

# Output directories
OUTPUT_DIR = BASE_DIR / "output"
SCREENSHOTS_DIR = OUTPUT_DIR / "screenshots"
MARKDOWN_DIR = OUTPUT_DIR / "markdown"
FINAL_OUTPUT_DIR = OUTPUT_DIR / "final"

# Input files
COMPANY_DESCRIPTION_FILE = BASE_DIR / "company_description.txt"
SITEMAP_URL = "https://droplinked.com/sitemap.xml"

# Playwright settings
PLAYWRIGHT_TIMEOUT = 30000  # 30 seconds
SCREENSHOT_WAIT_TIME = 3000  # 3 seconds after page load for CSR
VIEWPORT_WIDTH = 1920
VIEWPORT_HEIGHT = 1080

# AI prompt template (will be filled by user's AI integration)
AI_PROMPT_TEMPLATE = """Analyze the following screenshot and page content from droplinked.com and provide a comprehensive summary.

Company Context:
{company_description}

Page URL: {page_url}
Page Title: {page_title}

Please analyze this page and write a detailed markdown document explaining:
1. What this page is about
2. Key features or information presented
3. How it relates to droplinked's overall platform
4. Important details users should know

Screenshot has been saved at: {screenshot_path}
"""

# Create output directories if they don't exist
OUTPUT_DIR.mkdir(exist_ok=True)
SCREENSHOTS_DIR.mkdir(exist_ok=True)
MARKDOWN_DIR.mkdir(exist_ok=True)
FINAL_OUTPUT_DIR.mkdir(exist_ok=True)

