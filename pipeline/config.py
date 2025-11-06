import os
from pathlib import Path


# Base paths (edit as needed)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
CODE_ROOT = PROJECT_ROOT / "code"
OUTPUT_DIR = PROJECT_ROOT / "output"

# Knowledge base root for RAG
KB_DIR = PROJECT_ROOT / "knowledge_base"

# Data inputs
DATA_DIR = PROJECT_ROOT / "data"

# Organs and centers
ORGANS = ["BREAST", "THYROID"]

# Env-based optional API keys (not required by this repo; never committed)
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")


def ensure_dirs():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "paper_figures_v2").mkdir(parents=True, exist_ok=True)

