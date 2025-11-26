"""
Web Crawler Module using Crawl4AI
Handles crawling web pages and extracting clean content for LLM
"""
import asyncio
import re
import subprocess
import sys
from typing import List, Dict, Optional
from bs4 import BeautifulSoup
import aiohttp
import config

# Check if crawl4ai is available
try:
    from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig
    CRAWL4AI_AVAILABLE = True
except ImportError:
    CRAWL4AI_AVAILABLE = False


def crawl_url_sync_with_crawl4ai(url: str) -> Optional[str]:
    """
    Crawl a single URL using Crawl4AI in a separate process to avoid asyncio issues
    
    Args:
        url: URL to crawl
    
    Returns:
        Markdown content or None if failed
    """
    script = f'''
import asyncio
import sys

async def crawl():
    try:
        from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig
        
        browser_config = BrowserConfig(
            headless=True,
            verbose=False
        )
        
        crawl_config = CrawlerRunConfig(
            word_count_threshold=10,
            exclude_external_links=True,
            remove_overlay_elements=True,
            process_iframes=False
        )
        
        async with AsyncWebCrawler(config=browser_config) as crawler:
            result = await crawler.arun(url="{url}", config=crawl_config)
            if result.success:
                content = result.markdown or result.extracted_content or ""
                print(content)
            else:
                print("")
    except Exception as e:
        print("", file=sys.stderr)

asyncio.run(crawl())
'''
    
    try:
        result = subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True,
            text=True,
            timeout=config.CRAWL_TIMEOUT + 10,
            encoding='utf-8',
            errors='replace'
        )
        
        content = result.stdout.strip()
        if content:
            return clean_content(content)
        return None
    except subprocess.TimeoutExpired:
        print(f"Timeout crawling {url}")
        return None
    except Exception as e:
        print(f"Error crawling {url}: {e}")
        return None


async def crawl_with_aiohttp(url: str) -> Optional[str]:
    """
    Fallback crawler using aiohttp and BeautifulSoup
    
    Args:
        url: URL to crawl
    
    Returns:
        Cleaned text content or None if failed
    """
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    
    try:
        timeout = aiohttp.ClientTimeout(total=config.CRAWL_TIMEOUT)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url, headers=headers, ssl=False) as response:
                if response.status == 200:
                    html = await response.text()
                    return extract_text_from_html(html)
                return None
    except Exception as e:
        print(f"aiohttp error for {url}: {e}")
        return None


def extract_text_from_html(html: str) -> str:
    """
    Extract clean text from HTML using BeautifulSoup
    
    Args:
        html: Raw HTML content
    
    Returns:
        Cleaned text content
    """
    soup = BeautifulSoup(html, 'html.parser')
    
    # Remove script and style elements
    for element in soup(['script', 'style', 'nav', 'footer', 'header', 
                         'aside', 'form', 'noscript', 'iframe']):
        element.decompose()
    
    # Try to find main content areas
    main_content = (
        soup.find('main') or 
        soup.find('article') or 
        soup.find('div', {'class': re.compile(r'content|article|post|entry', re.I)}) or
        soup.find('div', {'id': re.compile(r'content|article|post|entry', re.I)}) or
        soup.body or
        soup
    )
    
    # Get text
    text = main_content.get_text(separator='\n', strip=True)
    
    return clean_content(text)


def clean_content(content: str) -> str:
    """
    Clean and normalize content
    
    Args:
        content: Raw content string
    
    Returns:
        Cleaned content
    """
    if not content:
        return ""
    
    # Remove excessive whitespace
    content = re.sub(r'\n{3,}', '\n\n', content)
    content = re.sub(r'[ \t]+', ' ', content)
    
    # Remove common noise patterns
    noise_patterns = [
        r'Cookie.*?(?=\n|$)',
        r'Subscribe.*?(?=\n|$)',
        r'Advertisement.*?(?=\n|$)',
        r'Share on.*?(?=\n|$)',
        r'Follow us.*?(?=\n|$)',
        r'\[.*?\]',  # Remove bracketed content like [Read more]
    ]
    
    for pattern in noise_patterns:
        content = re.sub(pattern, '', content, flags=re.IGNORECASE)
    
    # Trim to max length
    if len(content) > config.MAX_CONTENT_LENGTH:
        # Try to cut at sentence boundary
        content = content[:config.MAX_CONTENT_LENGTH]
        last_period = content.rfind('.')
        if last_period > config.MAX_CONTENT_LENGTH * 0.8:
            content = content[:last_period + 1]
    
    return content.strip()


def crawl_url_sync(url: str) -> Dict:
    """
    Crawl a single URL - tries Crawl4AI first, falls back to aiohttp
    
    Args:
        url: URL to crawl
    
    Returns:
        Dictionary with URL and content
    """
    content = None
    
    # Try Crawl4AI first (runs in separate process)
    if CRAWL4AI_AVAILABLE:
        print(f"Crawling with Crawl4AI: {url}")
        content = crawl_url_sync_with_crawl4ai(url)
    
    # Fallback to aiohttp if Crawl4AI fails
    if not content:
        print(f"Fallback to aiohttp: {url}")
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            content = loop.run_until_complete(crawl_with_aiohttp(url))
            loop.close()
        except Exception as e:
            print(f"aiohttp also failed for {url}: {e}")
    
    return {
        "url": url,
        "content": content or "Không thể crawl nội dung từ trang này.",
        "success": bool(content)
    }


def crawl_multiple_urls_sync(urls: List[str]) -> List[Dict]:
    """
    Crawl multiple URLs sequentially (to avoid subprocess issues)
    
    Args:
        urls: List of URLs to crawl
    
    Returns:
        List of dictionaries with URL and content
    """
    results = []
    for url in urls[:config.MAX_URLS_TO_CRAWL]:
        result = crawl_url_sync(url)
        results.append(result)
    return results


async def crawl_url(url: str) -> Dict:
    """
    Async wrapper that calls sync crawl
    
    Args:
        url: URL to crawl
    
    Returns:
        Dictionary with URL and content
    """
    # Run sync crawl in thread pool to not block
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, crawl_url_sync, url)


async def crawl_multiple_urls(urls: List[str]) -> List[Dict]:
    """
    Crawl multiple URLs
    
    Args:
        urls: List of URLs to crawl
    
    Returns:
        List of dictionaries with URL and content
    """
    # Use sync version to avoid nested async issues with subprocess
    return crawl_multiple_urls_sync(urls)


def format_crawled_content(results: List[Dict]) -> str:
    """
    Format crawled content for LLM processing
    
    Args:
        results: List of crawl results
    
    Returns:
        Formatted string of content
    """
    formatted = []
    for i, result in enumerate(results, 1):
        if result["success"]:
            formatted.append(
                f"--- Nguồn {i}: {result['url']} ---\n"
                f"{result['content']}\n"
            )
    
    if not formatted:
        return "Không thể lấy nội dung từ bất kỳ nguồn nào."
    
    return "\n".join(formatted)


# Wrapper function for synchronous usage
def crawl_urls_sync(urls: List[str]) -> List[Dict]:
    """
    Synchronous wrapper for crawling multiple URLs
    
    Args:
        urls: List of URLs to crawl
    
    Returns:
        List of crawl results
    """
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    return loop.run_until_complete(crawl_multiple_urls(urls))
