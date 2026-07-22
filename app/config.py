from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = DATA_DIR / "logs"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # OpenAI
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_base_url: str = ""

    # SMTP
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = True

    owner_email: str = ""
    from_email: str = ""

    # CORS
    cors_origins: str = "http://localhost:3000"

    # Rate limiting, e.g. "5/10minutes"
    rate_limit: str = "5/10minutes"

    log_level: str = "INFO"
    environment: str = "development"

    # Database — SQLite by default (zero setup for local dev), point to a managed
    # Postgres (e.g. Neon free tier) in production via DATABASE_URL for real persistence.
    database_url: str = f"sqlite:///{(DATA_DIR / 'app.db').as_posix()}"

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()

DATA_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)
