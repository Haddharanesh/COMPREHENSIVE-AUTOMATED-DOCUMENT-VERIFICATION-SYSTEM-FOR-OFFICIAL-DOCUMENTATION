"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Document Analysis API"
    debug: bool = False
    secret_key: str = "change-me-in-production-use-a-long-random-string"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24

    database_url: str = (
        f"sqlite:///{(BASE_DIR / 'storage' / 'app.db').as_posix()}"
    )

    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    @property
    def sqlalchemy_database_url(self) -> str:
        """Normalize common DB URLs for SQLAlchemy drivers."""
        url = self.database_url.strip()
        if url.startswith("mysql://"):
            return "mysql+pymysql://" + url[len("mysql://") :]
        if url.startswith("postgres://"):
            return "postgresql+psycopg2://" + url[len("postgres://") :]
        if url.startswith("postgresql://") and "+psycopg2" not in url:
            return "postgresql+psycopg2://" + url[len("postgresql://") :]
        return url

    upload_dir: Path = BASE_DIR / "storage" / "uploads"
    processed_dir: Path = BASE_DIR / "storage" / "processed"
    reports_dir: Path = BASE_DIR / "storage" / "reports"
    models_dir: Path = BASE_DIR / "trained_models"

    max_upload_size_mb: int = 15
    allowed_extensions: str = "jpg,jpeg,png,pdf"
    document_retention_days: int = 30

    encryption_key: str = "change-me-32-byte-key-for-fernet!!"
    ocr_languages: str = "en"
    use_gpu: bool = False

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def allowed_extensions_list(self) -> List[str]:
        return [e.strip().lower() for e in self.allowed_extensions.split(",") if e.strip()]

    def ensure_directories(self) -> None:
        for path in (
            self.upload_dir,
            self.processed_dir,
            self.reports_dir,
            self.models_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_directories()
    return settings


settings = get_settings()
