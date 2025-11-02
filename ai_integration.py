"""AI integration interface for analyzing pages and generating markdown using Gemini AI."""

import os
import time
from typing import Dict, List
from pathlib import Path
import logging
from dotenv import load_dotenv
from google import genai
from google.genai import types
from google.genai.errors import ClientError

# Load environment variables from .env file
load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AIAnalyzer:
    """AI-powered page analysis using Gemini."""
    
    def __init__(self, company_description: str):
        self.company_description = company_description
        self.client = genai.Client(
            api_key=os.environ.get("GEMINI_API_KEY"),
        )
        self.model = "gemini-2.5-flash"
        
        # Rate limiting: Flash has higher quotas, but still need to be respectful
        self.min_delay_between_requests = 15  # 15 seconds delay (Flash is faster and has higher limits)
        self.last_request_time = 0
        
        if not os.environ.get("GEMINI_API_KEY"):
            logger.warning("GEMINI_API_KEY not found in environment. Please set it in .env file")
    
    def analyze_page(self, page_data: Dict[str, str]) -> str:
        """Analyze a page and return markdown content.
        
        Args:
            page_data: Dictionary containing:
                - url: Page URL
                - title: Page title
                - screenshot_path: Path to screenshot
                - html_content: Full HTML content
                - text_content: Extracted text content
                - filename: Safe filename for the page
        
        Returns:
            str: Markdown content describing the page
        """
        screenshot_path = page_data.get('screenshot_path', '')
        url = page_data.get('url', 'Unknown')
        
        # Check if screenshot exists and log details
        screenshot_exists = False
        if screenshot_path:
            screenshot_path_obj = Path(screenshot_path)
            if screenshot_path_obj.exists():
                screenshot_exists = True
                file_size = screenshot_path_obj.stat().st_size
                logger.info(f"Screenshot found: {screenshot_path} (size: {file_size} bytes)")
            else:
                logger.warning(f"Screenshot path provided but file does not exist: {screenshot_path}")
        else:
            logger.warning(f"No screenshot path provided for URL: {url}")
        
        # Create prompt that emphasizes image analysis
        prompt = self._create_prompt(page_data, has_image=screenshot_exists)
        
        try:
            # Prepare content parts - start with image if available (matches Google's format)
            parts = []
            
            # Add screenshot image FIRST if available (Google's recommended order: image first, then text)
            if screenshot_exists:
                try:
                    image_file = Path(screenshot_path)
                    image_data = image_file.read_bytes()
                    
                    # Determine mime type based on file extension (like gemini_example.py)
                    if screenshot_path.lower().endswith(".png"):
                        mime_type = "image/png"
                    elif screenshot_path.lower().endswith(".jpg") or screenshot_path.lower().endswith(".jpeg"):
                        mime_type = "image/jpeg"
                    else:
                        mime_type = "image/png"  # Default to PNG
                    
                    logger.info(f"Loading screenshot: {screenshot_path}")
                    logger.info(f"Image size: {len(image_data)} bytes, MIME type: {mime_type}")
                    
                    # Create image part (matching gemini_example.py format)
                    image_part = types.Part.from_bytes(
                        mime_type=mime_type,
                        data=image_data,
                    )
                    parts.append(image_part)
                    logger.info("✓ Screenshot image successfully added to Gemini request")
                except Exception as e:
                    logger.error(f"✗ Error reading screenshot file: {e}", exc_info=True)
                    logger.warning("Continuing without image")
            
            # Add text prompt (after image, as Google suggests)
            parts.append(types.Part.from_text(text=prompt))
            logger.info(f"✓ Text prompt added ({len(prompt)} chars)")
            
            # Create contents array (matching gemini_example.py format)
            contents = [
                types.Content(
                    role="user",
                    parts=parts,
                ),
            ]
            
            logger.info(f"Total parts in request: {len(parts)} (Image: {screenshot_exists}, Text: True)")
            
            # Verify parts structure
            if screenshot_exists:
                # Verify image part is actually in the parts list
                has_image_part = any(
                    hasattr(p, 'inline_data') or hasattr(p, 'file_data') 
                    for p in parts
                )
                logger.info(f"Image part verification: {'✓ Found' if has_image_part else '✗ Missing'}")
            
            # Configure generation with thinking budget
            # Note: Not using image_config.image_size="1K" as it compresses too much
            # Using larger images for better accuracy
            generate_content_config = types.GenerateContentConfig(
                thinking_config=types.ThinkingConfig(
                    thinking_budget=-1,  # -1 means unlimited thinking time
                ),
            )
            
            logger.info(f"Sending request to Gemini API for: {url}")
            logger.info(f"Request details - Model: {self.model}, Has image: {screenshot_exists}")
            
            # Rate limiting: Wait if needed to respect API limits
            self._wait_for_rate_limit()
            
            # Generate content with retry logic for rate limits
            max_retries = 3
            retry_delay = 60  # Start with 60 seconds delay
            
            for attempt in range(max_retries):
                try:
                    response = self.client.models.generate_content(
                        model=self.model,
                        contents=contents,
                        config=generate_content_config,
                    )
                    self.last_request_time = time.time()
                    logger.info("✓ Received response from Gemini API")
                    break  # Success, exit retry loop
                    
                except ClientError as e:
                    error_code = getattr(e, 'status_code', None)
                    if error_code == 429:  # Rate limit exceeded
                        if attempt < max_retries - 1:
                            # Extract retry delay from error if available
                            retry_info = getattr(e, 'details', {})
                            if isinstance(retry_info, dict):
                                for detail in retry_info.get('details', []):
                                    if detail.get('@type') == 'type.googleapis.com/google.rpc.RetryInfo':
                                        retry_after = int(float(detail.get('retryDelay', retry_delay)))
                                        logger.warning(f"Rate limit exceeded. Retrying in {retry_after} seconds... (attempt {attempt + 1}/{max_retries})")
                                        time.sleep(retry_after)
                                        retry_delay = retry_after + 10  # Add buffer for next retry
                                        break
                                else:
                                    logger.warning(f"Rate limit exceeded. Waiting {retry_delay} seconds... (attempt {attempt + 1}/{max_retries})")
                                    time.sleep(retry_delay)
                                    retry_delay = min(retry_delay * 2, 120)  # Exponential backoff, max 2 minutes
                            else:
                                logger.warning(f"Rate limit exceeded. Waiting {retry_delay} seconds... (attempt {attempt + 1}/{max_retries})")
                                time.sleep(retry_delay)
                                retry_delay = min(retry_delay * 2, 120)
                        else:
                            logger.error("Max retries reached for rate limiting")
                            raise
                    else:
                        # Other error, don't retry
                        raise
                except Exception as e:
                    # For other exceptions, don't retry
                    raise
            
            # Extract text from response
            markdown_content = ""
            if response and hasattr(response, 'text') and response.text:
                markdown_content = response.text
                logger.info(f"Successfully received response from Gemini ({len(markdown_content)} chars)")
            else:
                # Check for alternative response structure
                if hasattr(response, 'candidates') and response.candidates:
                    if hasattr(response.candidates[0], 'content'):
                        content = response.candidates[0].content
                        if hasattr(content, 'parts'):
                            text_parts = [p.text for p in content.parts if hasattr(p, 'text')]
                            markdown_content = "".join(text_parts)
                            logger.info(f"Extracted response from candidates ({len(markdown_content)} chars)")
                
                if not markdown_content:
                    logger.error("No text found in Gemini response")
                    logger.error(f"Response object: {response}")
                    logger.error(f"Response type: {type(response)}")
                    logger.error("Falling back to placeholder analysis")
                    return self._placeholder_analysis(page_data)
            
            logger.info(f"Successfully analyzed page: {url}")
            return markdown_content
            
        except Exception as e:
            logger.error(f"Error analyzing page with Gemini: {e}", exc_info=True)
            logger.error(f"Error type: {type(e).__name__}")
            logger.info("Falling back to placeholder analysis")
            return self._placeholder_analysis(page_data)
    
    def _wait_for_rate_limit(self):
        """Wait if necessary to respect API rate limits."""
        current_time = time.time()
        time_since_last_request = current_time - self.last_request_time
        
        if time_since_last_request < self.min_delay_between_requests:
            wait_time = self.min_delay_between_requests - time_since_last_request
            logger.info(f"Rate limiting: Waiting {wait_time:.1f} seconds before next request...")
            time.sleep(wait_time)
    
    def _create_prompt(self, page_data: Dict[str, str], has_image: bool = False) -> str:
        """Create a prompt for AI analysis focused on knowledge extraction."""
        url = page_data.get('url', 'Unknown URL')
        title = page_data.get('title', 'Unknown Title')
        text_content = page_data.get('text_content', '')

        # The persona for the AI: an expert creating a knowledge base.
        persona = "You are an expert technical writer and information architect. Your task is to analyze a webpage from droplinked.com and create a detailed, factual, and well-structured knowledge base article about it. This article will be used to train a chatbot, so clarity, accuracy, and structure are paramount."

        # Instructions on how to use the provided materials.
        source_instructions = """
You have been provided with the following materials:

1.  **Company Context:** A high-level description of the droplinked platform.

2.  **Page Information:** The URL and Title of the specific page.

3.  **Screenshot Image:** A visual snapshot of the page. Use this to understand the UI, context, and to identify features, buttons, and data shown in examples.

4.  **Full Text Content:** The complete text extracted from the page. This is your primary source for detailed information.



Your goal is to synthesize information from ALL these sources into a definitive knowledge article. Focus on extracting facts, features, benefits, and processes.

"""

        # The core instructions for the output format and content.
        output_instructions = f"""

**Your Task:**

Create a comprehensive markdown document about the page: "{title}".



**CRITICAL INSTRUCTIONS:**

1.  **Adopt the Persona:** Act as the expert technical writer.

2.  **Focus on "What," not "How it Looks":** Do not describe colors, fonts, or basic layout unless it's essential to understanding a feature. Instead, explain what each section and feature *is* and *does*.

3.  **Extract All Key Information:**

    *   **Purpose:** What is the primary goal of this page? (e.g., "This page explains the Onchain Affiliate feature," "This is a landing page for the D3 partnership").

    *   **Features & Functionalities:** List and describe every specific feature, tool, or capability mentioned (e.g., "Tokenpay," "Mint to Merch," "AI-Powered Shop Creator"). Use the exact names from the text.

    *   **Benefits & Value Proposition:** Extract all stated benefits for users (e.g., "lower fees," "faster transactions," "transparent commissions").

    *   **Processes & How-Tos:** If the page is a guide, detail the step-by-step process.

    *   **Target Audience:** Identify who the page or feature is for (e.g., "Creators," "Merchants," "Enterprises").

    *   **Pricing/Plans:** If pricing or plan details are mentioned, extract them accurately.

4.  **Structure the Markdown Clearly:** Use a logical structure with semantic headings. For example:

    - `# Page Title | Droplinked`

    - `## 1. Page Overview` (Purpose and summary)

    - `## 2. Key Features` (Detailed list of each feature with descriptions)

    - `## 3. Benefits Highlighted` (Bulleted list of user benefits)

    - `## 4. Step-by-Step Guides` (If applicable)

    - `## 5. Platform Integration` (How this page/feature connects to the broader droplinked ecosystem)

    - `## 6. Important Details` (Calls-to-action, specific data points, target audience)



**BEGIN ANALYSIS:**



**Company Context:**

{self.company_description}



**Page Information:**

- URL: {url}

- Title: {title}



**Full Text Content from Page:**

{text_content}

"""

        prompt = f"{persona}\n\n{source_instructions}\n\n{output_instructions}"
        return prompt
    
    def _placeholder_analysis(self, page_data: Dict[str, str]) -> str:
        """Placeholder analysis that returns basic markdown."""
        url = page_data['url']
        title = page_data.get('title', 'Unknown Title')
        
        markdown = f"""# {title}

**URL:** {url}

## Page Analysis

This page is part of the droplinked platform. 

**Note:** This is a placeholder analysis. Please integrate your AI code to generate proper analysis.

## Screenshot

Screenshot saved at: {page_data.get('screenshot_path', 'N/A')}

## Content Preview

{page_data.get('text_content', '')[:500]}...

---
*This analysis was generated automatically. Please integrate your AI system to provide detailed analysis.*
"""
        return markdown
    
    def create_summary(self, markdown_files: List[Path]) -> str:
        """Create a comprehensive summary from all page markdown files.
        
        Args:
            markdown_files: List of paths to individual page markdown files
        
        Returns:
            str: Comprehensive summary markdown
        """
        try:
            # Read all markdown content
            combined_content = self._read_all_markdowns(markdown_files)
            
            summary_prompt = f"""You are a master technical writer tasked with creating the ultimate comprehensive guide to the droplinked platform. You will be given the complete knowledge base, consisting of detailed analyses of every single page on the website.



Your mission is to synthesize all this information into a single, cohesive, and logically structured master document. This guide will be the definitive source of truth for the company's chatbot and internal teams.



**Company Context:**

{self.company_description}



**Individual Page Analyses (Complete Knowledge Base):**

{combined_content}



**CRITICAL INSTRUCTIONS:**



1.  **Synthesize, Don't Just List:** Do not simply concatenate the page analyses. Your primary job is to find all mentions of a specific feature (e.g., "Onchain Affiliate," "Tokenpay," "AI-Powered Shop Creator") across all files and merge them into one complete, definitive section for that feature. Eliminate redundancy.



2.  **Create a Logical Structure:** Organize the final document in a way that makes sense for someone learning about the platform from scratch. I recommend the following structure, but feel free to improve it:



    -   `# Comprehensive Guide to droplinked Platform`

    -   `## 1. Executive Summary` (A high-level overview of what droplinked is, its vision, and its core value proposition).

    -   `## 2. Core Philosophy and Value Proposition` (Mission, Vision, Problems Solved).

    -   `## 3. Comprehensive Features and Capabilities` (This should be the largest section. Create subsections for each major feature category).

        -   `### 3.1. Storefront Creation & Management` (AI Shop Creator, No-Code Designer, Metaverse Stores).

        -   `### 3.2. Product & Inventory Management` (Physical, Digital, POD, Tokenization, DPPs).

        -   `### 3.3. Payment & Financial Solutions` (Crypto/Fiat, Payment Links, Tokenpay, Business Financing).

        -   `### 3.4. Affiliate & Collaboration Tools` (Onchain Affiliate, Decentralized Network).

        -   `### 3.5. Community Engagement & Incentives` (Token Gating, Social Quests, Partner Integrations like Unstoppable Domains).

        -   `### 3.6. Automation & Intelligence (Agentic Commerce)` (AI Assistant, etc.).

        -   `### 3.7. Enterprise & API Solutions`

    -   `## 4. How Droplinked Components Work Together (Platform Integration)` (Explain the unified ecosystem).

    -   `## 5. Key Use Cases and Benefits` (Group benefits by user type: For Creators, For Merchants, For Affiliates, etc.).

    -   `## 6. Ecosystem & Partnerships` (List all mentioned partners like Polygon, Circle, etc.).

    -   `## 7. User Experience and Support` (UI/UX, AI Assistant, Community Channels).



3.  **Be Factual and Detailed:** Use the information from the provided page analyses as your source of truth. Extract specific details, feature names, and benefits accurately.



4.  **Use Clear Formatting:** Utilize markdown headings, subheadings, bullet points, and bold text to make the document highly scannable and easy for a machine to parse.



**Produce the final, comprehensive guide below.**

"""

            contents = [
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_text(text=summary_prompt),
                    ],
                ),
            ]
            
            # Configure generation with thinking budget
            generate_content_config = types.GenerateContentConfig(
                thinking_config=types.ThinkingConfig(
                    thinking_budget=-1,  # -1 means unlimited thinking time
                ),
            )
            
            logger.info(f"Creating comprehensive summary from {len(markdown_files)} pages")
            
            # Rate limiting: Wait if needed to respect API limits
            self._wait_for_rate_limit()
            
            # Generate summary with retry logic for rate limits
            max_retries = 3
            retry_delay = 60
            
            for attempt in range(max_retries):
                try:
                    response = self.client.models.generate_content(
                        model=self.model,
                        contents=contents,
                        config=generate_content_config,
                    )
                    self.last_request_time = time.time()
                    break  # Success, exit retry loop
                    
                except ClientError as e:
                    error_code = getattr(e, 'status_code', None)
                    if error_code == 429:  # Rate limit exceeded
                        if attempt < max_retries - 1:
                            retry_info = getattr(e, 'details', {})
                            if isinstance(retry_info, dict):
                                for detail in retry_info.get('details', []):
                                    if detail.get('@type') == 'type.googleapis.com/google.rpc.RetryInfo':
                                        retry_after = int(float(detail.get('retryDelay', retry_delay)))
                                        logger.warning(f"Rate limit exceeded for summary. Retrying in {retry_after} seconds... (attempt {attempt + 1}/{max_retries})")
                                        time.sleep(retry_after)
                                        retry_delay = retry_after + 10
                                        break
                                else:
                                    logger.warning(f"Rate limit exceeded. Waiting {retry_delay} seconds... (attempt {attempt + 1}/{max_retries})")
                                    time.sleep(retry_delay)
                                    retry_delay = min(retry_delay * 2, 120)
                            else:
                                logger.warning(f"Rate limit exceeded. Waiting {retry_delay} seconds... (attempt {attempt + 1}/{max_retries})")
                                time.sleep(retry_delay)
                                retry_delay = min(retry_delay * 2, 120)
                        else:
                            logger.error("Max retries reached for summary rate limiting")
                            raise
                    else:
                        raise
                except Exception as e:
                    raise
            
            if response.text:
                logger.info("Successfully generated comprehensive summary")
                return response.text
            else:
                logger.warning("No text in Gemini response for summary, using fallback")
                return self._placeholder_summary(markdown_files)
                
        except Exception as e:
            logger.error(f"Error creating summary with Gemini: {e}")
            logger.info("Falling back to placeholder summary")
            return self._placeholder_summary(markdown_files)
    
    def _read_all_markdowns(self, markdown_files: List[Path]) -> str:
        """Read all markdown files and combine content."""
        combined = []
        for md_file in markdown_files:
            if md_file.exists():
                combined.append(f"\n\n# From {md_file.name}\n\n")
                combined.append(md_file.read_text(encoding='utf-8'))
        return "\n".join(combined)
    
    def _placeholder_summary(self, markdown_files: List[Path]) -> str:
        """Placeholder summary implementation."""
        summary = f"""# Comprehensive Guide to droplinked Platform

## Overview

This document provides a comprehensive overview of the droplinked platform based on analysis of all available pages.

## Company Description

{self.company_description}

## Pages Analyzed

"""
        for md_file in markdown_files:
            if md_file.exists():
                summary += f"- `{md_file.name}`\n"
        
        summary += f"""

## Detailed Page Information

Please refer to individual page markdown files for detailed information.

Total pages analyzed: {len(markdown_files)}

---
*This is a placeholder summary. Please integrate your AI system to generate a comprehensive analysis.*
"""
        return summary


if __name__ == "__main__":
    from config import COMPANY_DESCRIPTION_FILE
    
    description = COMPANY_DESCRIPTION_FILE.read_text(encoding='utf-8')
    analyzer = AIAnalyzer(description)
    
    # Test with sample data
    sample_data = {
        'url': 'https://droplinked.com/',
        'title': 'droplinked Homepage',
        'screenshot_path': 'test.png',
        'text_content': 'Sample content...'
    }
    
    result = analyzer.analyze_page(sample_data)
    print(result)

