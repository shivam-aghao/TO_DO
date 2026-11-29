import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

class Settings:
    SUPABASE_URL: str = os.getenv("SUPABASE_URL", "https://nbuicmpyqhfjcsxfndhf.supabase.co")
    SUPABASE_KEY: str = os.getenv("SUPABASE_KEY", "")
    SUPABASE_PUBLISHABLE_KEY: str = os.getenv("SUPABASE_PUBLISHABLE_KEY", "")
    SUPABASE_SECRET_KEY: str = os.getenv("SUPABASE_SECRET_KEY", "")
    SUPABASE_SERVICE_ROLE_KEY: str = os.getenv("SUPABASE_SERVICE_ROLE_KEY", os.getenv("SUPABASE_SECRET_KEY", ""))
    SUPABASE_JWKS_URL: str = os.getenv("SUPABASE_JWKS_URL", "")
    PORT: int = int(os.getenv("PORT", "8000"))
    HOST: str = os.getenv("HOST", "127.0.0.1")
    USER_NAME: str = os.getenv("USER_NAME", "Shivam")
    USER_EMAIL: str = os.getenv("USER_EMAIL", "shivamaghao0426@gmail.com")
    DEFAULT_USER_ID: str = os.getenv("DEFAULT_USER_ID", "436bf98c-0e24-49de-a83a-f9f8b3e4ea3c")
    DAILY_TARGET_TASKS: int = int(os.getenv("DAILY_TARGET_TASKS", "5"))
    STREAK_MIN_TASKS: int = int(os.getenv("STREAK_MIN_TASKS", "1"))
    STUDY_MIN_MINUTES_FOR_STREAK: int = int(os.getenv("STUDY_MIN_MINUTES_FOR_STREAK", "30"))
    WEEKLY_STUDY_TARGET_HOURS: float = float(os.getenv("WEEKLY_STUDY_TARGET_HOURS", "30.0"))
    DATA_DIR: Path = Path("/tmp/aira_data") if os.getenv("VERCEL") else (BASE_DIR / "data")

settings = Settings()
settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
