"""Ask Claude Code to review a pull request."""

from __future__ import annotations

import os
import subprocess

from github_workflow_assistant.github.models import PullRequest


def review_pull_request(pull_request: PullRequest, workspace: str) -> str | None:
    """Return Claude's review of ``pull_request``, or None when the run fails.

    The review is the process stdout. Claude does not post to GitHub. A
    non-zero exit or an empty reply prints a failure and returns None.
    """
    prompt = _prompt(pull_request)
    result = subprocess.run(
        [
            "claude",
            "-p",
            prompt,
            "--permission-mode",
            "bypassPermissions",
            "--output-format",
            "text",
        ],
        cwd=workspace,
        env=os.environ.copy(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    review = result.stdout.decode().strip()
    if result.returncode != 0 or not review:
        detail = result.stderr.decode().strip()
        if result.returncode != 0:
            message = detail or f"exit {result.returncode}"
        else:
            message = "Claude wrote an empty review"
        print(f"Review failed for #{pull_request.number}: {message}")
        return None
    return review


def _prompt(pull_request: PullRequest) -> str:
    body = pull_request.body or "(no description)"
    return f"""Review the changes on the current git branch against `{pull_request.base}`.

The pull request belongs to `{pull_request.repository}`. Inspect that repository.
Compare the current branch with `{pull_request.base}` and write a code review.
Your final reply is posted as a GitHub pull request review, so write only the review.
Do not post to GitHub, push code, or change git configuration.

Pull request: {pull_request.html_url}
Number: #{pull_request.number}
Title: {pull_request.title}
Base branch: {pull_request.base}

Body:
{body}
"""
