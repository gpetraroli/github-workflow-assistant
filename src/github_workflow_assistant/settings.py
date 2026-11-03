"""Load tag and GitHub token from settings.yaml."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True, slots=True)
class Settings:
    """Values read from settings.yaml."""

    github_token: str
    tag: str | None


def load_settings(path: Path | None = None) -> Settings:
    """Return the tag and GitHub token from ``settings.yaml``."""
    file = path or Path("settings.yaml")
    if not file.is_file():
        raise ValueError("settings.yaml is missing")

    with file.open(encoding="utf-8") as handle:
        loaded = yaml.safe_load(handle)

    if not isinstance(loaded, dict):
        raise ValueError("settings.yaml must contain github_token and tag")

    github_token = _optional_text(loaded.get("github_token"), "github_token")
    if github_token is None:
        raise ValueError("github_token in settings.yaml must be a non-empty string")

    return Settings(
        github_token=github_token,
        tag=_optional_text(loaded.get("tag"), "tag"),
    )


def _optional_text(value: object, key: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{key} in settings.yaml must be a string")
    text = value.strip()
    return text or None
