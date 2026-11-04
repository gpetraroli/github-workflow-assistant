"""Ask the Cursor agent to implement an issue on the current branch."""

from __future__ import annotations

import os
import subprocess

from github_workflow_assistant.github.github_client import GitHubClient
from github_workflow_assistant.github.models import Issue


def implement_issue(issue: Issue, client: GitHubClient, workspace: str) -> None:
    """Implement an issue in ``workspace`` and commit the result.

    The agent edits the current branch and commits. It does not push or open
    a pull request.
    """
    if not workspace or not os.path.isdir(workspace):
        raise ValueError(f"workspace must be an existing directory: {workspace}")

    comments = client.fetch_comments(issue)
    prompt = _prompt(issue, comments)
    subprocess.run(
        ["agent", "--workspace", workspace, "--yolo", "-p", prompt],
        env=os.environ.copy(),
        check=True,
        stdout=subprocess.PIPE,
    )


def _prompt(issue: Issue, comments: list[str]) -> str:
    labels = ", ".join(issue.labels) if issue.labels else "none"
    body = issue.body or "(no description)"
    discussion = "\n\n".join(comments) if comments else "(no comments)"
    return f"""Implement the proposed solution for this GitHub issue on the current git branch.

The issue belongs to `{issue.repository}`. Change only this repository.
Commit the implementation with a message that starts with `Implement #{issue.number}`.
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
