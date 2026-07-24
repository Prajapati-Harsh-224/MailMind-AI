import os
import urllib.parse

import pandas as pd
import streamlit as st
from st_aggrid import AgGrid, GridOptionsBuilder, DataReturnMode

from services.auth import (
    exchange_code,
    get_auth_url,
    get_credentials,
    get_user_info,
    is_authenticated,
    logout,
)
from services.gmail_service import (
    fetch_email_detail,
    fetch_inbox,
    send_reply,
)
from services.ai_service import generate_reply, get_model_info
from utils.helpers import inject_custom_css
from utils.prompts import REPLY_STYLES

# ── Page configuration (must be first Streamlit call) ────────────────────────
st.set_page_config(
    page_title="MailMind AI — Intelligent Email Assistant",
    page_icon="📧",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={
        "Get Help": "https://github.com/yourusername/mailmind-ai",
        "Report a bug": "https://github.com/yourusername/mailmind-ai/issues",
        "About": "MailMind AI — Powered by Groq LLaMA 3.3 · Built with Streamlit",
    },
)

# Inject custom CSS globally
st.markdown(inject_custom_css(), unsafe_allow_html=True)


# ── Session state initialisation ──────────────────────────────────────────────

def _init_session_state() -> None:
    """Initialise all session state keys with safe defaults on first run."""
    defaults = {
        "credentials": None,
        "user_info": {},
        "emails": [],
        "selected_email": None,
        "generated_reply": "",
        "reply_style": "Professional",
        "sending": False,
        "emails_loaded": False,
        "oauth_state": None,
        "oauth_code_verifier": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


_init_session_state()


# ── OAuth callback handler ────────────────────────────────────────────────────

def _handle_oauth_callback() -> None:
    
    params = st.query_params
    code = params.get("code", None)

    if code and not is_authenticated():
        with st.spinner("Completing sign-in with Google…"):
            try:
                exchange_code(authorization_code=code)
                # Clear query params so the code isn't replayed on refresh
                st.query_params.clear()
                st.rerun()
            except Exception as e:
                st.error(f"Sign-in failed: {str(e)}")
                st.query_params.clear()


_handle_oauth_callback()


# ── Login page ────────────────────────────────────────────────────────────────

def render_login_page() -> None:
   
    st.markdown("""
    <div class="login-hero">
        <div style="font-size:3.5rem; margin-bottom:16px;">📧</div>
        <h1>MailMind AI</h1>
        <p>AI-powered Gmail assistant. Read emails, generate intelligent
        replies with Groq LLaMA, and send — all in one place.</p>
    </div>
    """, unsafe_allow_html=True)

    

    # Center the sign-in button
    col1, col2, col3 = st.columns([1.5, 1, 1.5])
    with col2:
        if st.button(" Sign in with Google", type="primary", use_container_width=True):
            try:
                auth_url = get_auth_url()
                st.markdown(
                    f'<meta http-equiv="refresh" content="0; url={auth_url}">',
                    unsafe_allow_html=True,
                )
                st.markdown(
                    f"**Redirecting to Google…** "
                    f"[Click here if not redirected automatically]({auth_url})",
                    unsafe_allow_html=True,
                )
            except EnvironmentError as e:
                st.error(str(e))
                st.info(
                    " Make sure GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET "
                    "are set in your .env file."
                )

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown(
        "<p style='text-align:center; color:#8B949E; font-size:0.8rem;'>"
        
        ,
        unsafe_allow_html=True,
    )


# ── Sidebar ───────────────────────────────────────────────────────────────────

def render_sidebar(credentials) -> None:
    
    with st.sidebar:
        
        st.markdown(
            "<h2 style='margin:0; font-size:1.15rem; font-weight:700;"
            "color:#E6EDF3;'>MailMind AI</h2>"
            "<p style='margin:0; font-size:0.75rem; color:#8B949E;'>"
            "AI-Driven Email Assistant</p>",
            unsafe_allow_html=True,
        )
        st.markdown("---")

        # User profile
        user_info = st.session_state.get("user_info", {})
        if not user_info:
            user_info = get_user_info(credentials)
            st.session_state["user_info"] = user_info

        if user_info.get("picture"):
            col_pic, col_name = st.columns([1, 3])
            with col_pic:
                st.markdown(
                    f'<img src="{user_info["picture"]}" '
                    f'style="width:36px;height:36px;border-radius:50%;">',
                    unsafe_allow_html=True,
                )
            with col_name:
                st.markdown(
                    f"<p style='margin:0;font-size:0.82rem;font-weight:600;"
                    f"color:#E6EDF3;'>{user_info.get('name','')}</p>"
                    f"<p style='margin:0;font-size:0.72rem;color:#8B949E;'>"
                    f"{user_info.get('email','')}</p>",
                    unsafe_allow_html=True,
                )
        else:
            st.markdown(
                f"**{user_info.get('name', 'User')}**  \n"
                f"<span style='color:#8B949E;font-size:0.8rem;'>"
                f"{user_info.get('email','')}</span>",
                unsafe_allow_html=True,
            )

        st.markdown("---")

        

        # Refresh inbox button
        if st.button("Refresh Inbox", use_container_width=True):
            st.session_state["emails"] = []
            st.session_state["emails_loaded"] = False
            st.session_state["selected_email"] = None
            st.session_state["generated_reply"] = ""
            st.rerun()

        # Logout button
        if st.button("Sign Out", use_container_width=True):
            logout()
            st.rerun()


# ── Inbox panel (AgGrid) ──────────────────────────────────────────────────────

def render_inbox(credentials) -> None:
 
    st.markdown(
        "<h3 style='font-size:1rem;font-weight:600;color:#E6EDF3;"
        "margin-bottom:12px;'>📥 Inbox</h3>",
        unsafe_allow_html=True,
    )

    # Fetch emails once per session
    if not st.session_state["emails_loaded"]:
        with st.spinner("Fetching your inbox…"):
            try:
                emails = fetch_inbox(credentials, max_results=10)
                st.session_state["emails"] = emails
                st.session_state["emails_loaded"] = True
            except PermissionError as e:
                st.error(str(e))
                if st.button("Re-authenticate"):
                    logout()
                    st.rerun()
                return
            except RuntimeError as e:
                st.error(str(e))
                return

    emails = st.session_state["emails"]

    if not emails:
        st.markdown(
            "<div class='empty-state'>"
            "<div class='icon'>📭</div>"
            "<p>Your inbox is empty.</p>"
            "</div>",
            unsafe_allow_html=True,
        )
        return

    # Build DataFrame for AgGrid
    df = pd.DataFrame([
        {
            "  Subject": e["subject"],
            "  From": e["sender"],
            "  Date": e["date_short"],
            "_id": e["id"],
        }
        for e in emails
    ])

    # Configure AgGrid
    gb = GridOptionsBuilder.from_dataframe(df[["  Subject", "  From", "  Date"]])
    gb.configure_selection(
        selection_mode="single",
        use_checkbox=False,
        pre_selected_rows=[],
    )
    gb.configure_column("  Subject", flex=3, min_width=160,
                        cellStyle={"fontWeight": "600", "color": "#E6EDF3"})
    gb.configure_column("  From",    flex=2, min_width=120,
                        cellStyle={"color": "#C9D1D9"})
    gb.configure_column("  Date",    flex=1, min_width=80,
                        cellStyle={"color": "#8B949E"})
    gb.configure_grid_options(
        rowHeight=42,
        headerHeight=36,
        suppressRowClickSelection=False,
        animateRows=True,
    )

    grid_response = AgGrid(
        df[["  Subject", "  From", "  Date"]],
        gridOptions=gb.build(),
        height=420,
        theme="alpine-dark",
        update_on=["selectionChanged"],
        data_return_mode=DataReturnMode.FILTERED_AND_SORTED,
        fit_columns_on_grid_load=True,
        allow_unsafe_jscode=False,
        key="inbox_grid",
        custom_css={
            ".ag-root-wrapper": {"background-color": "#161B22 !important", "border": "1px solid #21262D !important", "border-radius": "8px !important"},
            ".ag-header": {"background-color": "#0D1117 !important", "border-bottom": "1px solid #21262D !important"},
            ".ag-header-cell-label": {"color": "#8B949E !important", "font-weight": "600 !important", "font-size": "12px !important"},
            ".ag-row": {"background-color": "#161B22 !important", "border-color": "#21262D !important"},
            ".ag-row-odd": {"background-color": "#1C2128 !important"},
            ".ag-row-hover": {"background-color": "#1C2A3A !important"},
            ".ag-row-selected": {"background-color": "#1C2A3A !important", "border-left": "2px solid #4F8EF7 !important"},
            ".ag-cell": {"color": "#E6EDF3 !important", "font-family": "Inter, sans-serif !important"},
            ".ag-body-viewport": {"background-color": "#161B22 !important"},
            ".ag-center-cols-container": {"background-color": "#161B22 !important"},
            ".ag-overlay": {"background-color": "#161B22 !important"},
        },
    )


    # Handle row selection
    selected_rows = grid_response.get("selected_rows", [])

    # selected_rows may be a DataFrame or list depending on st-aggrid version
    if selected_rows is not None:
        if hasattr(selected_rows, "empty"):
            # It's a DataFrame
            if not selected_rows.empty:
                selected_subject = selected_rows.iloc[0]["  Subject"]
                _load_selected_email(credentials, emails, selected_subject)
        elif isinstance(selected_rows, list) and len(selected_rows) > 0:
            selected_subject = selected_rows[0].get("  Subject", "")
            _load_selected_email(credentials, emails, selected_subject)


def _load_selected_email(credentials, emails: list, selected_subject: str) -> None:
   
    # Match the clicked row to an email in our list
    matched = next(
        (e for e in emails if e["subject"] == selected_subject.strip()),
        None,
    )
    if not matched:
        return

    # Only fetch if a different email was selected (avoid re-fetching same email)
    current = st.session_state.get("selected_email")
    if current and current.get("id") == matched["id"]:
        return

    with st.spinner("Loading email…"):
        try:
            detail = fetch_email_detail(credentials, matched["id"])
            st.session_state["selected_email"] = detail
            st.session_state["generated_reply"] = ""  # Clear old reply
            st.rerun()
        except RuntimeError as e:
            st.error(f"Could not load email: {str(e)}")


# ── Email viewer panel ────────────────────────────────────────────────────────

def render_email_viewer() -> None:
  
    email = st.session_state.get("selected_email")

    if not email:
        st.markdown(
            "<div class='empty-state' style='margin-top:60px;'>"
            "<div class='icon'>👆</div>"
            "<p>Click any row in the inbox to read an email.</p>"
            "</div>",
            unsafe_allow_html=True,
        )
        return

    # Email header card
    st.markdown(
        f"<div class='viewer-header'>"
        f"<div class='viewer-subject'>{email['subject']}</div>"
        f"<div class='viewer-meta-row'>"
        f"<span>👤</span>"
        f"<strong>{email['sender']}</strong>"
        f"<span style='color:#4F8EF7;'>&lt;{email['sender_email']}&gt;</span>"
        f"</div>"
        f"<div class='viewer-meta-row'>"
        f"<span>📅</span><span>{email['date']}</span>"
        f"</div>"
        f"</div>",
        unsafe_allow_html=True,
    )

    # Email body
    body_text = email.get("body", "(No body content)")
    st.markdown(
        f"<div class='viewer-body'>{body_text}</div>",
        unsafe_allow_html=True,
    )


# ── AI Reply panel ────────────────────────────────────────────────────────────

def render_reply_panel(credentials) -> None:
   
    email = st.session_state.get("selected_email")
    if not email:
        return

    # ── Pre-render state resets ───────────────────────────────────────────────
    # These MUST run BEFORE any widget with key="reply_textarea" is instantiated.
    # Streamlit rule: st.session_state[key] cannot be set AFTER the widget renders.
    if st.session_state.pop("_do_clear_reply", False):
        # Clear button was clicked on the previous run — reset the widget now
        st.session_state["reply_textarea"] = ""
        st.session_state["generated_reply"] = ""

    # ── Panel header ─────────────────────────────────────────────────────────
    st.markdown(
        """
        <div style='background:#161B22; border:1px solid #21262D; border-radius:10px;
                    padding:16px 20px; margin-bottom:16px;'>
            <div style='display:flex; align-items:center; gap:10px;'>
                <span style='font-size:1.1rem;'>🤖</span>
                <span style='font-size:0.95rem; font-weight:600; color:#E6EDF3;'>
                    AI Reply Generator
                </span>
                <span style='margin-left:auto; font-size:0.72rem; color:#8B949E;
                             background:#0D1117; border:1px solid #30363D;
                             padding:2px 8px; border-radius:20px;'>   
                </span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ── Row: Style label + Dropdown + Generate button ─────────────────────────
    st.markdown(
        "<p style='margin:0 0 6px 2px; font-size:0.8rem; color:#8B949E; font-weight:500;'>"
        "Select Reply Style</p>",
        unsafe_allow_html=True,
    )

    col_style, col_gap, col_btn = st.columns([5, 0.3, 3])

    with col_style:
        selected_style = st.selectbox(
            "Reply Style",
            options=REPLY_STYLES,
            index=REPLY_STYLES.index(st.session_state.get("reply_style", "Professional")),
            key="reply_style_select",
            label_visibility="collapsed",
        )
        st.session_state["reply_style"] = selected_style

    with col_gap:
        st.empty()

    with col_btn:
        generate_clicked = st.button(
            "Generate Reply",
            type="primary",
            use_container_width=True,
            key="generate_btn",
        )

    # Handle Generate — runs BEFORE text_area renders so session_state write is safe
    if generate_clicked:
        with st.spinner(f"Generating {selected_style.lower()} reply with LLaMA 3.3…"):
            try:
                reply = generate_reply(
                    style=selected_style,
                    sender=email.get("sender", ""),
                    subject=email.get("subject", ""),
                    email_body=email.get("body", ""),
                )
                # Set widget key state BEFORE rerun so text_area shows the reply
                st.session_state["generated_reply"] = reply
                st.session_state["reply_textarea"] = reply
                st.rerun()
            except EnvironmentError as e:
                st.error(str(e))
                st.info("Add your GROQ_API_KEY to the .env file.")
            except RuntimeError as e:
                st.error(str(e))

    # Divider + textarea label
    st.markdown(
        "<hr style='border-color:#21262D; margin:16px 0 12px;'>"
        "<p style='margin:0 0 6px 2px; font-size:0.8rem; color:#8B949E; font-weight:500;'>"
        "Your Reply — edit before sending</p>",
        unsafe_allow_html=True,
    )

    # Editable reply text area — keyed, so Streamlit drives its value from session_state
    reply_text = st.text_area(
        "Your Reply",
        height=220,
        placeholder=(
            "Click 'Generate Reply' to create an AI-powered reply,\n"
            "or type your own reply here."
        ),
        key="reply_textarea",
        label_visibility="collapsed",
    )
    st.session_state["generated_reply"] = reply_text

    # Spacing before action buttons
    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

    # Send + Clear buttons
    col_send, col_gap2, col_clear = st.columns([5, 0.3, 2])

    with col_send:
        send_clicked = st.button(
            "Send Reply",
            type="primary",
            use_container_width=True,
            key="send_btn",
            disabled=not reply_text.strip(),
        )

    with col_gap2:
        st.empty()

    with col_clear:
        # Set a flag and rerun — the actual session_state reset happens
        # at the TOP of this function (before text_area renders) on the next run.
        if st.button("Clear", use_container_width=True, key="clear_btn"):
            st.session_state["_do_clear_reply"] = True
            st.rerun()


    # Handle Send button click
    if send_clicked and reply_text.strip():
        with st.spinner("Sending reply via Gmail…"):
            try:
                send_reply(
                    credentials=credentials,
                    thread_id=email.get("thread_id", ""),
                    to_address=email.get("sender_email", ""),
                    subject=email.get("subject", ""),
                    reply_body=reply_text,
                )
                st.success(
                    f"Reply sent to **{email.get('sender', email.get('sender_email', ''))}** successfully!"
                )
                # Clear reply after successful send
                st.session_state["generated_reply"] = ""
            except (ValueError, PermissionError) as e:
                st.error(str(e))
            except RuntimeError as e:
                st.error(str(e))
                st.info("If this keeps happening, try signing out and back in.")


# ── Main app layout ───────────────────────────────────────────────────────────

def render_main_app(credentials) -> None:
    
    render_sidebar(credentials)

    # ── Top navigation bar ────────────────────────────────────────────────────
    # Always visible — logout here regardless of sidebar state
    user_info = st.session_state.get("user_info", {})
    if not user_info:
        user_info = get_user_info(credentials)
        st.session_state["user_info"] = user_info

    col_brand, col_spacer, col_user = st.columns([4, 3, 3])

    with col_brand:
        st.markdown(
            "<h1 style='font-size:1.35rem;font-weight:700;color:#E6EDF3;"
            "margin:0;padding-top:6px;'>📧 MailMind AI</h1>",
            unsafe_allow_html=True,
        )

   

    # ── Subtitle ──────────────────────────────────────────────────────────────
    st.markdown(
        "<p style='color:#8B949E;font-size:0.85rem;margin:-8px 0 16px;'>"
        "Select an email from the inbox to read it and generate an AI reply.</p>",
        unsafe_allow_html=True,
    )

    # ── Two-column layout ─────────────────────────────────────────────────────
    col_inbox, col_viewer = st.columns([4, 6], gap="large")

    with col_inbox:
        render_inbox(credentials)

    with col_viewer:
        render_email_viewer()
        render_reply_panel(credentials)



# ── Application entry point ───────────────────────────────────────────────────

def main() -> None:
    
    credentials = get_credentials()

    if not credentials:
        render_login_page()
    else:
        render_main_app(credentials)


if __name__ == "__main__" or True:
    main()

