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

API_KEY = os.getenv("GOOGLE_API_KEY")
# Same default as the course handbook; set MODEL in .env to try another one.
MODEL = os.getenv("MODEL", "gemini-3.5-flash-lite")

# The shop's time zone. The server running the app may be in another one (Streamlit Cloud runs in UTC),
# so "today" and the free times always come from this zone, never from the server clock.
TIMEZONE = os.getenv("TIMEZONE", "Europe/Lisbon")

# How much the app logs (garagedesk/logs.py): DEBUG, INFO, WARNING or ERROR.
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

# The agent stops after this many tool rounds for one user message.
MAX_ROUNDS = 6

# The admin page asks for this password. Empty: the admin page stays closed.
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")

SHOP_FILE = ROOT / "data" / "shop.json"
DOCS_DIR = ROOT / "shop_docs"
BOOKINGS_FILE = ROOT / "data" / "bookings.json"

# Document questions (garagedesk/docs_qa.py): how many sections the agent gets,
# and the lowest BM25 score that still counts as an answer.
DOCS_TOP_K = 3
DOCS_MIN_SCORE = 2.0
