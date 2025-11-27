"""
Configuration settings for the Web Search Chatbot
Enhanced version with advanced prompts
"""
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# API Keys
SERPAPI_KEY = os.getenv("SERPAPI_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

# Gemini Settings
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
MAX_TOKENS = 8192

# Search Settings
MAX_SEARCH_RESULTS = 10  # Number of results from SerpAPI
MAX_URLS_TO_CRAWL = 5    # Maximum URLs to crawl for content
SEARCH_LANGUAGE = "vi"   # Default search language
MAX_LINKS_PER_DOMAIN = 2 # Diversity constraint

# Crawl Settings
MAX_CONTENT_LENGTH = 8000  # Maximum characters per crawled page
CRAWL_TIMEOUT = 30         # Timeout in seconds
MIN_CONTENT_LENGTH = 200   # Minimum content to be considered valid

# Quality domains (prioritize these)
TRUSTED_DOMAINS = [
    "gov.vn", "edu.vn", "wikipedia.org", "baochinhphu.vn",
    "vnexpress.net", "tuoitre.vn", "thanhnien.vn", "nhandan.vn",
    "docs.python.org", "developer.mozilla.org", "stackoverflow.com"
]

# Low quality domains to deprioritize
LOW_QUALITY_DOMAINS = [
    "pinterest.com", "quora.com", "facebook.com", "twitter.com",
    "tiktok.com", "instagram.com"
]

# ============== PROMPTS ==============

# STEP 0: Intent Classification + Query Rewriting (simplified for better compatibility)
INTENT_QUERY_PROMPT = """Phân tích câu hỏi và tối ưu truy vấn tìm kiếm.

Câu hỏi: {question}

Phân loại:
- intent: DEFINITION (giải thích), HOWTO (hướng dẫn), FACTUAL (tra cứu), NEWS (tin tức), COMPARISON (so sánh)
- freshness: EVERGREEN (kiến thức chung), RECENT (gần đây), REALTIME (mới nhất)

Trả về JSON:
{{"intent": "...", "freshness": "...", "primary_query": "truy vấn tìm kiếm tối ưu", "alternative_queries": ["query2"], "reasoning": "lý do"}}"""

# STEP 2: Source Scoring (simplified)
SOURCE_SCORING_PROMPT = """Chọn {max_urls} nguồn tốt nhất để trả lời câu hỏi.

Câu hỏi: {question}
Loại: {intent} | {freshness}

Kết quả tìm kiếm:
{search_results}

Chọn tối đa {max_per_domain} nguồn/domain. Ưu tiên nguồn uy tín (.gov, .edu, official).

Trả về JSON:
{{"selected_sources": [{{"index": 1, "score": 8, "reason": "lý do"}}], "rejected_sources": []}}"""

# STEP 3.5: Evidence Extraction (simplified)
EVIDENCE_EXTRACTION_PROMPT = """Trích xuất thông tin quan trọng từ nội dung để trả lời câu hỏi.

Câu hỏi: {question}
Nguồn {source_index}: {source_url}

Nội dung:
{content}

Trả về JSON với 3-5 điểm chính:
{{"source_url": "{source_url}", "source_quality": "HIGH/MEDIUM/LOW", "evidence": [{{"claim": "thông tin chính", "quote": "trích dẫn gốc"}}], "source_summary": "tóm tắt ngắn"}}"""

# STEP 4: Citation-aware Answer Generation (simplified)
ANSWER_GENERATION_PROMPT = """Trả lời câu hỏi dựa trên thông tin từ các nguồn. Trích dẫn [Nguồn X] khi sử dụng thông tin.

Câu hỏi: {question}
Loại câu hỏi: {intent}

Thông tin từ các nguồn:
{evidence_set}

Cấu trúc trả lời:
## Kết luận
[Tóm tắt ngắn]

## Chi tiết
[Thông tin với trích dẫn nguồn]

## Lưu ý
[Điểm chưa rõ hoặc mâu thuẫn nếu có]

Trả lời:"""

# Legacy prompt (kept for backward compatibility)
LINK_SELECTION_PROMPT = """Bạn là một trợ lý AI chuyên phân tích kết quả tìm kiếm web.
Dựa trên câu hỏi của người dùng và danh sách kết quả tìm kiếm, hãy chọn tối đa {max_urls} URL phù hợp nhất để lấy thông tin.

Câu hỏi: {question}

Kết quả tìm kiếm:
{search_results}

Hãy trả về danh sách các số thứ tự (bắt đầu từ 1) của các URL được chọn, cách nhau bởi dấu phẩy.
Ví dụ: 1, 3, 5

Chỉ chọn các URL có nội dung liên quan trực tiếp đến câu hỏi.
Trả lời ngắn gọn chỉ với các số thứ tự:"""
