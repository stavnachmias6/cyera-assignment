"""Test configuration, read from environment variables (or a local .env file)."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError(f"Environment variable {name} must be an integer, got {raw!r}") from exc


@dataclass(frozen=True)
class Settings:
    base_url: str
    username: str
    password: str
    default_timeout_ms: int
    scan_timeout_ms: int
    remediation_timeout_ms: int


settings = Settings(
    base_url=os.getenv("BASE_URL", "http://localhost:3000").rstrip("/"),
    # Not "USERNAME": Windows always defines that variable for the OS user.
    username=os.getenv("DSPM_USERNAME", "admin"),
    password=os.getenv("DSPM_PASSWORD", "Aa123456"),
    default_timeout_ms=_int_env("DEFAULT_TIMEOUT_MS", 10_000),
    scan_timeout_ms=_int_env("SCAN_TIMEOUT_MS", 60_000),
    remediation_timeout_ms=_int_env("REMEDIATION_TIMEOUT_MS", 150_000),
)
