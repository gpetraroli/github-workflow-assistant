"""Load workflow labels and the GitHub token from settings.yaml."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True, slots=True)
class Settings:
    """Values read from settings.yaml."""

    github_token: str
    ready_for_analysis: str
    ready_for_solution_review: str


def load_settings(path: Path | None = None) -> Settings:
    """Return the token and workflow labels from ``settings.yaml``."""
    file = path or Path("settings.yaml")
    if not file.is_file():
        raise ValueError("settings.yaml is missing")

    with file.open(encoding="utf-8") as handle:
        loaded = yaml.safe_load(handle)

    if not isinstance(loaded, dict):
        raise ValueError(
            "settings.yaml must contain github_token, ready_for_analysis, "
            "and ready_for_solution_review"
        )

    ready_for_analysis = _required_text(
        loaded.get("ready_for_analysis"), "ready_for_analysis"
    )
    ready_for_solution_review = _required_text(
        loaded.get("ready_for_solution_review"), "ready_for_solution_review"
    )
    if ready_for_analysis == ready_for_solution_review:
        raise ValueError(
            "ready_for_analysis and ready_for_solution_review in settings.yaml "
            "must be different"
        )

    return Settings(
        github_token=_required_text(loaded.get("github_token"), "github_token"),
        ready_for_analysis=ready_for_analysis,
        ready_for_solution_review=ready_for_solution_review,
    )


def _required_text(value: object, key: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} in settings.yaml must be a non-empty string")
    return value.strip()
