"""GitHub REST API client."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

from github_workflow_assistant.github.exceptions import GitHubApiError
from github_workflow_assistant.github.models import Issue

_API_ROOT = "https://api.github.com"
_PER_PAGE = 100
_TIMEOUT_SECONDS = 30


class GitHubClient:
    """Client for reading a repository and commenting on its issues."""

    def __init__(self, token: str) -> None:
        if not token or not token.strip():
            raise ValueError("token must be a non-empty GitHub token")
        self._token = token

    def fetch_open_issues(self, repository: str, tag: str | None = None) -> list[Issue]:
        """Return every open issue in a repository, excluding pull requests.

        ``tag`` is a GitHub label. When it is set, only issues with that label
        are returned.
        """
        owner, name = self._parse_repository(repository)
        repository_name = f"{owner}/{name}"
        params: dict[str, str | int] = {
            "state": "open",
            "per_page": _PER_PAGE,
            "page": 1,
        }
        if tag and tag.strip():
            params["labels"] = tag.strip()
        query = urllib.parse.urlencode(params)
        url = (
            f"{_API_ROOT}/repos/{urllib.parse.quote(owner)}/"
            f"{urllib.parse.quote(name)}/issues?{query}"
        )

        issues: list[Issue] = []
        while url is not None:
            payload, next_url = self._get_json(url)
            if not isinstance(payload, list):
                raise GitHubApiError(200, "expected a list of issues", url)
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
        if not solution or not solution.strip():
            raise ValueError("solution must be non-empty")
        if not remove_tag.strip() or not add_tag.strip():
            raise ValueError("remove_tag and add_tag must be non-empty")
        if remove_tag.strip() == add_tag.strip():
            raise ValueError("remove_tag and add_tag must be different")

        owner, name = self._parse_repository(issue.repository)
        issue_url = (
            f"{_API_ROOT}/repos/{urllib.parse.quote(owner)}/"
            f"{urllib.parse.quote(name)}/issues/{issue.number}"
        )
        self._request_json(
            f"{issue_url}/comments",
            method="POST",
            payload={"body": solution},
        )
        self._request_json(
            f"{issue_url}/labels",
            method="POST",
            payload={"labels": [add_tag.strip()]},
        )
        self._request_json(
            f"{issue_url}/labels/{urllib.parse.quote(remove_tag.strip(), safe='')}",
            method="DELETE",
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

        owner, separator, name = value.partition("/")
        if not separator or not owner or not name or "/" in name:
            raise ValueError(
                "repository must be 'owner/name', for example 'octocat/Hello-World'"
            )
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
        try:
            with urllib.request.urlopen(request, timeout=_TIMEOUT_SECONDS) as response:
                body = response.read()
                parsed = json.loads(body) if body else None
                return parsed, self._next_url(response.headers.get("Link"))
        except urllib.error.HTTPError as error:
            raise GitHubApiError(error.code, self._error_message(error), url) from error
        except urllib.error.URLError as error:
            raise GitHubApiError(0, str(error.reason), url) from error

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
    def _error_message(error: urllib.error.HTTPError) -> str:
        raw = error.read().decode("utf-8", errors="replace").strip()
        if not raw:
            return error.reason or "request failed"
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            return raw
        if isinstance(payload, dict):
            message = payload.get("message")
            if isinstance(message, str) and message:
                return message
        return raw

    @staticmethod
    def _to_issue(item: object, repository: str) -> Issue:
        if not isinstance(item, dict):
            raise GitHubApiError(200, "expected each issue to be an object", _API_ROOT)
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
