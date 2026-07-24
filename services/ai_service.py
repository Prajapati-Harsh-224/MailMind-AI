import os
from typing import Optional

from dotenv import load_dotenv
from groq import Groq, APIConnectionError, APIStatusError, RateLimitError

from utils.prompts import build_reply_prompt, REPLY_STYLES

load_dotenv()

# ── Model configuration ───────────────────────────────────────────────────────

# The model used for reply generation.
# llama-3.3-70b-versatile is Groq's fastest high-quality model as of 2026.
# It has a 128k context window and runs at ~2000 tokens/sec on Groq hardware.
MODEL_ID: str = "llama-3.3-70b-versatile"

# Generation parameters — tuned for email reply quality
MAX_TOKENS: int = 1024       # Generous limit; most replies are 100–400 tokens
TEMPERATURE: float = 0.65    # Balanced: not too deterministic, not too creative
TOP_P: float = 0.9           # Nucleus sampling — keeps output focused


# ── Internal helpers ──────────────────────────────────────────────────────────

def _get_groq_client() -> Groq:
    
    api_key = os.getenv("GROQ_API_KEY", "").strip()

    if not api_key or api_key == "your_groq_api_key_here":
        raise EnvironmentError(
            
        )

    return Groq(api_key=api_key)


# ── Public API ────────────────────────────────────────────────────────────────

def generate_reply(
    style: str,
    sender: str,
    subject: str,
    email_body: str,
) -> str:
   
    # Validate style early to give a clear error before making the API call
    if style not in REPLY_STYLES:
        raise ValueError(
            f"Invalid reply style: '{style}'. "
            f"Must be one of: {', '.join(REPLY_STYLES)}"
        )

    # Build the system and user prompts from the centralized prompt module
    system_prompt, user_prompt = build_reply_prompt(
        style=style,
        sender=sender,
        subject=subject,
        email_body=email_body,
    )

    client = _get_groq_client()

    try:
        response = client.chat.completions.create(
            model=MODEL_ID,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": user_prompt},
            ],
            max_tokens=MAX_TOKENS,
            temperature=TEMPERATURE,
            top_p=TOP_P,
           
            stream=False,
        )

        # Extract the reply text from the response
        reply_text: str = response.choices[0].message.content or ""
        return reply_text.strip()

    except RateLimitError as e:
        raise RuntimeError(
            "Groq API rate limit reached. "
            "The free tier allows a generous number of requests — "
            "please wait a moment and try again."
        ) from e

    except APIConnectionError as e:
        raise RuntimeError(
            "Could not connect to the Groq API. "
            "Please check your internet connection and try again."
        ) from e

    except APIStatusError as e:
        status = e.status_code
        if status == 401:
            raise RuntimeError(
                "Groq API authentication failed. "
                "Your GROQ_API_KEY may be invalid or expired. "
                "Please check your .env file."
            ) from e
        elif status == 503:
            raise RuntimeError(
                "Groq API is temporarily unavailable. "
                "This is usually a brief outage — please try again in a minute."
            ) from e
        else:
            raise RuntimeError(
                f"Groq API error (HTTP {status}): {str(e)}"
            ) from e

    except Exception as e:
        raise RuntimeError(
            f"An unexpected error occurred while generating the reply: {str(e)}"
        ) from e


def get_model_info() -> dict:
    """
    Return metadata about the configured LLM model.

    Used in the UI to display model information to the user
    (e.g., in the sidebar or reply panel header).

    Returns:
        Dict with keys: 'model_id', 'provider', 'context_window', 'description'.
    """
    return {
        "model_id": MODEL_ID,
        "provider": "Groq",
        "context_window": "128k tokens",
        "description": "Meta's Llama 3.3 70B — fast, accurate, multilingual",
        "speed": "~2,000 tokens/sec",
    }


def validate_api_key() -> tuple[bool, str]:
    """
    Validate the Groq API key by making a lightweight test call.

    Makes a minimal chat completion request (1 token output) to verify
    the key is valid and the API is reachable. Used during app startup
    to surface configuration issues before the user tries to generate a reply.

    Returns:
        A tuple of (is_valid: bool, message: str).
        - (True, "Groq API connected successfully.")
        - (False, "<error description>")
    """
    try:
        client = _get_groq_client()
        client.chat.completions.create(
            model=MODEL_ID,
            messages=[{"role": "user", "content": "Hi"}],
            max_tokens=1,
        )
        return True, "✅ Groq API connected successfully."
    except EnvironmentError as e:
        return False, f"❌ Configuration error: {str(e)}"
    except RateLimitError:
        # Rate limited but key is valid
        return True, "✅ Groq API key is valid (rate limited momentarily)."
    except Exception as e:
        return False, f"❌ Groq API error: {str(e)}"
