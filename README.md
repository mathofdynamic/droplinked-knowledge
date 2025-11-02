# Droplinked Knowledge Extractor

This project extracts knowledge from the droplinked.com website by visiting all pages listed in the sitemap, taking screenshots, and generating comprehensive markdown documentation.

## Features

- **Sitemap Parsing**: Automatically extracts all URLs from droplinked.com sitemap
- **Page Scraping**: Uses Playwright to fully load CSR (Client-Side Rendered) pages
- **Screenshot Capture**: Takes full-page screenshots of each page
- **AI Integration**: Uses Google Gemini 2.5 Pro for intelligent page analysis
- **Image Analysis**: Analyzes screenshots along with page content for comprehensive understanding
- **Markdown Generation**: Creates individual markdown files for each page
- **Comprehensive Summary**: Generates a final summary document using AI

## Project Structure

```
droplinked_knowledge_extractor/
├── main.py                 # Main orchestrator script
├── sitemap_parser.py       # Parses XML sitemap
├── page_scraper.py         # Playwright-based page scraper
├── ai_integration.py       # AI integration interface
├── config.py              # Configuration settings
├── company_description.txt # Company description text
├── requirements.txt       # Python dependencies
├── README.md             # This file
└── output/               # Generated output
    ├── screenshots/      # Page screenshots
    ├── markdown/         # Individual page markdown files
    ├── final/            # Final summary document
    └── progress.json     # Progress tracking
```

## Setup

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Install Playwright Browsers**:
   ```bash
   playwright install chromium
   ```

3. **Configure Gemini API**:
   - Create a `.env` file in the project root
   - Add your Gemini API key:
     ```
     GEMINI_API_KEY=your_gemini_api_key_here
     ```
   - Get your API key from: https://aistudio.google.com/app/apikey

## Usage

Run the main script:

```bash
python main.py
```

The script will:
1. Fetch and parse the sitemap from droplinked.com
2. Visit each page using Playwright (handles CSR)
3. Take full-page screenshots
4. Use AI to analyze each page and generate markdown
5. Create a final comprehensive summary

## Output

- **Screenshots**: Saved in `output/screenshots/` directory
- **Markdown Files**: Individual page analyses in `output/markdown/`
- **Final Summary**: Comprehensive guide in `output/final/droplinked_comprehensive_guide.md`
- **Progress Tracking**: `output/progress.json` for resuming interrupted runs

## AI Integration

The project uses Google Gemini 2.5 Pro for AI-powered analysis:

- **Page Analysis**: Each page is analyzed using both the screenshot image and extracted text content
- **Image Processing**: Gemini processes the full-page screenshots to understand visual layout and content
- **Summary Generation**: A comprehensive summary is created by analyzing all individual page markdown files
- **Thinking Budget**: Configured with unlimited thinking time for thorough analysis

## Configuration

Edit `config.py` to customize:
- Timeouts and wait times
- Viewport dimensions
- Output directories
- AI prompt templates

## Notes

- The scraper waits for CSR content to fully load
- Screenshots are full-page captures
- Progress is saved automatically for resuming
- Failed pages are logged in progress.json

## Requirements

- Python 3.8+
- Playwright
- requests
- beautifulsoup4
- lxml
- google-genai
- python-dotenv
- Gemini API key (get from https://aistudio.google.com/app/apikey)

