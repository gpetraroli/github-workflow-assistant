"""GitHub REST API client."""

from __future__ import annotations

import json
import urllib.parse
import urllib.request

from github_workflow_assistant.github.models import Issue, PullRequest

_API_ROOT = "https://api.github.com"
_PER_PAGE = 100
_TIMEOUT_SECONDS = 30


class GitHubClient:
    """Client for reading a repository and commenting on its issues."""

    def __init__(self, token: str) -> None:
        self._token = token

    def fetch_open_issues_by_tag(self, repository: str, tag: str) -> list[Issue]:
        """Return open issues with ``tag``, excluding pull requests."""
        query = urllib.parse.urlencode(
            {"state": "open", "per_page": _PER_PAGE, "labels": tag}
        )
        url = f"{self._repo(repository)}/issues?{query}"
        return [
            _to_issue(item, repository)
            for page in self._pages(url)
            for item in page
            if "pull_request" not in item
        ]

    def fetch_open_pull_requests_by_tag(self, repository: str, tag: str) -> list[PullRequest]:
        """Return open pull requests with ``tag``.

        The issues list supplies the numbers. Each pull request is then loaded
        so the head branch is known.
        """
        query = urllib.parse.urlencode(
            {"state": "open", "per_page": _PER_PAGE, "labels": tag}
        )
        url = f"{self._repo(repository)}/issues?{query}"
        numbers = [
            item["number"]
            for page in self._pages(url)
            for item in page
            if "pull_request" in item
        ]
        return [self._fetch_pull_request(repository, number) for number in numbers]

    def post_solution(
        self,
        issue: Issue,
        solution: str,
        *,
        remove_tag: str,
        add_tag: str,
    ) -> None:
        """Comment on an issue, add ``add_tag``, and remove ``remove_tag``."""
        self._request(
            f"{self._issue(issue)}/comments",
            method="POST",
            payload={"body": solution},
        )
        self.add_label(issue.repository, issue.number, add_tag)
        self.remove_label(issue.repository, issue.number, remove_tag)

    def fetch_comments(self, issue: Issue) -> list[str]:
        """Return the comment bodies on an issue, oldest first."""
        query = urllib.parse.urlencode({"per_page": _PER_PAGE})
        url = f"{self._issue(issue)}/comments?{query}"
        return [item["body"] for page in self._pages(url) for item in page if item.get("body")]

    def create_pull_request(
        self,
        repository: str,
        *,
        title: str,
        body: str,
        head: str,
        base: str,
        label: str,
    ) -> str:
        """Open a pull request and add ``label`` to it. Return the pull request URL."""
        payload, _ = self._request(
            f"{self._repo(repository)}/pulls",
            method="POST",
            payload={"title": title, "body": body, "head": head, "base": base},
        )
        self.add_label(repository, payload["number"], label)
        return payload["html_url"]

    def publish_review(self, repository: str, number: int, body: str) -> None:
        """Post a comment review on a pull request. It does not approve or request changes."""
        self._request(
            f"{self._repo(repository)}/pulls/{number}/reviews",
            method="POST",
            payload={"body": body, "event": "COMMENT"},
        )

    def add_label(self, repository: str, number: int, label: str) -> None:
        """Add a label to an issue or pull request."""
        self._request(
            f"{self._repo(repository)}/issues/{number}/labels",
            method="POST",
            payload={"labels": [label]},
        )

    def remove_label(self, repository: str, number: int, label: str) -> None:
        """Remove a label from an issue or pull request."""
        name = urllib.parse.quote(label, safe="")
        self._request(
            f"{self._repo(repository)}/issues/{number}/labels/{name}",
            method="DELETE",
        )

    def _fetch_pull_request(self, repository: str, number: int) -> PullRequest:
        payload, _ = self._request(f"{self._repo(repository)}/pulls/{number}")
        return _to_pull_request(payload, repository)

    def _repo(self, repository: str) -> str:
        owner, name = repository.split("/", maxsplit=1)
        return f"{_API_ROOT}/repos/{owner}/{name}"

    def _issue(self, issue: Issue) -> str:
        return f"{self._repo(issue.repository)}/issues/{issue.number}"

    def _pages(self, url: str | None) -> list[list]:
        pages = []
        while url is not None:
            payload, url = self._request(url)
            pages.append(payload)
        return pages

    def _request(
        self,
        url: str,
        *,
        method: str = "GET",
        payload: dict[str, object] | None = None,
    ) -> tuple[object, str | None]:
        data = None if payload is None else json.dumps(payload).encode()
        headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {self._token}",
            "User-Agent": "github-workflow-assistant",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if data is not None:
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        with urllib.request.urlopen(request, timeout=_TIMEOUT_SECONDS) as response:
            body = response.read()
            parsed = json.loads(body) if body else None
            return parsed, _next_url(response.headers.get("Link"))


def _next_url(link_header: str | None) -> str | None:
    if not link_header:
        return None
    for part in link_header.split(","):
        if 'rel="next"' not in part:
            continue
        return part.split(";", maxsplit=1)[0].strip()[1:-1]
    return None


def _to_issue(item: dict, repository: str) -> Issue:
    user = item.get("user") or {}
    return Issue(
        number=item["number"],
        repository=repository,
        title=item.get("title") or "",
        body=item.get("body"),
        html_url=item.get("html_url") or "",
        author=user.get("login"),
        labels=tuple(label["name"] for label in item.get("labels", [])),
        created_at=item.get("created_at") or "",
        updated_at=item.get("updated_at") or "",
        comments=item.get("comments") or 0,
    )


def _to_pull_request(item: dict, repository: str) -> PullRequest:
    return PullRequest(
        number=item["number"],
        repository=repository,
        title=item.get("title") or "",
        body=item.get("body"),
        html_url=item.get("html_url") or "",
        head=item["head"]["ref"],
        base=item["base"]["ref"],
    )
