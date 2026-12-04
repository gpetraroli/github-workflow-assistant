"""Ask the Cursor agent to analyze an issue."""

from __future__ import annotations

import os
from collections.abc import Callable

from github_workflow_assistant.github.github_client import GitHubClient
from github_workflow_assistant.github.models import Issue
from github_workflow_assistant.streaming import stream_subprocess


def analyze_issue(
    issue: Issue,
    client: GitHubClient,
    workspace: str,
    *,
    remove_tag: str,
    add_tag: str,
    on_output: Callable[[str], None] | None = None,
) -> str:
    """Analyze an issue and publish the proposed solution with the GitHub client.

    ``workspace`` is the local checkout the agent reads. The agent writes the
    solution. ``client`` posts it, adds ``add_tag``, and removes ``remove_tag``.
    ``on_output`` receives each line the agent writes. A non-zero exit raises
    ``RuntimeError`` and does not post a comment.
    """
    env = os.environ.copy()
    prompt = _prompt(issue)
    result = stream_subprocess(
        ["agent", "--workspace", workspace, "--yolo", "-p", prompt],
        env=env,
        on_output=on_output,
    )
    if result.returncode != 0:
        detail = result.stderr.strip()
        raise RuntimeError(detail or f"agent exited {result.returncode}")
    solution = result.stdout.strip()
    client.post_solution(issue, solution, remove_tag=remove_tag, add_tag=add_tag)
    return solution


def _prompt(issue: Issue) -> str:
    labels = ", ".join(issue.labels) if issue.labels else "none"
    body = issue.body or "(no description)"
    return f"""Analyze this GitHub issue and write a proposed solution.

The issue belongs to `{issue.repository}`. Inspect that repository.
Your final reply is posted as a GitHub comment, so write only the solution.
Do not post to GitHub, push code, or open a pull request.

Issue: {issue.html_url}
Number: #{issue.number}
Title: {issue.title}
Author: {issue.author or "unknown"}
Labels: {labels}

Body:
{body}
"""
