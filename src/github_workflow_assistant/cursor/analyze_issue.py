"""Ask the Cursor agent to analyze an issue."""

from __future__ import annotations

import os
import subprocess

from github_workflow_assistant.github.github_client import GitHubClient
from github_workflow_assistant.github.models import Issue


def analyze_issue(issue: Issue, client: GitHubClient, workspace: str) -> str:
    """Analyze an issue and post the proposed solution with the GitHub client.

    ``workspace`` is the local checkout the agent reads. The agent writes the
    solution, and ``client`` posts that text as an issue comment.
    """
    if not workspace or not os.path.isdir(workspace):
        raise ValueError(f"workspace must be an existing directory: {workspace}")

    env = os.environ.copy()
    prompt = _prompt(issue)
    result = subprocess.run(
        ["agent", "--workspace", workspace, "--yolo", "-p", prompt],
        env=env,
        check=True,
        stdout=subprocess.PIPE,
    )
    solution = result.stdout.decode().strip()
    client.post_solution(issue, solution)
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
