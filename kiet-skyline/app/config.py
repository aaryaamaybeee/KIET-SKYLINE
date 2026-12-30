"""Central settings. Everything can be overridden with environment variables (see .env.example)."""
import os
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent


class Settings:
    DB_PATH = os.getenv("DB_PATH", str(BASE / "data" / "skyline.db"))
    KB_DIR = Path(os.getenv("KB_DIR", str(BASE / "data" / "kb")))
    MODEL_DIR = Path(os.getenv("MODEL_DIR", str(BASE / "ml" / "artifacts")))

    # --- auth ---
    JWT_SECRET = os.getenv("JWT_SECRET", "change-me-in-production-use-32+bytes-secret!")
    JWT_HOURS = int(os.getenv("JWT_HOURS", "12"))
    MAX_FAILED_LOGINS = int(os.getenv("MAX_FAILED_LOGINS", "5"))
    LOCK_MINUTES = int(os.getenv("LOCK_MINUTES", "15"))

    # --- free LLM (optional). none | groq | gemini | ollama ---
    LLM_PROVIDER = os.getenv("LLM_PROVIDER", "none").lower()
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
    GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
    OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
    LLM_TIMEOUT = int(os.getenv("LLM_TIMEOUT", "20"))

    # --- thresholds ---
    INTENT_MIN_CONF = float(os.getenv("INTENT_MIN_CONF", "0.40"))
    RAG_MIN_SCORE = float(os.getenv("RAG_MIN_SCORE", "0.12"))
    RAG_TOP_K = int(os.getenv("RAG_TOP_K", "3"))

    AUTO_SEED = os.getenv("AUTO_SEED", "1") == "1"
    CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",")]
    HELPDESK_PHONE = os.getenv("HELPDESK_PHONE", "+91-7949335337")
    HELPDESK_EMAIL = os.getenv("HELPDESK_EMAIL", "admissions@kiet.edu")


settings = Settings()
