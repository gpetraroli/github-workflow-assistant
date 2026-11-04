import argparse
import subprocess
import sys

from github_workflow_assistant.cursor import analyze_issue, implement_issue
from github_workflow_assistant.git_workspace import GitWorkspace
from github_workflow_assistant.github import GitHubApiError, GitHubClient
from github_workflow_assistant.settings import Settings, load_settings

__all__ = ["GitHubApiError", "GitHubClient", "main"]


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Analyze issues ready for analysis, and implement issues ready for "
            "development."
        )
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
    _analyze_ready_issues(client, args.repository, args.workspace, settings)
    _implement_ready_issues(client, args.repository, args.workspace, settings)


def _analyze_ready_issues(
    client: GitHubClient, repository: str, workspace: str, settings: Settings
) -> None:
    try:
        issues = client.fetch_open_issues_by_tag(repository, settings.ready_for_analysis)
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
                workspace,
                remove_tag=settings.ready_for_analysis,
                add_tag=settings.ready_for_solution_review,
            )
        except (GitHubApiError, ValueError, subprocess.CalledProcessError) as error:
            print(f"#{issue.number}: {error}", file=sys.stderr)
            raise SystemExit(1) from error


def _implement_ready_issues(
    client: GitHubClient, repository: str, workspace: str, settings: Settings
) -> None:
    try:
        issues = client.fetch_open_issues_by_tag(
            repository, settings.ready_for_development
        )
    except (GitHubApiError, ValueError) as error:
        print(error, file=sys.stderr)
        raise SystemExit(1) from error

    if not issues:
        print(f"No open issues with label {settings.ready_for_development}.")
        return

    git = GitWorkspace(workspace)
    for issue in issues:
        print(f"Implementing #{issue.number} {issue.title}", file=sys.stderr)
        try:
            branch = git.start_issue_branch(issue.number, settings.base_branch)
            implement_issue(issue, client, workspace)
            if not git.has_commits_since(settings.base_branch):
                raise ValueError(
                    f"#{issue.number} produced no commits on {branch}"
                )
            git.push(branch, settings.github_token)
            pull_request = client.create_pull_request(
                issue.repository,
                title=issue.title,
                body=f"Implements #{issue.number}.\n\n{issue.html_url}",
                head=branch,
                base=settings.base_branch,
                label=settings.ready_for_review,
            )
            client.add_label(
                issue.repository, issue.number, settings.ready_for_review
            )
            client.remove_label(
                issue.repository, issue.number, settings.ready_for_development
            )
        except (
            GitHubApiError,
            ValueError,
            RuntimeError,
            subprocess.CalledProcessError,
        ) as error:
            print(f"#{issue.number}: {error}", file=sys.stderr)
            raise SystemExit(1) from error
        print(pull_request)
