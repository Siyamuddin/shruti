from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SHRUTI_", env_file=ROOT / ".env", extra="ignore")

    data_dir: Path = ROOT / "data"
    frontend_dist: Path = ROOT / "frontend" / "dist"
    port: int = Field(default=8765, ge=1024, le=65535)
    scheduler_enabled: bool = True
    startup_refresh: bool = True
    refresh_minutes: int = Field(default=30, ge=5, le=1440)
    retention_days: int = Field(default=90, ge=7, le=3650)
    audio_cache_mb: int = Field(default=500, ge=1, le=50000)
    log_level: Literal["critical", "error", "warning", "info", "debug"] = "info"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "shruti.sqlite3"
