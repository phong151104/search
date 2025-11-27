"""
LLM Processor Module using Google Gemini
Enhanced version with intent classification, source scoring, and evidence extraction
"""
import re
import json
from typing import List, Dict, Optional, Tuple
import google.generativeai as genai
import config


# Safety settings to prevent blocking - use list format for newer API
SAFETY_SETTINGS = [
    {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_NONE"},
    {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_NONE"},
    {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_NONE"},
    {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_NONE"},
]


def configure_gemini():
    """Configure Gemini API"""
    if not config.GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY is not configured. Please set it in .env file")
    genai.configure(api_key=config.GEMINI_API_KEY)


def get_gemini_model():
    """Get Gemini model instance"""
    configure_gemini()
    return genai.GenerativeModel(config.GEMINI_MODEL)


def safe_generate(model, prompt: str, max_tokens: int = 2000, temperature: float = 0.3) -> Optional[str]:
    """Safely generate content with error handling"""
    try:
        response = model.generate_content(
            prompt,
            generation_config=genai.types.GenerationConfig(
                max_output_tokens=max_tokens,
                temperature=temperature
            ),
            safety_settings=SAFETY_SETTINGS
        )
        
        # Check if response has valid parts
        if response.parts:
            return response.text
        
        # Check for blocking
        if response.prompt_feedback:
            print(f"Prompt feedback: {response.prompt_feedback}")
        
        if hasattr(response, 'candidates') and response.candidates:
            candidate = response.candidates[0]
            if hasattr(candidate, 'finish_reason'):
                print(f"Finish reason: {candidate.finish_reason}")
            if hasattr(candidate, 'safety_ratings'):
                print(f"Safety ratings: {candidate.safety_ratings}")
        
        return None
        
    except Exception as e:
        print(f"Generate error: {e}")
        return None


def safe_json_parse(text: str) -> Optional[Dict]:
    """Safely parse JSON from LLM response"""
    try:
        # Try to find JSON in the response
        text = text.strip()
        
        # Remove markdown code blocks if present
        if text.startswith("```json"):
            text = text[7:]
        elif text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
        
        # Find JSON object or array
        start_obj = text.find('{')
        start_arr = text.find('[')
        
        if start_obj == -1 and start_arr == -1:
            return None
        
        if start_arr != -1 and (start_obj == -1 or start_arr < start_obj):
            # JSON array
            end = text.rfind(']') + 1
            json_str = text[start_arr:end]
        else:
            # JSON object
            end = text.rfind('}') + 1
            json_str = text[start_obj:end]
        
        return json.loads(json_str)
    except json.JSONDecodeError as e:
        print(f"JSON parse error: {e}")
        return None


# ============== STEP 0: Intent Classification + Query Rewriting ==============

def analyze_intent_and_rewrite(question: str) -> Dict:
    """
    Analyze user intent and generate optimized search queries
    
    Returns:
        Dict with intent, freshness, queries, and strategy
    """
    model = get_gemini_model()
    prompt = config.INTENT_QUERY_PROMPT.format(question=question)
    
    default_result = {
        "intent": "FACTUAL",
        "freshness": "EVERGREEN",
        "primary_query": question,
        "alternative_queries": [],
        "required_keywords": [],
        "exclude_keywords": [],
        "preferred_sites": [],
        "reasoning": "Fallback to original query"
    }
    
    response_text = safe_generate(model, prompt, max_tokens=1000, temperature=0.3)
    
    if response_text:
        result = safe_json_parse(response_text)
        if result:
            # Merge with defaults
            for key in default_result:
                if key not in result:
                    result[key] = default_result[key]
            return result
    
    return default_result


# ============== STEP 2: Source Scoring with Reasoning ==============

def score_and_select_sources(
    question: str,
    intent: str,
    freshness: str,
    search_results: str,
    max_urls: int = None,
    max_per_domain: int = None
) -> Dict:
    """
    Score and select sources with detailed reasoning
    
    Returns:
        Dict with selected_sources and rejected_sources
    """
    max_urls = max_urls or config.MAX_URLS_TO_CRAWL
    max_per_domain = max_per_domain or config.MAX_LINKS_PER_DOMAIN
    
    model = get_gemini_model()
    prompt = config.SOURCE_SCORING_PROMPT.format(
        question=question,
        intent=intent,
        freshness=freshness,
        search_results=search_results,
        max_urls=max_urls,
        max_per_domain=max_per_domain
    )
    
    default_result = {
        "selected_sources": [],
        "rejected_sources": []
    }
    
    response_text = safe_generate(model, prompt, max_tokens=2000, temperature=0.3)
    
    if response_text:
        result = safe_json_parse(response_text)
        if result and "selected_sources" in result:
            return result
    
    # Fallback: select first max_urls indices
    print("Fallback to simple selection - selecting first results")
    fallback_sources = []
    for i in range(1, min(max_urls + 1, 6)):
        fallback_sources.append({"index": i, "score": 5, "reason": "Fallback selection"})
    
    return {"selected_sources": fallback_sources, "rejected_sources": []}


def get_selected_urls_from_scores(scored_results: Dict, search_results: List[Dict]) -> List[str]:
    """Extract URLs from scored results"""
    urls = []
    selected = scored_results.get("selected_sources", [])
    
    for source in selected:
        idx = source.get("index", 0)
        # Find matching result
        for result in search_results:
            if result.get("index") == idx:
                urls.append(result["link"])
                break
    
    return urls


# ============== STEP 3.5: Evidence Extraction ==============

def extract_evidence(question: str, source_index: int, source_url: str, content: str) -> Dict:
    """
    Extract key evidence/claims from crawled content
    
    Returns:
        Dict with evidence list and source summary
    """
    model = get_gemini_model()
    
    # Truncate content if too long
    max_content = 6000
    if len(content) > max_content:
        content = content[:max_content] + "\n...[truncated]"
    
    prompt = config.EVIDENCE_EXTRACTION_PROMPT.format(
        question=question,
        source_index=source_index,
        source_url=source_url,
        content=content
    )
    
    default_result = {
        "source_url": source_url,
        "source_quality": "MEDIUM",
        "evidence": [],
        "source_summary": "Không thể trích xuất bằng chứng",
        "limitations": "Lỗi xử lý"
    }
    
    response_text = safe_generate(model, prompt, max_tokens=2000, temperature=0.3)
    
    if response_text:
        result = safe_json_parse(response_text)
        if result and "evidence" in result:
            result["source_url"] = source_url
            return result
    
    return default_result


def format_evidence_set(evidence_list: List[Dict]) -> str:
    """Format all evidence for answer generation"""
    formatted = []
    
    for i, ev in enumerate(evidence_list, 1):
        source_url = ev.get("source_url", "Unknown")
        quality = ev.get("source_quality", "MEDIUM")
        summary = ev.get("source_summary", "")
        limitations = ev.get("limitations", "")
        
        formatted.append(f"=== Nguồn {i}: {source_url} ===")
        formatted.append(f"Chất lượng nguồn: {quality}")
        formatted.append(f"Tóm tắt: {summary}")
        
        if limitations:
            formatted.append(f"Hạn chế: {limitations}")
        
        formatted.append("\nBằng chứng trích xuất:")
        
        for j, evidence in enumerate(ev.get("evidence", []), 1):
            claim = evidence.get("claim", "")
            quote = evidence.get("quote", "")
            confidence = evidence.get("confidence", "MEDIUM")
            note = evidence.get("note", "")
            
            formatted.append(f"\n  [{i}.{j}] {claim}")
            formatted.append(f"      Trích dẫn: \"{quote[:200]}{'...' if len(quote) > 200 else ''}\"")
            formatted.append(f"      Độ tin cậy: {confidence}")
            if note:
                formatted.append(f"      Ghi chú: {note}")
        
        formatted.append("")
    
    return "\n".join(formatted)


# ============== STEP 4: Citation-aware Answer Generation ==============

def generate_answer_with_citations(question: str, intent: str, evidence_set: str) -> str:
    """
    Generate answer with proper citations and contradiction handling
    """
    model = get_gemini_model()
    
    prompt = config.ANSWER_GENERATION_PROMPT.format(
        question=question,
        intent=intent,
        evidence_set=evidence_set
    )
    
    response_text = safe_generate(model, prompt, max_tokens=config.MAX_TOKENS, temperature=0.5)
    
    if response_text:
        return response_text.strip()
    
    return "Xin lỗi, không thể tạo câu trả lời. Vui lòng thử lại."


# ============== Legacy Functions (for backward compatibility) ==============

def select_relevant_links(question: str, search_results: str, max_urls: int = None) -> List[int]:
    """
    Legacy: Use LLM to select the most relevant links from search results
    """
    max_urls = max_urls or config.MAX_URLS_TO_CRAWL
    model = get_gemini_model()
    
    prompt = config.LINK_SELECTION_PROMPT.format(
        max_urls=max_urls,
        question=question,
        search_results=search_results
    )
    
    response_text = safe_generate(model, prompt, max_tokens=100, temperature=0.3)
    
    if response_text:
        indices = parse_indices(response_text, max_urls)
        return indices
    
    # Fallback to first max_urls
    return list(range(1, max_urls + 1))


def parse_indices(response: str, max_count: int) -> List[int]:
    """Parse LLM response to extract valid indices"""
    numbers = re.findall(r'\d+', response)
    indices = []
    
    for num_str in numbers:
        try:
            num = int(num_str)
            if 1 <= num <= 10 and num not in indices:
                indices.append(num)
                if len(indices) >= max_count:
                    break
        except ValueError:
            continue
    
    return indices if indices else [1]


def generate_answer(question: str, web_content: str) -> str:
    """Legacy: Generate final answer"""
    model = get_gemini_model()
    
    prompt = f"""Bạn là một trợ lý AI thông minh, chuyên tổng hợp thông tin từ nhiều nguồn web.
Dựa trên nội dung đã crawl được từ các trang web, hãy trả lời câu hỏi của người dùng một cách chi tiết và chính xác.

Câu hỏi: {question}

Nội dung từ các nguồn web:
{web_content}

Hướng dẫn:
1. Tổng hợp thông tin từ tất cả các nguồn
2. Trả lời chi tiết, có cấu trúc rõ ràng
3. Nếu có thông tin mâu thuẫn, hãy chỉ ra
4. Trích dẫn nguồn khi cần thiết (Nguồn 1, Nguồn 2,...)
5. Nếu không tìm thấy thông tin phù hợp, hãy nói rõ

Trả lời:"""
    
    response_text = safe_generate(model, prompt, max_tokens=config.MAX_TOKENS, temperature=0.7)
    
    if response_text:
        return response_text.strip()
    
    return "Xin lỗi, không thể tạo câu trả lời. Vui lòng thử lại."


def estimate_tokens(text: str) -> int:
    """Estimate token count for a text"""
    return len(text) // 4
