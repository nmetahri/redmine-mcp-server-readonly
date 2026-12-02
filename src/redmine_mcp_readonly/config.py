"""Settings read from environment variables."""

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

DEFAULT_ATTACHMENTS_DIR = Path.home() / ".cache" / "redmine-mcp-readonly" / "attachments"
DEFAULT_TIMEOUT_SECONDS = 30.0
ALLOWED_URL_SCHEMES = ("https", "http")


class ConfigurationError(Exception):
    """Raised when a required setting is missing or invalid."""


@dataclass(frozen=True)
class Settings:
    redmine_url: str
    api_key: str
    attachments_dir: Path
    timeout_seconds: float


def load_settings() -> Settings:
    return Settings(
        redmine_url=_read_redmine_url(),
        api_key=_read_required("REDMINE_API_KEY"),
        attachments_dir=Path(os.getenv("REDMINE_ATTACHMENTS_DIR", str(DEFAULT_ATTACHMENTS_DIR))),
        timeout_seconds=_read_timeout(),
    )


def _read_timeout() -> float:
    raw_value = os.getenv("REDMINE_TIMEOUT", str(DEFAULT_TIMEOUT_SECONDS))
    try:
        timeout = float(raw_value)
    except ValueError as error:
        raise ConfigurationError(f"REDMINE_TIMEOUT must be a number, got {raw_value!r}.") from error
    if timeout <= 0:
        raise ConfigurationError("REDMINE_TIMEOUT must be positive.")
    return timeout


def _read_required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise ConfigurationError(f"{name} is not set.")
    return value


def _read_redmine_url() -> str:
    url = _read_required("REDMINE_URL").rstrip("/")
    parts = urlsplit(url)
    if parts.scheme not in ALLOWED_URL_SCHEMES or not parts.netloc:
        raise ConfigurationError(f"REDMINE_URL must be an http(s) URL, got {url!r}.")
    return url
