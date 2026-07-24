import json
import os
import secrets
import urllib.parse
from typing import Optional

import requests as http_requests
import streamlit as st
from dotenv import load_dotenv
from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials

load_dotenv()

SCOPES: list[str] = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/userinfo.profile",
]

# Path where the OAuth token is persisted between Streamlit reruns
TOKEN_FILE: str = "token.json"


# ── Internal helpers ──────────────────────────────────────────────────────────

def _get_env_credentials() -> tuple[str, str, str]:
    
    client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
    redirect_uri = os.getenv("REDIRECT_URI", "http://localhost:8501").strip()

    if not client_id or not client_secret:
        raise EnvironmentError(
            "Missing GOOGLE_CLIENT_ID or GOOGLE_CLIENT_SECRET in your .env file. "
            "Please follow the setup guide to obtain these from Google Cloud Console."
        )

    return client_id, client_secret, redirect_uri


def _save_token(credentials: Credentials) -> None:
   
    token_data = {
        "token": credentials.token,
        "refresh_token": credentials.refresh_token,
        "token_uri": credentials.token_uri,
        "client_id": credentials.client_id,
        "client_secret": credentials.client_secret,
        "scopes": credentials.scopes,
    }
    with open(TOKEN_FILE, "w") as f:
        json.dump(token_data, f)


def _load_token() -> Optional[Credentials]:
  
    if not os.path.exists(TOKEN_FILE):
        return None
    try:
        with open(TOKEN_FILE, "r") as f:
            data = json.load(f)
        return Credentials(
            token=data.get("token"),
            refresh_token=data.get("refresh_token"),
            token_uri=data.get("token_uri"),
            client_id=data.get("client_id"),
            client_secret=data.get("client_secret"),
            scopes=data.get("scopes"),
        )
    except (json.JSONDecodeError, KeyError):
        # Corrupted token file — delete it and force re-login
        os.remove(TOKEN_FILE)
        return None


# ── Public API ────────────────────────────────────────────────────────────────

def get_auth_url() -> str:
  
    client_id, _, redirect_uri = _get_env_credentials()

    # Generate a CSRF state token — stored in session_state for validation
    state = secrets.token_urlsafe(32)
    st.session_state["oauth_state"] = state

    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": " ".join(SCOPES),
        "access_type": "offline",
        "include_granted_scopes": "true",
        
        "prompt": "select_account consent",
        "state": state,
    }

    auth_url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode(params)
    return auth_url


def exchange_code(authorization_code: str) -> Credentials:
    
    client_id, client_secret, redirect_uri = _get_env_credentials()

    # Direct POST to Google's token endpoint — no PKCE, no flow object
    resp = http_requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "code": authorization_code,
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        },
        timeout=30,
    )

    token_data = resp.json()

    if "error" in token_data:
        error_desc = token_data.get("error_description", token_data["error"])
        raise RuntimeError(f"Token exchange failed: {error_desc}")

    if resp.status_code != 200:
        raise RuntimeError(
            f"Token endpoint returned HTTP {resp.status_code}: {token_data}"
        )

    credentials = Credentials(
        token=token_data["access_token"],
        refresh_token=token_data.get("refresh_token"),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=SCOPES,
    )

    _save_token(credentials)
    st.session_state["credentials"] = credentials
    return credentials


def get_credentials() -> Optional[Credentials]:
   
    # 1. Check session state first (fastest path)
    creds: Optional[Credentials] = st.session_state.get("credentials")

    # 2. Fall back to disk if not in session
    if creds is None:
        creds = _load_token()
        if creds:
            st.session_state["credentials"] = creds

    if creds is None:
        return None

    # 3. Refresh if expired (access tokens expire after ~1 hour)
    if not creds.valid:
        if creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
                _save_token(creds)
                st.session_state["credentials"] = creds
            except RefreshError:
                # Refresh token itself is expired or revoked — force re-login
                logout()
                return None
        else:
            
            logout()
            return None

    return creds


def get_user_info(credentials: Credentials) -> dict:
   
    import requests

    try:
        resp = requests.get(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": f"Bearer {credentials.token}"},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        return {
            "name": data.get("name", ""),
            "email": data.get("email", ""),
            "picture": data.get("picture", ""),
        }
    except Exception:
        return {"name": "", "email": "", "picture": ""}


def logout() -> None:
   
    # Clear relevant session state keys
    for key in ["credentials", "oauth_state",
                 "emails", "selected_email", "generated_reply", "user_info"]:
        st.session_state.pop(key, None)

    # Delete token file from disk
    if os.path.exists(TOKEN_FILE):
        try:
            os.remove(TOKEN_FILE)
        except OSError:
            pass  # File already deleted or permission error — not critical


def is_authenticated() -> bool:
 
    return get_credentials() is not None
