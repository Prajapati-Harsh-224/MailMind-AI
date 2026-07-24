# 📧 MailMind AI

> **An AI-powered Gmail reply assistant built with Streamlit, Groq LLaMA 3.3, and the Gmail API.**

MailMind AI lets you securely log in with Google OAuth, read your inbox, and generate intelligent, tone-aware email replies in seconds — then send them directly from the app.

---

## ✨ Features

| Feature | Details |
|---|---|
| 🔒 **Google OAuth 2.0** | Secure login, token persistence, auto-refresh |
| 📥 **Smart Inbox** | Latest 10 emails in an interactive AgGrid table |
| 📨 **Email Viewer** | Full MIME support — plain text, HTML, multipart, nested |
| 🤖 **AI Reply Generation** | Groq LLaMA 3.3 70B — ~2,000 tokens/sec |
| 🎨 **6 Reply Styles** | Professional, Formal, Friendly, Casual, Short, Detailed |
| ✏️ **Editable Replies** | Edit AI-generated replies before sending |
| 📤 **Thread-aware Sending** | Replies land in the correct Gmail thread |
| 🌙 **Dark SaaS UI** | GitHub-dark palette, Inter font, custom AgGrid theme |


## 🚀 Installation

### Prerequisites
- Python 3.10 or higher
- A Google Cloud account (free)
- A Groq account (free)

### 1. Clone the repository

```bash
git clone https://github.com/yourusername/mailmind-ai.git
cd mailmind-ai
```

### 2. Create a virtual environment

```bash
# Windows
python -m venv .venv
.venv\Scripts\activate

# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

---

## 🔑 Google Cloud Setup

### Step 1 — Create a Google Cloud Project

1. Go to [https://console.cloud.google.com/](https://console.cloud.google.com/)
2. Click **Select a project** → **New Project**
3. Name it `MailMind AI` → **Create**

### Step 2 — Enable the Gmail API

1. In your project, go to **APIs & Services → Library**
2. Search for **Gmail API** → Click it → **Enable**

### Step 3 — Configure the OAuth Consent Screen

1. Go to **APIs & Services → OAuth consent screen**
2. Choose **External** → **Create**
3. Fill in:
   - App name: `MailMind AI`
   - User support email: your email
   - Developer contact: your email
4. Click **Save and Continue** through all steps
5. On the **Test users** step, add your Gmail address

> ⚠️ While the app is in "Testing" mode, only added test users can log in.

### Step 4 — Create OAuth 2.0 Credentials

1. Go to **APIs & Services → Credentials**
2. Click **+ Create Credentials → OAuth 2.0 Client ID**
3. Application type: **Web application**
4. Name: `MailMind AI Web Client`
5. Under **Authorized redirect URIs**, add:
   - `http://localhost:8501` (local development)
   - Your Streamlit Cloud URL (when deploying)
6. Click **Create**
7. Copy the **Client ID** and **Client Secret**

### Where to place credentials.json (optional)

If you download the `credentials.json` file from Google Cloud Console, place it at:
```
E:\MAILMIND\credentials.json
```
> ℹ️ `credentials.json` is **not required** by this app — we use env vars instead. It's listed in `.gitignore` as a safety net.

---

## 🤖 Groq API Setup

1. Go to [https://console.groq.com/keys](https://console.groq.com/keys)
2. Sign up / log in (free account)
3. Click **Create API Key**
4. Copy the key — it starts with `gsk_...`

---

## ⚙️ Environment Variables

Copy `.env.example` to `.env` and fill in your values:

```bash
# Windows
copy .env.example .env

# macOS / Linux
cp .env.example .env
```

Then edit `.env`:

```env
GROQ_API_KEY=gsk_your_groq_api_key_here
GOOGLE_CLIENT_ID=your_client_id.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=your_client_secret
REDIRECT_URI=http://localhost:8501
```

| Variable | Where to get it |
|---|---|
| `GROQ_API_KEY` | [console.groq.com/keys](https://console.groq.com/keys) |
| `GOOGLE_CLIENT_ID` | Google Cloud Console → Credentials |
| `GOOGLE_CLIENT_SECRET` | Google Cloud Console → Credentials |
| `REDIRECT_URI` | `http://localhost:8501` for local dev |

---

## ▶️ Run Locally

```bash
streamlit run app.py
```

The app opens at **http://localhost:8501**

1. Click **Sign in with Google**
2. Choose your Google account and grant permissions
3. You'll be redirected back to the app
4. Your inbox loads automatically

---

