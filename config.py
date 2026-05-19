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
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "no-key")


if(not PSEC_HOME.exists()):
    PSEC_HOME.mkdir(exist_ok=True)