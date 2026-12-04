"""Git commands for implementing an issue and checking out a pull request branch."""

from __future__ import annotations

import os
import re
import subprocess
from collections.abc import Callable


def _branch_name(issue_number: int, issue_title: str) -> str:
    """Return ``<number>-<slug>``, for example ``1-add-expiration-date-to-the-todo``."""
    slug = re.sub(r"[^a-z0-9]+", "-", issue_title.lower()).strip("-")
    if not slug:
        return str(issue_number)
    return f"{issue_number}-{slug}"


class GitWorkspace:
    """A local checkout where an issue is implemented and a pull request branch is checked out."""

    def __init__(
        self, path: str, *, on_output: Callable[[str], None] | None = None
    ) -> None:
        self._path = path
        self._on_output = on_output

    def start_issue_branch(
        self, issue_number: int, issue_title: str, base_branch: str
    ) -> str:
        """Check out ``base_branch`` at origin and create a branch for the issue.

        The branch is ``<number>-<slugified title>``. The commands are
        ``git fetch origin``, ``git checkout <base>``,
        ``git merge --ff-only origin/<base>``, then ``git checkout -b``.
        """
        branch = _branch_name(issue_number, issue_title)
        self._run(["git", "fetch", "origin"])
        self._run(["git", "checkout", base_branch])
        self._run(["git", "merge", "--ff-only", f"origin/{base_branch}"])
        self._run(["git", "checkout", "-b", branch])
        return branch

    def checkout_remote_branch(self, branch: str) -> None:
        """Fetch ``branch`` from origin and check it out.

        The commands are ``git fetch origin <branch>`` then
        ``git checkout -B <branch> origin/<branch>``.
        """
        self._run(["git", "fetch", "origin", branch])
        self._run(["git", "checkout", "-B", branch, f"origin/{branch}"])

    def has_commits_since(self, base_branch: str) -> bool:
        result = self._run(["git", "rev-list", "--count", f"{base_branch}..HEAD"])
        return int(result.stdout.strip() or "0") > 0

    def push(self, branch: str, token: str) -> None:
        """Push ``branch`` to origin, authenticating HTTPS remotes with ``token``."""
        env = os.environ.copy()
        env["GIT_CONFIG_COUNT"] = "1"
        env["GIT_CONFIG_KEY_0"] = "http.extraHeader"
        env["GIT_CONFIG_VALUE_0"] = f"AUTHORIZATION: bearer {token}"
        self._run(["git", "push", "--set-upstream", "origin", branch], env=env)

    def _run(
        self,
        args: list[str],
        *,
        env: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        try:
            result = subprocess.run(
                args,
                cwd=self._path,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=env,
                check=True,
            )
        except subprocess.CalledProcessError as error:
            self._emit(error.stdout)
            self._emit(error.stderr)
            raise
        self._emit(result.stdout)
        self._emit(result.stderr)
        return result

    def _emit(self, text: str | None) -> None:
        if self._on_output is None or not text:
            return
        for line in text.splitlines():
            if line:
                self._on_output(line)
