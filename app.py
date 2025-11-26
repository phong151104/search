"""
Web Search Chatbot - Main Streamlit Application
A chatbot that searches the web and answers questions using AI
"""
import streamlit as st
import asyncio
from datetime import datetime
from typing import List, Dict

# Import custom modules
import config
from search_engine import search_web, format_search_results, get_urls_by_indices
from web_crawler import crawl_multiple_urls, format_crawled_content
from llm_processor import select_relevant_links, generate_answer


# Page configuration
st.set_page_config(
    page_title="Web Search Chatbot",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better UI - Dark Theme
st.markdown("""
<style>
    /* Main container */
    .main .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
        max-width: 100%;
    }
    
    /* Chat messages */
    .stChatMessage {
        background-color: transparent !important;
    }
    
    /* User message */
    [data-testid="stChatMessageContent"] {
        border-radius: 15px;
        padding: 10px 15px;
    }
    
    /* Title styling - Dark theme */
    .main-title {
        text-align: center;
        padding: 1rem 0;
        background: linear-gradient(90deg, #00d4ff 0%, #7b2ff7 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-size: 2.5rem;
        font-weight: bold;
        margin-bottom: 0.5rem;
    }
    
    .subtitle {
        text-align: center;
        color: #888;
        margin-bottom: 2rem;
    }
    
    /* Log entry styling - Dark theme */
    .log-entry {
        padding: 8px 12px;
        margin: 4px 0;
        border-radius: 8px;
        font-size: 0.85rem;
        border-left: 3px solid;
        color: #fff;
    }
    
    .log-info {
        background-color: #1a3a5c;
        border-left-color: #00d4ff;
    }
    
    .log-success {
        background-color: #1a3d1a;
        border-left-color: #4caf50;
    }
    
    .log-warning {
        background-color: #3d3a1a;
        border-left-color: #ff9800;
    }
    
    .log-error {
        background-color: #3d1a1a;
        border-left-color: #f44336;
    }
    
    .log-time {
        color: #aaa;
        font-size: 0.75rem;
    }
    
    /* Source box - Dark theme */
    .source-item {
        background: #1e2a3a;
        padding: 10px 15px;
        border-radius: 10px;
        margin: 5px 0;
        border: 1px solid #2d4a6a;
    }
    
    .source-item a {
        color: #00d4ff !important;
        text-decoration: none;
    }
    
    .source-item a:hover {
        color: #7b2ff7 !important;
    }
    
    /* API Status box - Dark theme */
    .api-status-ok {
        background: #1a3d1a;
        padding: 10px 15px;
        border-radius: 10px;
        margin-bottom: 15px;
        border: 1px solid #4caf50;
        color: #4caf50;
    }
    
    /* Status indicators */
    .status-dot {
        display: inline-block;
        width: 8px;
        height: 8px;
        border-radius: 50%;
        margin-right: 8px;
    }
    
    .status-active {
        background-color: #4caf50;
        box-shadow: 0 0 5px #4caf50;
    }
    
    .status-inactive {
        background-color: #f44336;
    }
    
    /* Empty log state */
    .empty-log {
        text-align: center;
        color: #666;
        padding: 30px 20px;
    }
    
    .empty-log p {
        margin: 5px 0;
    }
</style>
""", unsafe_allow_html=True)


def init_session_state():
    """Initialize session state variables"""
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "search_history" not in st.session_state:
        st.session_state.search_history = []
    if "logs" not in st.session_state:
        st.session_state.logs = []
    if "current_step" not in st.session_state:
        st.session_state.current_step = ""
    if "step_logs" not in st.session_state:
        # Organized logs by step
        st.session_state.step_logs = {
            "search": {"title": "🔍 Tìm kiếm", "status": "pending", "logs": []},
            "analyze": {"title": "🤖 Phân tích", "status": "pending", "logs": []},
            "crawl": {"title": "📄 Crawl", "status": "pending", "logs": []},
            "generate": {"title": "💡 Tạo câu trả lời", "status": "pending", "logs": []}
        }


def add_log(message: str, level: str = "info", step: str = None):
    """Add a log entry with timestamp to a specific step"""
    timestamp = datetime.now().strftime("%H:%M:%S")
    log_entry = {
        "time": timestamp,
        "message": message,
        "level": level
    }
    
    # Add to general logs
    st.session_state.logs.append(log_entry)
    
    # Add to step-specific logs if step is provided
    if step and step in st.session_state.step_logs:
        st.session_state.step_logs[step]["logs"].append(log_entry)


def update_step_status(step: str, status: str):
    """Update the status of a step: pending, running, success, error"""
    if step in st.session_state.step_logs:
        st.session_state.step_logs[step]["status"] = status


def clear_logs():
    """Clear all logs"""
    st.session_state.logs = []
    st.session_state.step_logs = {
        "search": {"title": "🔍 Tìm kiếm", "status": "pending", "logs": []},
        "analyze": {"title": "🤖 Phân tích", "status": "pending", "logs": []},
        "crawl": {"title": "📄 Crawl", "status": "pending", "logs": []},
        "generate": {"title": "💡 Tạo câu trả lời", "status": "pending", "logs": []}
    }


def check_api_keys() -> tuple[bool, str]:
    """Check if required API keys are configured"""
    missing = []
    if not config.SERPAPI_KEY:
        missing.append("SERPAPI_KEY")
    if not config.GEMINI_API_KEY:
        missing.append("GEMINI_API_KEY")
    
    if missing:
        return False, f"Thiếu API keys: {', '.join(missing)}"
    return True, ""


async def process_question(question: str, log_container) -> Dict:
    """
    Process a user question through the search-crawl-answer pipeline
    """
    result = {
        "answer": "",
        "sources": [],
        "search_results": [],
        "selected_indices": [],
        "crawled_content": []
    }
    
    # Clear previous logs
    clear_logs()
    
    # Step 1: Search the web
    update_step_status("search", "running")
    add_log(f"📝 Câu hỏi: {question[:80]}...", "info", "search")
    add_log("🔍 Bắt đầu tìm kiếm trên Google...", "info", "search")
    
    with st.status("🔍 Đang tìm kiếm...", expanded=False) as status:
        search_results = search_web(question)
        
        if not search_results:
            add_log("❌ Không tìm thấy kết quả nào", "error", "search")
            update_step_status("search", "error")
            status.update(label="❌ Không tìm thấy kết quả", state="error")
            result["answer"] = "Xin lỗi, không tìm thấy kết quả nào cho câu hỏi của bạn."
            return result
        
        result["search_results"] = search_results
        add_log(f"✅ Tìm thấy {len(search_results)} kết quả từ Google", "success", "search")
        
        # Log each search result
        for i, r in enumerate(search_results, 1):
            add_log(f"{i}. {r['title'][:50]}...", "info", "search")
        
        update_step_status("search", "success")
        status.update(label=f"✅ Tìm thấy {len(search_results)} kết quả", state="complete")
    
    # Step 2: Use LLM to select relevant links
    update_step_status("analyze", "running")
    add_log("🤖 Đang phân tích kết quả với Gemini...", "info", "analyze")
    
    with st.status("🤖 Đang phân tích...", expanded=False) as status:
        formatted_results = format_search_results(search_results)
        add_log(f"📊 Gửi {len(search_results)} kết quả cho LLM", "info", "analyze")
        
        selected_indices = select_relevant_links(question, formatted_results)
        result["selected_indices"] = selected_indices
        
        selected_urls = get_urls_by_indices(search_results, selected_indices)
        result["sources"] = selected_urls
        
        add_log(f"✅ Đã chọn {len(selected_urls)} nguồn phù hợp", "success", "analyze")
        for i, url in enumerate(selected_urls, 1):
            display_url = url[:60] + "..." if len(url) > 60 else url
            add_log(f"🔗 {i}. {display_url}", "info", "analyze")
        
        update_step_status("analyze", "success")
        status.update(label=f"✅ Đã chọn {len(selected_urls)} nguồn", state="complete")
    
    # Step 3: Crawl selected URLs
    update_step_status("crawl", "running")
    add_log("📄 Bắt đầu crawl nội dung...", "info", "crawl")
    
    with st.status("📄 Đang crawl...", expanded=False) as status:
        for i, url in enumerate(selected_urls, 1):
            add_log(f"⏳ Crawl trang {i}/{len(selected_urls)}...", "warning", "crawl")
        
        crawl_results = await crawl_multiple_urls(selected_urls)
        result["crawled_content"] = crawl_results
        
        successful = sum(1 for r in crawl_results if r["success"])
        failed = len(crawl_results) - successful
        
        for i, r in enumerate(crawl_results, 1):
            if r["success"]:
                content_len = len(r["content"])
                add_log(f"✅ Trang {i}: {content_len:,} ký tự", "success", "crawl")
            else:
                add_log(f"❌ Trang {i}: Thất bại", "error", "crawl")
        
        add_log(f"📊 Kết quả: {successful}/{len(selected_urls)} trang thành công", "success" if failed == 0 else "warning", "crawl")
        update_step_status("crawl", "success" if failed == 0 else "warning")
        status.update(label=f"✅ Crawl {successful}/{len(selected_urls)} trang", state="complete")
    
    # Step 4: Generate answer using LLM
    update_step_status("generate", "running")
    add_log("💡 Đang tạo câu trả lời...", "info", "generate")
    
    with st.status("💡 Đang tạo câu trả lời...", expanded=False) as status:
        web_content = format_crawled_content(crawl_results)
        total_content_len = len(web_content)
        add_log(f"📊 Tổng hợp {total_content_len:,} ký tự nội dung", "info", "generate")
        add_log(f"🤖 Gửi đến {config.GEMINI_MODEL}...", "info", "generate")
        
        answer = generate_answer(question, web_content)
        result["answer"] = answer
        
        add_log(f"✅ Câu trả lời: {len(answer):,} ký tự", "success", "generate")
        add_log("🎉 Hoàn tất!", "success", "generate")
        update_step_status("generate", "success")
        status.update(label="✅ Hoàn tất!", state="complete")
    
    return result


def update_log_display(container):
    """Update the log display - now handled by render_step_logs"""
    pass  # Logs are now rendered via expanders in the main UI


def render_step_logs(log_col):
    """Render logs organized by steps with expandable sections"""
    with log_col:
        st.markdown("### 📋 Activity Log")
        st.markdown('<div style="font-size: 0.8rem; color: #888; margin-bottom: 10px;">Click vào từng bước để xem chi tiết</div>', unsafe_allow_html=True)
        st.markdown("---")
        
        # Check if there are any logs
        has_logs = any(len(step_data["logs"]) > 0 for step_data in st.session_state.step_logs.values())
        
        if not has_logs:
            st.markdown("""
                <div class="empty-log">
                    <p style="font-size: 1.5rem;">📭</p>
                    <p><strong>Chưa có log</strong></p>
                    <p style="font-size: 0.85rem; color: #888;">Đặt câu hỏi để bắt đầu</p>
                </div>
            """, unsafe_allow_html=True)
        else:
            # Render each step as an expander
            for step_key, step_data in st.session_state.step_logs.items():
                if len(step_data["logs"]) == 0:
                    continue
                    
                # Determine status icon
                status = step_data["status"]
                if status == "success":
                    status_icon = "✅"
                elif status == "error":
                    status_icon = "❌"
                elif status == "warning":
                    status_icon = "⚠️"
                elif status == "running":
                    status_icon = "🔄"
                else:
                    status_icon = "⏳"
                
                # Create expander for each step
                step_title = f"{status_icon} {step_data['title']} ({len(step_data['logs'])})"
                
                with st.expander(step_title, expanded=(status == "running")):
                    for log in step_data["logs"]:
                        level_class = f"log-{log['level']}"
                        st.markdown(f"""
                            <div class="log-entry {level_class}">
                                <span class="log-time">[{log['time']}]</span> {log['message']}
                            </div>
                        """, unsafe_allow_html=True)


def display_sources(sources: List[str]):
    """Display source URLs in a nice format"""
    if sources:
        with st.expander("📚 Nguồn tham khảo", expanded=False):
            for i, url in enumerate(sources, 1):
                st.markdown(f"""
                    <div class="source-item">
                        <strong>{i}.</strong> <a href="{url}" target="_blank">{url}</a>
                    </div>
                """, unsafe_allow_html=True)


def left_sidebar():
    """Render left sidebar with settings"""
    with st.sidebar:
        st.markdown("## ⚙️ Cài đặt")
        
        # API Key status
        keys_ok, error_msg = check_api_keys()
        
        if keys_ok:
            st.markdown("""
                <div class="api-status-ok">
                    ✅ <strong>API Keys:</strong> Đã cấu hình
                </div>
            """, unsafe_allow_html=True)
        else:
            st.error(f"❌ {error_msg}")
        
        st.markdown("---")
        
        # Search settings
        st.markdown("### 🎛️ Cấu hình")
        
        max_results = st.slider(
            "Số kết quả tìm kiếm",
            min_value=5,
            max_value=20,
            value=config.MAX_SEARCH_RESULTS,
            help="Số lượng kết quả tối đa từ Google"
        )
        config.MAX_SEARCH_RESULTS = max_results
        
        max_crawl = st.slider(
            "Số trang crawl",
            min_value=1,
            max_value=5,
            value=config.MAX_URLS_TO_CRAWL,
            help="Số trang web để crawl nội dung"
        )
        config.MAX_URLS_TO_CRAWL = max_crawl
        
        st.markdown("---")
        
        # Model selection
        st.markdown("### 🤖 Model")
        model = st.selectbox(
            "Chọn Gemini model",
            options=["gemini-2.5-flash", "gemini-2.5-pro"],
            index=0,
            label_visibility="collapsed"
        )
        config.GEMINI_MODEL = model
        
        st.markdown("---")
        
        # Clear buttons - Fixed layout
        if st.button("🗑️ Xóa chat", use_container_width=True):
            st.session_state.messages = []
            st.session_state.search_history = []
            st.rerun()
        
        if st.button("📋 Xóa log", use_container_width=True):
            clear_logs()
            st.rerun()
        
        st.markdown("---")
        
        # Info
        with st.expander("ℹ️ Hướng dẫn"):
            st.markdown("""
            **Quy trình hoạt động:**
            1. 🔍 Tìm kiếm Google (SerpAPI)
            2. 🤖 AI chọn nguồn phù hợp
            3. 📄 Crawl nội dung (Crawl4AI)
            4. 💡 AI tổng hợp trả lời
            
            **Lưu ý:**
            - Xem log bên phải để theo dõi tiến trình
            - Có thể điều chỉnh số kết quả/crawl
            """)


def main():
    """Main application function"""
    init_session_state()
    
    # Create 3-column layout: left sidebar (settings), main content, right sidebar (logs)
    left_sidebar()
    
    # Main content area with right log panel
    main_col, log_col = st.columns([3, 1])
    
    with main_col:
        # Title
        st.markdown('<h1 class="main-title">🔍 Web Search Chatbot</h1>', unsafe_allow_html=True)
        st.markdown('<p class="subtitle">Đặt câu hỏi và tôi sẽ tìm kiếm web để trả lời cho bạn!</p>', unsafe_allow_html=True)
        
        # Check API keys
        keys_ok, error_msg = check_api_keys()
        if not keys_ok:
            st.warning(f"⚠️ {error_msg}")
            st.info("""
            **Hướng dẫn cấu hình:**
            1. Tạo file `.env` từ `.env.example`
            2. Điền SERPAPI_KEY từ [serpapi.com](https://serpapi.com)
            3. Điền GEMINI_API_KEY từ [aistudio.google.com](https://aistudio.google.com)
            """)
        
        # Chat container
        chat_container = st.container()
        
        with chat_container:
            # Display chat history
            for message in st.session_state.messages:
                with st.chat_message(message["role"]):
                    st.markdown(message["content"])
                    if message["role"] == "assistant" and "sources" in message:
                        display_sources(message["sources"])
    
    # Right sidebar for logs - using step-based expanders
    render_step_logs(log_col)
    
    # Chat input at the bottom
    if prompt := st.chat_input("💬 Nhập câu hỏi của bạn...", disabled=not keys_ok):
        # Add user message
        st.session_state.messages.append({"role": "user", "content": prompt})
        
        with main_col:
            with st.chat_message("user"):
                st.markdown(prompt)
            
            # Process and generate response
            with st.chat_message("assistant"):
                try:
                    # Run async function
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)
                    result = loop.run_until_complete(process_question(prompt, None))
                    loop.close()
                    
                    # Display answer
                    st.markdown(result["answer"])
                    display_sources(result["sources"])
                    
                    # Save to history
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": result["answer"],
                        "sources": result["sources"]
                    })
                    
                    # Rerun to update logs display
                    st.rerun()
                    
                except Exception as e:
                    error_msg = f"❌ Đã xảy ra lỗi: {str(e)}"
                    st.error(error_msg)
                    add_log(f"❌ Lỗi: {str(e)}", "error", "generate")
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": error_msg,
                        "sources": []
                    })


if __name__ == "__main__":
    main()
