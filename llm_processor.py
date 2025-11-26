"""
LLM Processor Module using Google Gemini
Handles interactions with Gemini for link selection and answer generation
"""
import re
from typing import List, Optional
import google.generativeai as genai
import config


def configure_gemini():
    """
    Configure Gemini API
    """
    if not config.GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY is not configured. Please set it in .env file")
    
    genai.configure(api_key=config.GEMINI_API_KEY)


def get_gemini_model():
    """
    Get Gemini model instance
    
    Returns:
        Gemini GenerativeModel
    """
    configure_gemini()
    return genai.GenerativeModel(config.GEMINI_MODEL)


def select_relevant_links(question: str, search_results: str, max_urls: int = None) -> List[int]:
    """
    Use LLM to select the most relevant links from search results
    
    Args:
        question: User's question
        search_results: Formatted search results
        max_urls: Maximum number of URLs to select
    
    Returns:
        List of selected indices
    """
    max_urls = max_urls or config.MAX_URLS_TO_CRAWL
    
    model = get_gemini_model()
    
    prompt = config.LINK_SELECTION_PROMPT.format(
        max_urls=max_urls,
        question=question,
        search_results=search_results
    )
    
    try:
        response = model.generate_content(
            prompt,
            generation_config=genai.types.GenerationConfig(
                max_output_tokens=100,
                temperature=0.3
            )
        )
        
        response_text = response.text.strip()
        
        # Parse the response to extract indices
        indices = parse_indices(response_text, max_urls)
        
        return indices
    
    except Exception as e:
        print(f"Error selecting links: {e}")
        # Fallback: return first max_urls indices
        return list(range(1, max_urls + 1))


def parse_indices(response: str, max_count: int) -> List[int]:
    """
    Parse LLM response to extract valid indices
    
    Args:
        response: LLM response text
        max_count: Maximum number of indices to return
    
    Returns:
        List of valid indices
    """
    # Extract all numbers from the response
    numbers = re.findall(r'\d+', response)
    indices = []
    
    for num_str in numbers:
        try:
            num = int(num_str)
            if 1 <= num <= 10 and num not in indices:  # Valid index range
                indices.append(num)
                if len(indices) >= max_count:
                    break
        except ValueError:
            continue
    
    return indices if indices else [1]  # Default to first result if parsing fails


def generate_answer(question: str, web_content: str) -> str:
    """
    Generate final answer using LLM based on crawled web content
    
    Args:
        question: User's question
        web_content: Formatted content from crawled web pages
    
    Returns:
        Generated answer
    """
    model = get_gemini_model()
    
    prompt = config.ANSWER_GENERATION_PROMPT.format(
        question=question,
        web_content=web_content
    )
    
    try:
        response = model.generate_content(
            prompt,
            generation_config=genai.types.GenerationConfig(
                max_output_tokens=config.MAX_TOKENS,
                temperature=0.7
            )
        )
        
        return response.text.strip()
    
    except Exception as e:
        return f"Xin lỗi, đã có lỗi xảy ra khi tạo câu trả lời: {str(e)}"


def chat_completion(messages: List[dict], system_prompt: str = None) -> str:
    """
    General chat completion function for custom interactions
    
    Args:
        messages: List of message dictionaries
        system_prompt: Optional system prompt
    
    Returns:
        Assistant response
    """
    model = get_gemini_model()
    
    # Build prompt for Gemini
    full_prompt = ""
    if system_prompt:
        full_prompt = f"Hướng dẫn hệ thống: {system_prompt}\n\n"
    
    # Add the last user message
    for msg in messages:
        if msg["role"] == "user":
            full_prompt += msg["content"]
    
    try:
        response = model.generate_content(
            full_prompt,
            generation_config=genai.types.GenerationConfig(
                max_output_tokens=config.MAX_TOKENS,
                temperature=0.7
            )
        )
        
        return response.text.strip()
    
    except Exception as e:
        return f"Lỗi: {str(e)}"


def estimate_tokens(text: str) -> int:
    """
    Estimate token count for a text (rough estimation)
    
    Args:
        text: Input text
    
    Returns:
        Estimated token count
    """
    # Rough estimation: ~4 characters per token for mixed Vietnamese/English
    return len(text) // 4
