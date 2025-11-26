"""
Configuration settings for the Web Search Chatbot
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
MAX_URLS_TO_CRAWL = 3    # Maximum URLs to crawl for content
SEARCH_LANGUAGE = "vi"   # Default search language

# Crawl Settings
MAX_CONTENT_LENGTH = 8000  # Maximum characters per crawled page
CRAWL_TIMEOUT = 30         # Timeout in seconds

# LLM Prompts
LINK_SELECTION_PROMPT = """Bạn là một trợ lý AI chuyên phân tích kết quả tìm kiếm web.
Dựa trên câu hỏi của người dùng và danh sách kết quả tìm kiếm, hãy chọn tối đa {max_urls} URL phù hợp nhất để lấy thông tin.

Câu hỏi: {question}

Kết quả tìm kiếm:
{search_results}

Hãy trả về danh sách các số thứ tự (bắt đầu từ 1) của các URL được chọn, cách nhau bởi dấu phẩy.
Ví dụ: 1, 3, 5

Chỉ chọn các URL có nội dung liên quan trực tiếp đến câu hỏi.
Trả lời ngắn gọn chỉ với các số thứ tự:"""

ANSWER_GENERATION_PROMPT = """Bạn là một trợ lý AI thông minh, chuyên tổng hợp thông tin từ nhiều nguồn web.
Dựa trên nội dung đã crawl được từ các trang web, hãy trả lời câu hỏi của người dùng một cách chi tiết và chính xác.

Câu hỏi: {question}

Nội dung từ các nguồn web:
{web_content}

Hướng dẫn:
1. Tổng hợp thông tin từ tất cả các nguồn
2. Trả lời chi tiết, có cấu trúc rõ ràng
3. Nếu có thông tin mâu thuẫn, hãy chỉ ra
4. Trích dẫn nguồn khi cần thiết
5. Nếu không tìm thấy thông tin phù hợp, hãy nói rõ

Trả lời:"""
