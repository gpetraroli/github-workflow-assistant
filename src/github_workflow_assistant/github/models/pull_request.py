"""An open GitHub pull request."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PullRequest:
    """An open GitHub pull request."""

    number: int
    repository: str
    title: str
    body: str | None
    html_url: str
    head: str
    base: str
