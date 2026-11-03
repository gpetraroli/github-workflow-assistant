"""An open GitHub issue."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Issue:
    """An open GitHub issue, excluding pull requests."""

    number: int
    repository: str
    title: str
    body: str | None
    html_url: str
    author: str | None
    labels: tuple[str, ...]
    created_at: str
    updated_at: str
    comments: int
