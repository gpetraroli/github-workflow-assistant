"""GitHub REST API client."""

from __future__ import annotations

import json
import urllib.parse
import urllib.request

from github_workflow_assistant.github.models import Issue

_API_ROOT = "https://api.github.com"
_PER_PAGE = 100
_TIMEOUT_SECONDS = 30


class GitHubClient:
    """Client for reading a repository and commenting on its issues."""

    def __init__(self, token: str) -> None:
        self._token = token

    def fetch_open_issues_by_tag(self, repository: str, tag: str) -> list[Issue]:
        """Return open issues with ``tag``, excluding pull requests."""
        owner, name = self._parse_repository(repository)
        repository_name = f"{owner}/{name}"
        params: dict[str, str | int] = {
            "state": "open",
            "per_page": _PER_PAGE,
            "page": 1,
            "labels": tag.strip(),
        }
        query = urllib.parse.urlencode(params)
        url = (
            f"{_API_ROOT}/repos/{urllib.parse.quote(owner)}/"
            f"{urllib.parse.quote(name)}/issues?{query}"
        )

        issues: list[Issue] = []
        while url is not None:
            payload, next_url = self._get_json(url)
            issues.extend(
                self._to_issue(item, repository_name)
                for item in payload
                if "pull_request" not in item
            )
            url = next_url
        return issues

    def post_solution(
        self,
        issue: Issue,
        solution: str,
        *,
        remove_tag: str,
        add_tag: str,
    ) -> None:
        """Comment on an issue, add ``add_tag``, and remove ``remove_tag``."""
        self._request_json(
            f"{self._issue_url(issue.repository, issue.number)}/comments",
            method="POST",
            payload={"body": solution},
        )
        self.add_label(issue.repository, issue.number, add_tag)
        self.remove_label(issue.repository, issue.number, remove_tag)

    def fetch_comments(self, issue: Issue) -> list[str]:
        """Return the comment bodies on an issue, oldest first."""
        query = urllib.parse.urlencode({"per_page": _PER_PAGE, "page": 1})
        url: str | None = (
            f"{self._issue_url(issue.repository, issue.number)}/comments?{query}"
        )
        comments: list[str] = []
        while url is not None:
            payload, next_url = self._get_json(url)
            comments.extend(
                item["body"]
                for item in payload
                if isinstance(item, dict) and isinstance(item.get("body"), str)
            )
            url = next_url
        return comments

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
        owner, name = self._parse_repository(repository)
        url = (
            f"{_API_ROOT}/repos/{urllib.parse.quote(owner)}/"
            f"{urllib.parse.quote(name)}/pulls"
        )
        payload, _ = self._request_json(
            url,
            method="POST",
            payload={"title": title, "body": body, "head": head, "base": base},
        )
        self.add_label(repository, payload["number"], label)
        return payload["html_url"]

    def add_label(self, repository: str, number: int, label: str) -> None:
        """Add a label to an issue or pull request."""
        self._request_json(
            f"{self._issue_url(repository, number)}/labels",
            method="POST",
            payload={"labels": [label.strip()]},
        )

    def remove_label(self, repository: str, number: int, label: str) -> None:
        """Remove a label from an issue or pull request."""
        name = urllib.parse.quote(label.strip(), safe="")
        self._request_json(
            f"{self._issue_url(repository, number)}/labels/{name}",
            method="DELETE",
        )

    def _issue_url(self, repository: str, number: int) -> str:
        owner, name = self._parse_repository(repository)
        return (
            f"{_API_ROOT}/repos/{urllib.parse.quote(owner)}/"
            f"{urllib.parse.quote(name)}/issues/{number}"
        )

    @staticmethod
    def _parse_repository(repository: str) -> tuple[str, str]:
        value = repository.strip().removesuffix(".git").strip("/")
        if value.startswith("https://github.com/"):
            value = value.removeprefix("https://github.com/")
        elif value.startswith("http://github.com/"):
            value = value.removeprefix("http://github.com/")
        elif value.startswith("git@github.com:"):
            value = value.removeprefix("git@github.com:")

        owner, _, name = value.partition("/")
        return owner, name

    def _get_json(self, url: str) -> tuple[object, str | None]:
        return self._request_json(url)

    def _request_json(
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
            return parsed, self._next_url(response.headers.get("Link"))

    @staticmethod
    def _next_url(link_header: str | None) -> str | None:
        if not link_header:
            return None
        for part in link_header.split(","):
            segments = [segment.strip() for segment in part.split(";")]
            if not segments or not segments[0].startswith("<"):
                continue
            url = segments[0][1:-1]
            for segment in segments[1:]:
                key, _, value = segment.partition("=")
                if key.strip() == "rel" and value.strip().strip('"') == "next":
                    return url
        return None

    @staticmethod
    def _to_issue(item: object, repository: str) -> Issue:
        user = item.get("user")
        author = user.get("login") if isinstance(user, dict) else None
        labels = tuple(
            label["name"]
            for label in item.get("labels", [])
            if isinstance(label, dict) and isinstance(label.get("name"), str)
        )
        body = item.get("body")
        return Issue(
            number=int(item["number"]),
            repository=repository,
            title=str(item.get("title") or ""),
            body=body if isinstance(body, str) else None,
            html_url=str(item.get("html_url") or ""),
            author=author if isinstance(author, str) else None,
            labels=labels,
            created_at=str(item.get("created_at") or ""),
            updated_at=str(item.get("updated_at") or ""),
            comments=int(item.get("comments") or 0),
        )
