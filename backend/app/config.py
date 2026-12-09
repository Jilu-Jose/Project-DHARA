from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_SECRET = "change-me-in-production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_version: str = "1.0.0"
    demo_mode: bool = False          # DEMO_MODE=true  → synthetic data, no live feeds
    database_url: str = "sqlite:///./dhara.db"
    secret_key: str = DEFAULT_SECRET
    access_token_minutes: int = 480
    cors_origins: str = "http://localhost:5173,http://localhost:8080"
    model_dir: str = "../models/current"        # contains model_bundle.json and metrics.json
    geojson_path: str = ""                      # path to real HydroBASINS sub-basin GeoJSON
    scheduler_enabled: bool = False
    schedule_hours_ist: str = "0,12"            # issue times (IST hours)
    watch_threshold: float = 0.25               # used when no bundle; set by cost-loss analysis
    warning_threshold: float = 0.50
    soil_dry_pct: float = 32.0
    soil_trigger_pct: float = 75.0
    runoff_watch_pct: float = 75.0
    runoff_severe_pct: float = 90.0
    # users (set ADMIN_EMAIL / ADMIN_PASSWORD)
    admin_email: str = "admin@dhara.local"
    admin_password: str = "dhara-demo-2024!"   # overridden by ADMIN_PASSWORD env var
    # dispatch channels
    sender_id: str = "dhara@localhost"
    webhook_url: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    email_recipients: str = ""                  # comma separated
    sms_gateway_url: str = ""                   # HTTP gateway accepting JSON {"to": [...], "text": "..."}
    sms_recipients: str = ""

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def geojson_file(self) -> Path | None:
        return Path(self.geojson_path) if self.geojson_path else None

    @property
    def model_path(self) -> Path:
        return Path(self.model_dir)


@lru_cache
def get_settings() -> Settings:
    return Settings()
