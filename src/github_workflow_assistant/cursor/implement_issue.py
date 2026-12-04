"""Ask the Cursor agent to implement an issue on the current branch."""

from __future__ import annotations

import os
from collections.abc import Callable

from github_workflow_assistant.github.github_client import GitHubClient
from github_workflow_assistant.github.models import Issue
from github_workflow_assistant.streaming import stream_subprocess


def implement_issue(
    issue: Issue,
    client: GitHubClient,
    workspace: str,
    *,
    on_output: Callable[[str], None] | None = None,
) -> None:
    """Implement an issue in ``workspace`` and commit the result.

    The agent edits the current branch and commits. It does not push or open
    a pull request. ``on_output`` receives each line the agent writes. A
    non-zero exit raises ``RuntimeError``.
    """
    comments = client.fetch_comments(issue)
    prompt = _prompt(issue, comments)
    result = stream_subprocess(
        ["agent", "--workspace", workspace, "--yolo", "-p", prompt],
        env=os.environ.copy(),
        on_output=on_output,
    )
    if result.returncode != 0:
        detail = result.stderr.strip()
        raise RuntimeError(detail or f"agent exited {result.returncode}")


def _prompt(issue: Issue, comments: list[str]) -> str:
    labels = ", ".join(issue.labels) if issue.labels else "none"
    body = issue.body or "(no description)"
    discussion = "\n\n".join(comments) if comments else "(no comments)"

    return f"""Implement the proposed solution for this GitHub issue on the current git branch.
    
The issue belongs to `{issue.repository}`. Change only this repository.
Make atomic commits: each commit contains one logical change and leaves the project working.
Start every commit message with `Implement #{issue.number}`.
Do not squash the work into one commit.
Do not push, open a pull request, comment on GitHub, or change git configuration.

Issue: {issue.html_url}
Number: #{issue.number}
Title: {issue.title}
Author: {issue.author or "unknown"}
Labels: {labels}

Body:
{body}

Comments:
{discussion}
    """
    