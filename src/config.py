"""Load runtime settings and local API credentials."""

from pathlib import Path
import os
import warnings


os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["OMP_NUM_THREADS"] = "1"

warnings.filterwarnings("ignore")

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if os.getenv("RENDER"):
    os.environ.setdefault("HF_HOME", str(PROJECT_ROOT / ".cache" / "huggingface"))

env_file = PROJECT_ROOT / ".env"
if env_file.is_file():
    for line in env_file.read_text(encoding="utf-8-sig").splitlines():
        name, separator, value = line.strip().partition("=")
        if separator and name.strip() in {
            "SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY", "MEDVERIFY_DB",
            "GEMINI_API_KEY", "FACT_CHECK_GEMINI_MODEL", "FACT_CHECK_LLM_BASE_URL",
            "FACT_CHECK_LLM_MODEL", "FACT_CHECK_LLM_API_KEY", "GOOGLE_FACTCHECK_API_KEY",
        }:
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            os.environ.setdefault(name.strip(), value)


def effective_gemini_key(website_key):
    return (website_key or "").strip() or os.environ.get("GEMINI_API_KEY", "").strip()
