# config.py
import os
from dotenv import load_dotenv
from pathlib import Path

load_dotenv()

# Root of projectx
BASE_DIR = Path(__file__).resolve().parent

# Paths
PSEC_HOME = Path.home() / ".psec"

# General
APP_NAME = "psec"
MODEL = os.getenv("MODEL", "claude-opus-4-7")
MAX_TURNS = int(os.getenv("MAX_TURNS", 200))
THINKING_BUDGET = int(os.getenv("THINKING_BUDGET", 3600))


# API Keys
# Only treat as valid if it looks like a real Anthropic key (sk-ant-...)
_raw_key = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_API_KEY = _raw_key if _raw_key.startswith("sk-") else None

# If the env has a placeholder/invalid key, remove it from the process env so
# child processes (Claude Code) fall back to OAuth/subscription auth instead
# of trying to use a bogus key.
if not ANTHROPIC_API_KEY and "ANTHROPIC_API_KEY" in os.environ:
    del os.environ["ANTHROPIC_API_KEY"]

# Generic OpenAI-compatible endpoint (OpenAI, Anthropic-compat, Ollama, etc.)
LLM_API_KEY = os.getenv("LLM_API_KEY", "") or None
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o")


if(not PSEC_HOME.exists()):
    PSEC_HOME.mkdir(exist_ok=True)