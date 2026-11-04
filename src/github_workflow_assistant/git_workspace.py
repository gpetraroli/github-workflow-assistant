"""Git commands for implementing an issue from a base branch."""

from __future__ import annotations

import os
import subprocess


class GitWorkspace:
    """A local checkout where an issue is implemented and pushed."""

    def __init__(self, path: str) -> None:
        if not path or not os.path.isdir(path):
            raise ValueError(f"workspace must be an existing directory: {path}")
        self._path = path

    def start_issue_branch(self, issue_number: int, base_branch: str) -> str:
        """Check out ``base_branch`` at origin and create a branch for the issue.

        The commands are ``git fetch origin``, ``git checkout <base>``,
        ``git merge --ff-only origin/<base>``, then ``git checkout -b``.
        """
        branch = f"issue-{issue_number}"
        self._run(["git", "fetch", "origin"])
        checkout = self._run(["git", "checkout", base_branch], check=False)
        if checkout.returncode != 0:
            self._run(["git", "checkout", "--track", f"origin/{base_branch}"])
        self._run(["git", "merge", "--ff-only", f"origin/{base_branch}"])
        self._run(["git", "checkout", "-b", branch])
        return branch

    def has_commits_since(self, base_branch: str) -> bool:
        result = self._run(
            ["git", "rev-list", "--count", f"{base_branch}..HEAD"],
            capture=True,
        )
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
        check: bool = True,
        capture: bool = False,
        env: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            args,
            cwd=self._path,
            check=False,
            capture_output=capture or not check,
            text=True,
            env=env,
        )
        if check and result.returncode != 0:
            detail = (result.stderr or result.stdout).strip()
            message = " ".join(args)
            if detail:
                message = f"{message}: {detail}"
            raise RuntimeError(message)
        return result
