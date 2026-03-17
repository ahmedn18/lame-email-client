from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

class ConfigError(ValueError):
    """Raised when required configuration values are missing or invalid."""


@dataclass(frozen=True)
class SMTPSettings:
    host: str
    port: int


@dataclass(frozen=True)
class IMAPSettings:
    host: str
    port: int


def load_env_file(path: str = ".env") -> None:
    load_dotenv()

def _required_value(raw_value: str | None, env_name: str, label: str) -> str:
    if raw_value is None or not raw_value.strip():
        raise ConfigError(
            f"{label} is required. Set {env_name} in .env or pass it as a CLI argument."
        )
    return raw_value.strip()


def resolve_required(cli_value: str | None, env_name: str, label: str) -> str:
    if cli_value is not None and cli_value.strip():
        return cli_value.strip()
    return _required_value(os.getenv(env_name), env_name, label)


def resolve_port(cli_value: int | None, env_name: str, label: str) -> int:
    if cli_value is not None:
        return cli_value

    raw_value = _required_value(os.getenv(env_name), env_name, label)
    try:
        return int(raw_value)
    except ValueError as exc:
        raise ConfigError(f"{label} must be a valid integer, got {raw_value!r}.") from exc
