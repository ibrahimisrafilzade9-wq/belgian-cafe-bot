"""Bütün ayarlar mühit dəyişənlərindən (.env) oxunur. Heç bir sirr kodda yazılmır."""
import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv()


def _parse_ids(raw: str) -> set[int]:
    result: set[int] = set()
    for part in raw.replace(" ", "").split(","):
        if part.lstrip("-").isdigit():
            result.add(int(part))
    return result


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    supabase_url: str = field(default_factory=lambda: os.getenv("SUPABASE_URL", ""))
    supabase_key: str = field(default_factory=lambda: os.getenv("SUPABASE_SERVICE_ROLE_KEY", ""))
    openai_api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    openai_model: str = field(default_factory=lambda: os.getenv("OPENAI_MODEL", "gpt-4o-mini"))
    business_id: str = field(default_factory=lambda: os.getenv("BUSINESS_ID", ""))
    admin_bot_token: str = field(default_factory=lambda: os.getenv("ADMIN_BOT_TOKEN", ""))
    admin_ids: set[int] = field(default_factory=lambda: _parse_ids(os.getenv("ADMIN_TELEGRAM_IDS", "")))
    api_key: str = field(default_factory=lambda: os.getenv("ADMIN_API_KEY", ""))
    timezone: str = field(default_factory=lambda: os.getenv("TZ_NAME", "Asia/Baku"))
    daily_summary_time: str = field(default_factory=lambda: os.getenv("DAILY_SUMMARY_TIME", "22:00"))
    notify_interval: int = field(default_factory=lambda: _int("NOTIFY_INTERVAL_SECONDS", 10))
    rate_limit_per_minute: int = field(default_factory=lambda: _int("RATE_LIMIT_PER_MINUTE", 10))
    max_history: int = 12

    def missing_required(self) -> list[str]:
        required = {
            "SUPABASE_URL": self.supabase_url,
            "SUPABASE_SERVICE_ROLE_KEY": self.supabase_key,
            "OPENAI_API_KEY": self.openai_api_key,
            "BUSINESS_ID": self.business_id,
        }
        return [name for name, value in required.items() if not value]

    @property
    def admin_bot_enabled(self) -> bool:
        return bool(self.admin_bot_token and self.admin_ids)


settings = Settings()
