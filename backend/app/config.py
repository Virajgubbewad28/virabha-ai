from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parent.parent / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Virabha AI — Intelligent Swing Trading & Equity Co-Pilot"
    app_version: str = "1.0.0"

    # AI Layer (Primary: Gemini, Failover: Groq)
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    # Market Data
    upstox_analytics_token: str = ""
    nse_mcp_bhavcopy_url: str = "https://mcp.nseindia.in/bhavcopy/cm/mcp"
    nse_mcp_cmmkt_url: str = "https://mcp.nseindia.in/cmmkt/mcp"

    # Automation & Alerts
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    n8n_webhook_url: str = "http://localhost:5678/webhook/virabha-trade-plan"

    # Deterministic Risk Guardrails (Video 6)
    min_risk_pct: float = 0.5
    max_risk_pct: float = 2.0
    default_capital_inr: float = 100000.0
    default_risk_pct: float = 1.5

    # Cloud Database & CORS
    database_url: str = ""
    frontend_url: str = ""

    # Local cache directory
    cache_dir: Path = Path(__file__).resolve().parent.parent / ".cache"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.cache_dir.mkdir(parents=True, exist_ok=True)
    return settings