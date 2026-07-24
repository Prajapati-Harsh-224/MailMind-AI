import base64
import re
from datetime import datetime, timezone
from email.utils import parseaddr, parsedate_to_datetime
from typing import Optional

from bs4 import BeautifulSoup


# ── Date helpers ──────────────────────────────────────────────────────────────

def format_email_date(raw_date: str) -> str:
 
    if not raw_date:
        return "Unknown date"
    try:
        dt = parsedate_to_datetime(raw_date)
        # Convert to UTC for consistency across time zones
        dt_utc = dt.astimezone(timezone.utc)
        return dt_utc.strftime("%-d %b %Y, %-I:%M %p UTC")
    except Exception:
        # Fallback: return the raw string so the user sees something
        return raw_date.strip()


def format_relative_date(raw_date: str) -> str:
    
    if not raw_date:
        return "—"
    try:
        dt = parsedate_to_datetime(raw_date)
        now = datetime.now(timezone.utc)
        dt_utc = dt.astimezone(timezone.utc)
        delta = now - dt_utc

        if delta.total_seconds() < 3600:
            mins = int(delta.total_seconds() / 60)
            return f"{mins}m ago" if mins > 1 else "Just now"
        elif delta.total_seconds() < 86400:
            hours = int(delta.total_seconds() / 3600)
            return f"{hours}h ago"
        elif delta.days == 1:
            return "Yesterday"
        elif delta.days < 7:
            return dt_utc.strftime("%A")          # e.g. "Monday"
        elif dt_utc.year == now.year:
            return dt_utc.strftime("%b %-d")      # e.g. "Jul 21"
        else:
            return dt_utc.strftime("%b %-d, %Y")  # e.g. "Jul 21, 2025"
    except Exception:
        return raw_date.strip()


# ── Sender helpers ────────────────────────────────────────────────────────────

def extract_sender_name(raw_from: str) -> str:
   
    if not raw_from:
        return "Unknown Sender"
    name, address = parseaddr(raw_from)
    return name.strip() if name.strip() else address.strip()


def extract_sender_email(raw_from: str) -> str:
  
    if not raw_from:
        return ""
    _, address = parseaddr(raw_from)
    return address.strip()


# ── Body helpers ──────────────────────────────────────────────────────────────

def html_to_plain_text(html: str) -> str:

    if not html:
        return ""

    soup = BeautifulSoup(html, "html.parser")

    # Remove non-content tags
    for tag in soup(["style", "script", "head", "meta", "link"]):
        tag.decompose()

    # Insert newlines before block-level elements so text doesn't run together
    for tag in soup.find_all(["br", "p", "div", "li", "tr", "h1", "h2", "h3",
                               "h4", "h5", "h6", "blockquote"]):
        tag.insert_before("\n")

    text = soup.get_text(separator=" ")

    # Collapse excessive whitespace
    text = re.sub(r"[ \t]+", " ", text)          # multiple spaces → one space
    text = re.sub(r"\n{3,}", "\n\n", text)        # 3+ newlines → 2 newlines
    return text.strip()


def decode_base64_body(data: str) -> str:
   
    if not data:
        return ""
    try:
        # Restore padding: base64 strings must be a multiple of 4 chars
        padded = data + "=" * (4 - len(data) % 4)
        decoded_bytes = base64.urlsafe_b64decode(padded)
        try:
            return decoded_bytes.decode("utf-8")
        except UnicodeDecodeError:
            return decoded_bytes.decode("latin-1", errors="replace")
    except Exception:
        return ""


def extract_plain_text_from_payload(payload: dict) -> str:

    mime_type: str = payload.get("mimeType", "")

    # ── Leaf node: direct body ────────────────────────────────────────────────
    if mime_type == "text/plain":
        data = payload.get("body", {}).get("data", "")
        return decode_base64_body(data)

    if mime_type == "text/html":
        data = payload.get("body", {}).get("data", "")
        html = decode_base64_body(data)
        return html_to_plain_text(html)

    # ── Multipart node: recurse into parts ───────────────────────────────────
    parts: list[dict] = payload.get("parts", [])
    plain_text_result: Optional[str] = None
    html_fallback: Optional[str] = None

    for part in parts:
        part_mime = part.get("mimeType", "")

        if part_mime == "text/plain":
            data = part.get("body", {}).get("data", "")
            plain_text_result = decode_base64_body(data)
            break  # text/plain is highest priority — stop looking

        elif part_mime == "text/html":
            data = part.get("body", {}).get("data", "")
            html = decode_base64_body(data)
            html_fallback = html_to_plain_text(html)

        elif "multipart" in part_mime:
            # Recurse into nested multipart structures
            nested = extract_plain_text_from_payload(part)
            if nested and not plain_text_result:
                plain_text_result = nested

    return plain_text_result or html_fallback or ""


# ── UI helpers ────────────────────────────────────────────────────────────────

def inject_custom_css() -> str:
    
    return """
<style>
/* ── Google Font Import ──────────────────────────────────────────── */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

/* ── Global resets ───────────────────────────────────────────────── */
html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
}

/* ── Hide Streamlit chrome ───────────────────────────────────────── */
#MainMenu { visibility: hidden; }
footer    { visibility: hidden; }

/* ── App background ──────────────────────────────────────────────── */
.stApp {
    background-color: #0D1117;
}

/* ── Sidebar ─────────────────────────────────────────────────────── */
[data-testid="stSidebar"] {
    background-color: #0D1117 !important;
    border-right: 1px solid #21262D;
}
[data-testid="stSidebar"] .stButton > button {
    width: 100%;
    text-align: left;
    border-radius: 8px;
    border: 1px solid #21262D;
    background: #161B22;
    color: #E6EDF3;
    padding: 8px 14px;
    font-size: 0.85rem;
    transition: all 0.2s ease;
}
[data-testid="stSidebar"] .stButton > button:hover {
    background: #21262D;
    border-color: #4F8EF7;
    color: #4F8EF7;
}

/* ── Primary action buttons ──────────────────────────────────────── */
.stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #4F8EF7 0%, #7C3AED 100%);
    color: #ffffff;
    border: none;
    border-radius: 8px;
    font-weight: 600;
    padding: 10px 20px;
    transition: all 0.25s ease;
    box-shadow: 0 2px 12px rgba(79, 142, 247, 0.3);
}
.stButton > button[kind="primary"]:hover {
    transform: translateY(-1px);
    box-shadow: 0 4px 20px rgba(79, 142, 247, 0.5);
}

/* ── Secondary buttons ───────────────────────────────────────────── */
.stButton > button[kind="secondary"] {
    background: transparent;
    color: #4F8EF7;
    border: 1px solid #4F8EF7;
    border-radius: 8px;
    font-weight: 500;
    transition: all 0.2s ease;
}
.stButton > button[kind="secondary"]:hover {
    background: rgba(79, 142, 247, 0.1);
}

/* ── Email card (custom HTML cards) ─────────────────────────────── */
.email-card {
    background: #161B22;
    border: 1px solid #21262D;
    border-radius: 10px;
    padding: 14px 18px;
    margin-bottom: 8px;
    cursor: pointer;
    transition: all 0.2s ease;
}
.email-card:hover {
    background: #1C2128;
    border-color: #4F8EF7;
    transform: translateX(2px);
    box-shadow: 0 2px 16px rgba(79, 142, 247, 0.15);
}
.email-card.selected {
    background: #1C2A3A;
    border-color: #4F8EF7;
    box-shadow: 0 0 0 1px #4F8EF7;
}
.email-card-subject {
    font-size: 0.88rem;
    font-weight: 600;
    color: #E6EDF3;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}
.email-card-meta {
    font-size: 0.78rem;
    color: #8B949E;
    margin-top: 4px;
    display: flex;
    justify-content: space-between;
    align-items: center;
}

/* ── Viewer panel ────────────────────────────────────────────────── */
.viewer-header {
    background: #161B22;
    border: 1px solid #21262D;
    border-radius: 10px;
    padding: 20px 24px;
    margin-bottom: 16px;
}
.viewer-subject {
    font-size: 1.2rem;
    font-weight: 700;
    color: #E6EDF3;
    margin-bottom: 10px;
    line-height: 1.4;
}
.viewer-meta-row {
    display: flex;
    align-items: center;
    gap: 10px;
    font-size: 0.83rem;
    color: #8B949E;
    margin-bottom: 4px;
}
.viewer-meta-row strong {
    color: #C9D1D9;
}
.viewer-body {
    background: #161B22;
    border: 1px solid #21262D;
    border-radius: 10px;
    padding: 20px 24px;
    font-size: 0.9rem;
    color: #C9D1D9;
    line-height: 1.7;
    white-space: pre-wrap;
    word-wrap: break-word;
    max-height: 380px;
    overflow-y: auto;
    margin-bottom: 16px;
}

/* ── Reply panel ─────────────────────────────────────────────────── */
.reply-panel {
    background: #161B22;
    border: 1px solid #21262D;
    border-radius: 10px;
    padding: 20px 24px;
}
.reply-panel-title {
    font-size: 0.95rem;
    font-weight: 600;
    color: #E6EDF3;
    margin-bottom: 14px;
    display: flex;
    align-items: center;
    gap: 8px;
}

/* ── Success / error banners ─────────────────────────────────────── */
.stSuccess {
    background: rgba(35, 134, 54, 0.15) !important;
    border-left: 3px solid #238636 !important;
    border-radius: 8px !important;
}
.stError {
    background: rgba(248, 81, 73, 0.15) !important;
    border-left: 3px solid #F85149 !important;
    border-radius: 8px !important;
}

/* ── Selectbox / dropdown ────────────────────────────────────────── */
.stSelectbox > div > div {
    background: #161B22 !important;
    border-color: #30363D !important;
    border-radius: 8px !important;
    color: #E6EDF3 !important;
}

/* ── Text area ───────────────────────────────────────────────────── */
.stTextArea textarea {
    background: #0D1117 !important;
    border-color: #30363D !important;
    border-radius: 8px !important;
    color: #E6EDF3 !important;
    font-family: 'Inter', sans-serif !important;
    font-size: 0.88rem !important;
    line-height: 1.6 !important;
    resize: vertical !important;
}
.stTextArea textarea:focus {
    border-color: #4F8EF7 !important;
    box-shadow: 0 0 0 2px rgba(79, 142, 247, 0.2) !important;
}

/* ── Spinner ─────────────────────────────────────────────────────── */
.stSpinner > div {
    border-top-color: #4F8EF7 !important;
}

/* ── Dividers ────────────────────────────────────────────────────── */
hr {
    border-color: #21262D !important;
    margin: 16px 0 !important;
}

/* ── AgGrid dark theme override ──────────────────────────────────── */
.ag-theme-alpine-dark {
    --ag-background-color: #161B22;
    --ag-odd-row-background-color: #1C2128;
    --ag-header-background-color: #0D1117;
    --ag-border-color: #21262D;
    --ag-row-hover-color: #1C2A3A;
    --ag-selected-row-background-color: #1C2A3A;
    --ag-font-family: 'Inter', sans-serif;
    --ag-font-size: 13px;
}

/* ── Login page hero ─────────────────────────────────────────────── */
.login-hero {
    text-align: center;
    padding: 60px 20px 40px;
}
.login-hero h1 {
    font-size: 2.4rem;
    font-weight: 700;
    background: linear-gradient(135deg, #4F8EF7 0%, #7C3AED 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    margin-bottom: 10px;
}
.login-hero p {
    font-size: 1.05rem;
    color: #8B949E;
    max-width: 480px;
    margin: 0 auto 32px;
    line-height: 1.6;
}
.feature-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 16px;
    max-width: 700px;
    margin: 0 auto 40px;
}
.feature-card {
    background: #161B22;
    border: 1px solid #21262D;
    border-radius: 12px;
    padding: 20px 16px;
    text-align: center;
}
.feature-card .icon {
    font-size: 1.8rem;
    margin-bottom: 8px;
}
.feature-card .label {
    font-size: 0.82rem;
    color: #8B949E;
    font-weight: 500;
}

/* ── Empty state ─────────────────────────────────────────────────── */
.empty-state {
    text-align: center;
    padding: 60px 20px;
    color: #8B949E;
}
.empty-state .icon {
    font-size: 3rem;
    margin-bottom: 16px;
    opacity: 0.5;
}
.empty-state p {
    font-size: 0.95rem;
}

/* ── Scrollbar styling ───────────────────────────────────────────── */
::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: #0D1117; }
::-webkit-scrollbar-thumb { background: #30363D; border-radius: 3px; }
::-webkit-scrollbar-thumb:hover { background: #4F8EF7; }
</style>
"""
