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
    ready_for_development: str
    ready_for_review: str
    base_branch: str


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
            "ready_for_solution_review, ready_for_development, ready_for_review, "
            "and base_branch"
        )

    ready_for_analysis = _required_text(
        loaded.get("ready_for_analysis"), "ready_for_analysis"
    )
    ready_for_solution_review = _required_text(
        loaded.get("ready_for_solution_review"), "ready_for_solution_review"
    )
    ready_for_development = _required_text(
        loaded.get("ready_for_development"), "ready_for_development"
    )
    ready_for_review = _required_text(loaded.get("ready_for_review"), "ready_for_review")
    base_branch = _required_branch(loaded.get("base_branch"))
    _require_different(
        "ready_for_analysis",
        ready_for_analysis,
        "ready_for_solution_review",
        ready_for_solution_review,
    )
    _require_different(
        "ready_for_development",
        ready_for_development,
        "ready_for_review",
        ready_for_review,
    )

    return Settings(
        github_token=_required_text(loaded.get("github_token"), "github_token"),
        ready_for_analysis=ready_for_analysis,
        ready_for_solution_review=ready_for_solution_review,
        ready_for_development=ready_for_development,
        ready_for_review=ready_for_review,
        base_branch=base_branch,
    )


def _require_different(
    first_key: str, first: str, second_key: str, second: str
) -> None:
    if first == second:
        raise ValueError(
            f"{first_key} and {second_key} in settings.yaml must be different"
        )


def _required_branch(value: object) -> str:
    branch = _required_text(value, "base_branch")
    if any(character.isspace() for character in branch) or ".." in branch:
        raise ValueError("base_branch in settings.yaml must be a branch name")
    return branch


def _required_text(value: object, key: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} in settings.yaml must be a non-empty string")
    return value.strip()
