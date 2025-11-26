"""
Web Search Module using SerpAPI
"""
from serpapi import GoogleSearch
from typing import List, Dict, Optional
import config


def search_web(query: str, num_results: int = None) -> List[Dict]:
    """
    Search the web using SerpAPI
    
    Args:
        query: Search query string
        num_results: Number of results to return (default from config)
    
    Returns:
        List of search results with title, link, snippet
    """
    if not config.SERPAPI_KEY:
        raise ValueError("SERPAPI_KEY is not configured. Please set it in .env file")
    
    num_results = num_results or config.MAX_SEARCH_RESULTS
    
    params = {
        "q": query,
        "api_key": config.SERPAPI_KEY,
        "num": num_results,
        "hl": config.SEARCH_LANGUAGE,
        "gl": "vn"  # Vietnam region
    }
    
    try:
        search = GoogleSearch(params)
        results = search.get_dict()
        
        organic_results = results.get("organic_results", [])
        
        processed_results = []
        for idx, result in enumerate(organic_results[:num_results], 1):
            processed_results.append({
                "index": idx,
                "title": result.get("title", ""),
                "link": result.get("link", ""),
                "snippet": result.get("snippet", ""),
                "displayed_link": result.get("displayed_link", ""),
            })
        
        return processed_results
    
    except Exception as e:
        print(f"Error searching web: {e}")
        return []


def format_search_results(results: List[Dict]) -> str:
    """
    Format search results for display or LLM processing
    
    Args:
        results: List of search results
    
    Returns:
        Formatted string of results
    """
    if not results:
        return "Không tìm thấy kết quả nào."
    
    formatted = []
    for r in results:
        formatted.append(
            f"{r['index']}. **{r['title']}**\n"
            f"   URL: {r['link']}\n"
            f"   Mô tả: {r['snippet']}\n"
        )
    
    return "\n".join(formatted)


def get_urls_by_indices(results: List[Dict], indices: List[int]) -> List[str]:
    """
    Get URLs from search results by their indices
    
    Args:
        results: List of search results
        indices: List of indices to extract
    
    Returns:
        List of URLs
    """
    urls = []
    for idx in indices:
        for result in results:
            if result["index"] == idx:
                urls.append(result["link"])
                break
    return urls
