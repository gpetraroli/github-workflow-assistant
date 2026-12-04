import argparse

from github_workflow_assistant.cursor import analyze_issue, implement_issue
from github_workflow_assistant.git_workspace import GitWorkspace
from github_workflow_assistant.github import GitHubClient
from github_workflow_assistant.settings import Settings, load_settings

__all__ = ["GitHubClient", "main"]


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

    settings = load_settings()

    client = GitHubClient(settings.github_token)

    _analyze_ready_issues(client, args.repository, args.workspace, settings)
    _implement_ready_issues(client, args.repository, args.workspace, settings)


def _analyze_ready_issues(
    github_client: GitHubClient, repository: str, workspace: str, settings: Settings
) -> None:
    issues = github_client.fetch_open_issues_by_tag(repository, settings.ai_ready_for_analysis)

    if not issues:
        print(f"No open issues with label {settings.ai_ready_for_analysis}.")
        return

    for issue in issues:
        print(f"Analyzing #{issue.number} {issue.title}")

        analyze_issue(
            issue,
            github_client,
            workspace,
            remove_tag=settings.ai_ready_for_analysis,
            add_tag=settings.human_ready_for_solution_review,
        )


def _implement_ready_issues(
    client: GitHubClient, repository: str, workspace: str, settings: Settings
) -> None:
    issues = client.fetch_open_issues_by_tag(
        repository, settings.ai_ready_for_development
    )

    if not issues:
        print(f"No open issues with label {settings.ai_ready_for_development}.")
        return

    git = GitWorkspace(workspace)

    for issue in issues:
        print(f"Implementing #{issue.number} {issue.title}")

        branch = git.start_issue_branch(
            issue.number, issue.title, settings.base_branch
        )

        implement_issue(issue, client, workspace)

        git.push(branch, settings.github_token)

        pull_request = client.create_pull_request(
            issue.repository,
            title=issue.title,
            body=f"Implements #{issue.number}.\n\n{issue.html_url}",
            head=branch,
            base=settings.base_branch,
            label=settings.human_ready_for_review,
        )

        client.add_label(issue.repository, issue.number, settings.human_ready_for_review)

        client.remove_label(
            issue.repository, issue.number, settings.ai_ready_for_development
        )

        print(pull_request)
