"""Error raised when the GitHub API returns an error response."""


class GitHubApiError(Exception):
    """Raised when the GitHub API returns an error response."""

    def __init__(self, status: int, message: str, url: str) -> None:
        self.status = status
        self.message = message
        self.url = url
        super().__init__(f"GitHub API request failed ({status}): {message}")
