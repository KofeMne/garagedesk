"""Central configuration: everything we tune lives here."""
import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")

# An emoji in a reply would crash a Windows console without this.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8")

logging.getLogger("google_genai.models").setLevel(logging.ERROR)


def setting(name, default=None):
    """A setting from the environment (.env when run locally), or else from the app's Secrets
    on Streamlit Cloud (docs/DEPLOY.md). Secrets never live in the repository."""
    value = os.getenv(name)
    if value is None:
        try:
            import streamlit as st
            value = st.secrets.get(name)
        except Exception:  # no secrets file: running locally or in tests
            value = None
    return default if value is None else str(value)


API_KEY = setting("GOOGLE_API_KEY")
# Same default as the course handbook; set MODEL in .env to try another one.
MODEL = setting("MODEL", "gemini-3.5-flash-lite")

# How many times one request to Gemini is sent before we give up, the first time included
# (garagedesk/llm.py), and on which HTTP statuses. Not on 429: a limit per minute outlasts a few quick
# retries, so the customer is asked to wait instead (garagedesk/errors.py).
API_ATTEMPTS = 4
RETRY_STATUSES = [500, 502, 503, 504]
# Seconds to wait for one answer from Gemini before it counts as failed.
API_TIMEOUT = 30

# The shop's time zone. The server running the app may be in another one (Streamlit Cloud runs in UTC),
# so "today" and the free times always come from this zone, never from the server clock.
TIMEZONE = setting("TIMEZONE", "Europe/Lisbon")

# How much the app logs (garagedesk/logs.py): DEBUG, INFO, WARNING or ERROR.
LOG_LEVEL = setting("LOG_LEVEL", "INFO").upper()

# The agent stops after this many tool rounds for one user message.
MAX_ROUNDS = 6

# The admin page asks for this password. Empty: the admin page stays closed.
ADMIN_PASSWORD = setting("ADMIN_PASSWORD", "")

# Langfuse records each answer: model calls, tokens, times, errors (garagedesk/tracing.py).
# Without both keys it stays off.
LANGFUSE_PUBLIC_KEY = setting("LANGFUSE_PUBLIC_KEY")
LANGFUSE_SECRET_KEY = setting("LANGFUSE_SECRET_KEY")
LANGFUSE_BASE_URL = setting("LANGFUSE_BASE_URL") or "https://cloud.langfuse.com"

SHOP_FILE = ROOT / "data" / "shop.json"
DOCS_DIR = ROOT / "shop_docs"
BOOKINGS_FILE = ROOT / "data" / "bookings.json"

# Document questions (garagedesk/docs_qa.py): how many sections the agent gets,
# and the lowest BM25 score that still counts as an answer.
DOCS_TOP_K = 3
DOCS_MIN_SCORE = 2.0
