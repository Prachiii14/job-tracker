"""Settings, read from environment variables (and a local .env file if python-dotenv is installed)."""
import os
import secrets

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # python-dotenv is optional
    pass

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./jobtracker.db")

# In production set SECRET_KEY. Without it a random key is used, which means
# every user is logged out whenever the server restarts.
SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_hex(32)
ACCESS_TOKEN_MINUTES = int(os.getenv("ACCESS_TOKEN_MINUTES", "1440"))

CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()]

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
# Model names get retired over time; override this in .env if Google says it is gone.
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
