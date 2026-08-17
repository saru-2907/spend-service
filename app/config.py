# pyrefly: ignore [missing-import]
from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql://postgres:postgres@localhost:5432/spend_analytics_db"
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # Internal validation key
    INTERNAL_TOKEN: str = "your_secure_pre_shared_secret_key"
    
    # AI/ML Configuration keys (optional addon)
    AI_ENABLED: bool = False
    LLM_API_KEY: Optional[str] = None
    LLM_API_URL: str = "https://generativelanguage.googleapis.com"
    
    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()
