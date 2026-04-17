"""
Central configuration — loads all settings from the .env file.
"""
import os
from dotenv import load_dotenv

load_dotenv()

# ── Anthropic / Claude ────────────────────────
ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
CLAUDE_MODEL: str = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-5")

# ── Storage ───────────────────────────────────
CHROMA_DB_PATH: str = os.getenv("CHROMA_DB_PATH", "./data/chroma")
SAMPLE_DOCS_PATH: str = os.getenv("SAMPLE_DOCS_PATH", "./data/sample_docs")

# ── Optional Integrations ─────────────────────
TAVILY_API_KEY: str = os.getenv("TAVILY_API_KEY", "")

# ── Token Limits Per Agent ────────────────────
MAX_TOKENS: dict = {
    "manager": 1024,
    "research": 2048,
    "analysis": 2048,
    "report": 4096,
}

# ── Startup Validation ────────────────────────
if not ANTHROPIC_API_KEY:
    raise ValueError(
        "\n\n❌  ANTHROPIC_API_KEY is not set.\n"
        "    1. Copy .env.example → .env\n"
        "    2. Paste your key from https://console.anthropic.com/\n"
        "    3. Restart the server.\n"
    )
