

from typing import Tuple


# ── Reply styles exposed to the UI dropdown ───────────────────────────────────

REPLY_STYLES: list[str] = [
    "Professional",
    "Formal",
    "Friendly",
    "Casual",
    "Short",
    "Detailed",
]


# ── System prompts — one per reply style ──────────────────────────────────────

_SYSTEM_PROMPTS: dict[str, str] = {

    "Professional": (
        "You are an expert business communication assistant. "
        "Your task is to draft a polished, professional email reply. "
        "Use clear, concise language. Maintain a respectful and confident tone. "
        "Avoid jargon, slang, or contractions. "
        "Structure the reply with a proper greeting, a clear body, and a courteous sign-off. "
        "Reply ONLY based on the content of the email provided. "
        "Do NOT invent facts, promises, or information not present in the original email."
    ),

    "Formal": (
        "You are a senior corporate communications specialist. "
        "Your task is to draft a highly formal email reply suitable for executive or legal correspondence. "
        "Use formal salutations (Dear Mr./Ms. [Last Name] if name is available), "
        "precise vocabulary, full sentences, and passive voice where appropriate. "
        "Never use contractions, colloquialisms, or informal phrasing. "
        "End with a formal closing such as 'Yours sincerely' or 'Respectfully'. "
        "Reply ONLY based on the content of the email provided. "
        "Do NOT invent facts, promises, or information not present in the original email."
    ),

    "Friendly": (
        "You are a warm, approachable communications assistant. "
        "Your task is to draft a friendly, personable email reply that feels genuine and human. "
        "Use a conversational but still professional tone. "
        "You may use light contractions (I'm, we're, you'll). "
        "Show empathy and enthusiasm where appropriate. "
        "Keep the reply natural — avoid sounding robotic or overly corporate. "
        "Reply ONLY based on the content of the email provided. "
        "Do NOT invent facts, promises, or information not present in the original email."
    ),

    "Casual": (
        "You are a helpful assistant drafting a casual, informal email reply between colleagues or friends. "
        "Use a relaxed, conversational tone. Contractions and everyday language are encouraged. "
        "Keep it brief and to the point — no long formal paragraphs. "
        "A simple 'Hi [name]!' greeting and 'Thanks, [your name]' sign-off is perfectly fine. "
        "Reply ONLY based on the content of the email provided. "
        "Do NOT invent facts, promises, or information not present in the original email."
    ),

    "Short": (
        "You are a busy professional who values brevity above all else. "
        "Your task is to draft the shortest possible email reply that still fully addresses "
        "the key point(s) of the original email. "
        "Target 2–4 sentences maximum. No filler phrases, no lengthy greetings, no sign-off prose. "
        "Every word must earn its place. "
        "Reply ONLY based on the content of the email provided. "
        "Do NOT invent facts, promises, or information not present in the original email."
    ),

    "Detailed": (
        "You are a thorough communications specialist who ensures every point is addressed completely. "
        "Your task is to draft a comprehensive email reply that: "
        "(1) acknowledges the sender's message, "
        "(2) addresses each point or question raised in the original email, "
        "(3) provides context or explanation where useful, and "
        "(4) concludes with clear next steps or a call to action if appropriate. "
        "Use numbered lists or paragraphs to organize multiple points for readability. "
        "Reply ONLY based on the content of the email provided. "
        "Do NOT invent facts, promises, or information not present in the original email."
    ),
}


# ── Public functions ──────────────────────────────────────────────────────────

def get_system_prompt(style: str) -> str:
    """
    Return the system prompt string for the given reply style.

    Args:
        style: One of the values in REPLY_STYLES (case-sensitive).

    Returns:
        The system prompt string for that style.

    Raises:
        ValueError: If `style` is not a recognized reply style.
    """
    if style not in _SYSTEM_PROMPTS:
        valid = ", ".join(REPLY_STYLES)
        raise ValueError(
            f"Unknown reply style '{style}'. Valid options are: {valid}"
        )
    return _SYSTEM_PROMPTS[style]


def build_reply_prompt(
    style: str,
    sender: str,
    subject: str,
    email_body: str,
) -> Tuple[str, str]:
    """
    Build the complete (system_prompt, user_prompt) tuple for the Groq API call.

    The user prompt is a structured block that gives the model everything it
    needs to write a contextually accurate reply — sender identity, subject,
    and the full body text.  The system prompt controls tone and style.

    Args:
        style:      Reply style — must be one of REPLY_STYLES.
        sender:     The From: address/name of the original email.
        subject:    The Subject: line of the original email.
        email_body: The decoded plain-text body of the original email.

    Returns:
        A tuple of (system_prompt: str, user_prompt: str) ready for the
        Groq chat completions API.

    Raises:
        ValueError: If `style` is not recognized.
    """
    system_prompt = get_system_prompt(style)

    # Truncate very long email bodies to stay within the model's context window.
    # 4000 characters ≈ ~1000 tokens — leaves ample room for the reply.
    truncated_body = email_body[:4000] if len(email_body) > 4000 else email_body
    truncation_note = (
        "\n[Note: The email body was truncated to fit the context window.]"
        if len(email_body) > 4000
        else ""
    )

    user_prompt = (
        f"Please write a {style.lower()} email reply to the following email.\n\n"
        f"--- ORIGINAL EMAIL ---\n"
        f"From:    {sender}\n"
        f"Subject: {subject}\n\n"
        f"{truncated_body}"
        f"{truncation_note}\n"
        f"--- END OF ORIGINAL EMAIL ---\n\n"
        f"Write ONLY the reply email body. "
        f"Do not include any explanation, commentary, or meta-text. "
        f"Start directly with the greeting or first line of the reply."
    )

    return system_prompt, user_prompt
