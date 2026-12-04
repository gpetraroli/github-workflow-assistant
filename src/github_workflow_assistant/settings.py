"""Load workflow labels and the GitHub token from settings.yaml."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True, slots=True)
class Settings:
    """Values read from settings.yaml."""

    github_token: str
    ai_ready_for_analysis: str
    human_ready_for_solution_review: str
    ai_ready_for_development: str
    ai_ready_for_review: str
    human_ready_for_review: str
    base_branch: str


def load_settings(path: Path | None = None) -> Settings:
    """Return the token and workflow labels from ``settings.yaml``."""
    file = path or Path("settings.yaml")
    with file.open(encoding="utf-8") as handle:
        loaded = yaml.safe_load(handle)

    return Settings(
        github_token=loaded["github_token"],
        ai_ready_for_analysis=loaded["ai_ready_for_analysis"],
        human_ready_for_solution_review=loaded["human_ready_for_solution_review"],
        ai_ready_for_development=loaded["ai_ready_for_development"],
        ai_ready_for_review=loaded["ai_ready_for_review"],
        human_ready_for_review=loaded["human_ready_for_review"],
        base_branch=loaded["base_branch"],
    )
