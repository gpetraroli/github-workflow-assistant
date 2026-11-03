import argparse
import subprocess
import sys

from github_workflow_assistant.cursor import analyze_issue
from github_workflow_assistant.github import GitHubApiError, GitHubClient
from github_workflow_assistant.settings import load_settings

__all__ = ["GitHubApiError", "GitHubClient", "main"]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Fetch open GitHub issues and post a proposed solution for each."
    )
    parser.add_argument("repository", help="Repository as owner/name")
    parser.add_argument(
        "--workspace",
        required=True,
        help="Local checkout the agent reads.",
    )
    args = parser.parse_args()
    try:
        settings = load_settings()
    except ValueError as error:
        print(error, file=sys.stderr)
        raise SystemExit(2) from error

    client = GitHubClient(settings.github_token)
    try:
        issues = client.fetch_open_issues_by_tag(
            args.repository, settings.ready_for_analysis
        )
    except (GitHubApiError, ValueError) as error:
        print(error, file=sys.stderr)
        raise SystemExit(1) from error

    if not issues:
        print(f"No open issues with label {settings.ready_for_analysis}.")
        return

    for issue in issues:
        print(f"Analyzing #{issue.number} {issue.title}", file=sys.stderr)
        try:
            analyze_issue(
                issue,
                client,
                args.workspace,
                remove_tag=settings.ready_for_analysis,
                add_tag=settings.ready_for_solution_review,
            )
        except (GitHubApiError, ValueError, subprocess.CalledProcessError) as error:
            print(f"#{issue.number}: {error}", file=sys.stderr)
            raise SystemExit(1) from error
