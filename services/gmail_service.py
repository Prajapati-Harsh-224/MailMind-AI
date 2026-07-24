import base64
import re
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any, Optional

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from utils.helpers import (
    extract_plain_text_from_payload,
    extract_sender_email,
    extract_sender_name,
    format_email_date,
    format_relative_date,
)


# ── Internal helpers ──────────────────────────────────────────────────────────

def _build_gmail_client(credentials: Credentials):
   
    return build("gmail", "v1", credentials=credentials, cache_discovery=False)


def _get_header(headers: list[dict], name: str) -> str:
   
    name_lower = name.lower()
    for header in headers:
        if header.get("name", "").lower() == name_lower:
            return header.get("value", "")
    return ""


# ── Public API ────────────────────────────────────────────────────────────────

def fetch_inbox(credentials: Credentials, max_results: int = 10) -> list[dict]:
   
    try:
        service = _build_gmail_client(credentials)

        # Step 1: Get message IDs from the INBOX label
        list_response = (
            service.users()
            .messages()
            .list(
                userId="me",
                labelIds=["INBOX"],
                maxResults=max_results,
                q="",           
            )
            .execute()
        )

        messages_meta = list_response.get("messages", [])
        if not messages_meta:
            return []

        
        emails: list[dict] = []

        for msg_meta in messages_meta:
            msg_id = msg_meta["id"]

            msg = (
                service.users()
                .messages()
                .get(
                    userId="me",
                    id=msg_id,
                    format="metadata",
                    metadataHeaders=["Subject", "From", "Date"],
                )
                .execute()
            )

            headers = msg.get("payload", {}).get("headers", [])
            raw_from = _get_header(headers, "From")
            raw_date = _get_header(headers, "Date")

            emails.append({
                "id": msg_id,
                "thread_id": msg.get("threadId", ""),
                "subject": _get_header(headers, "Subject") or "(No Subject)",
                "sender": extract_sender_name(raw_from),
                "sender_email": extract_sender_email(raw_from),
                "date": format_email_date(raw_date),
                "date_short": format_relative_date(raw_date),
                "snippet": msg.get("snippet", ""),
            })

        return emails

    except HttpError as e:
        error_code = e.resp.status if hasattr(e, "resp") else "unknown"
        if error_code == 401:
            raise PermissionError(
                "Gmail authentication failed. Your session may have expired. "
                "Please log out and log in again."
            ) from e
        elif error_code == 403:
            raise PermissionError(
                "Gmail access denied. Please ensure the Gmail API is enabled "
                "in Google Cloud Console and the correct scopes are authorized."
            ) from e
        else:
            raise RuntimeError(
                f"Gmail API error (HTTP {error_code}): {str(e)}"
            ) from e
    except Exception as e:
        raise RuntimeError(f"Failed to fetch inbox: {str(e)}") from e


def fetch_email_detail(credentials: Credentials, message_id: str) -> dict:
    
    if not message_id:
        raise ValueError("message_id cannot be empty.")

    try:
        service = _build_gmail_client(credentials)

        msg = (
            service.users()
            .messages()
            .get(
                userId="me",
                id=message_id,
                format="full",   # 'full' returns complete MIME payload with body
            )
            .execute()
        )

        payload = msg.get("payload", {})
        headers = payload.get("headers", [])

        raw_from = _get_header(headers, "From")
        raw_date = _get_header(headers, "Date")
        subject  = _get_header(headers, "Subject") or "(No Subject)"

        # Extract the best available body text using the recursive MIME walker
        body = extract_plain_text_from_payload(payload)

        # Fallback: use Gmail's snippet if body extraction yields nothing
        if not body.strip():
            body = msg.get("snippet", "(No body content found)")

        return {
            "id": message_id,
            "thread_id": msg.get("threadId", ""),
            "subject": subject,
            "sender": extract_sender_name(raw_from),
            "sender_email": extract_sender_email(raw_from),
            "date": format_email_date(raw_date),
            "body": body,
            "raw_from": raw_from,
        }

    except HttpError as e:
        error_code = e.resp.status if hasattr(e, "resp") else "unknown"
        raise RuntimeError(
            f"Failed to fetch email (HTTP {error_code}): {str(e)}"
        ) from e
    except Exception as e:
        raise RuntimeError(f"Failed to fetch email detail: {str(e)}") from e


def send_reply(
    credentials: Credentials,
    thread_id: str,
    to_address: str,
    subject: str,
    reply_body: str,
    original_message_id: Optional[str] = None,
) -> dict:
    
    if not to_address:
        raise ValueError("Recipient address (to_address) cannot be empty.")
    if not reply_body.strip():
        raise ValueError("Reply body cannot be empty.")

    # Add "Re: " prefix if not already present (case-insensitive check)
    reply_subject = subject if re.match(r"^re:\s", subject, re.IGNORECASE) \
        else f"Re: {subject}"

    try:
        # Build the MIME message
        mime_message = MIMEMultipart()
        mime_message["To"] = to_address
        mime_message["Subject"] = reply_subject

        # Threading headers — critical for Gmail to group the reply in the thread
        if original_message_id:
            mime_message["In-Reply-To"] = original_message_id
            mime_message["References"] = original_message_id

        # Attach the plain-text reply body
        mime_message.attach(MIMEText(reply_body, "plain", "utf-8"))

        # Encode the MIME message as URL-safe base64 (Gmail API requirement)
        raw_bytes = mime_message.as_bytes()
        raw_b64 = base64.urlsafe_b64encode(raw_bytes).decode("utf-8")

        service = _build_gmail_client(credentials)

        # Send via Gmail API, specifying threadId to keep it in the same thread
        sent_message = (
            service.users()
            .messages()
            .send(
                userId="me",
                body={
                    "raw": raw_b64,
                    "threadId": thread_id,
                },
            )
            .execute()
        )

        return sent_message

    except HttpError as e:
        error_code = e.resp.status if hasattr(e, "resp") else "unknown"
        if error_code == 403:
            raise PermissionError(
                "Gmail send permission denied. Ensure the 'gmail.send' scope "
                "is authorized. You may need to log out and log in again."
            ) from e
        elif error_code == 429:
            raise RuntimeError(
                "Gmail API rate limit exceeded. Please wait a moment and try again."
            ) from e
        else:
            raise RuntimeError(
                f"Failed to send reply (HTTP {error_code}): {str(e)}"
            ) from e
    except (ValueError, PermissionError):
        raise  # Re-raise validation and permission errors as-is
    except Exception as e:
        raise RuntimeError(f"Failed to send reply: {str(e)}") from e


def get_authenticated_email(credentials: Credentials) -> str:
   
    try:
        service = _build_gmail_client(credentials)
        profile = service.users().getProfile(userId="me").execute()
        return profile.get("emailAddress", "")
    except Exception:
        return ""
