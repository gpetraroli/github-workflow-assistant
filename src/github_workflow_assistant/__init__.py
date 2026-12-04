import argparse
import re
import time

from github_workflow_assistant.claude import review_pull_request
from github_workflow_assistant.cursor import analyze_issue, implement_issue
from github_workflow_assistant.git_workspace import GitWorkspace
from github_workflow_assistant.github import GitHubClient
from github_workflow_assistant.settings import Settings, load_settings

__all__ = ["GitHubClient", "main"]


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Analyze issues ready for analysis, implement issues ready for "
            "development, and review pull requests ready for review."
        )
    )

    parser.add_argument("repository", help="Repository as owner/name")
    parser.add_argument(
        "--workspace",
        required=True,
        help="Local checkout the agent reads.",
    )
    parser.add_argument(
        "--loop",
        type=_positive_minutes,
        metavar="MINUTES",
        help=(
            "Repeat the run, waiting this many minutes after each iteration "
            "finishes."
        ),
    )

    args = parser.parse_args()

    settings = load_settings()

    client = GitHubClient(settings.github_token)

    try:
        while True:
            _run(client, args.repository, args.workspace, settings)
            if args.loop is None:
                return
            _wait_for_next_run(args.loop)
    except KeyboardInterrupt:
        print("\nStopped.")
        raise SystemExit(0) from None


def _positive_minutes(value: str) -> int:
    try:
        minutes = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(
            f"invalid minutes value: {value!r}"
        ) from error
    if minutes <= 0:
        raise argparse.ArgumentTypeError("minutes must be a positive integer")
    return minutes


def _run(
    client: GitHubClient, repository: str, workspace: str, settings: Settings
) -> None:
    _analyze_ready_issues(client, repository, workspace, settings)
    _implement_ready_issues(client, repository, workspace, settings)
    _review_ready_pull_requests(client, repository, workspace, settings)


def _wait_for_next_run(minutes: int) -> None:
    remaining = minutes * 60
    while remaining > 0:
        mins, secs = divmod(remaining, 60)
        print(f"\rNext run in {mins:02d}:{secs:02d}", end="", flush=True)
        time.sleep(1)
        remaining -= 1
    print()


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
            label=settings.ai_ready_for_review,
        )

        client.add_label(issue.repository, issue.number, settings.ai_ready_for_review)

        client.remove_label(
            issue.repository, issue.number, settings.ai_ready_for_development
        )

        print(pull_request)


def _review_ready_pull_requests(
    client: GitHubClient, repository: str, workspace: str, settings: Settings
) -> None:
    pull_requests = client.fetch_open_pull_requests_by_tag(
        repository, settings.ai_ready_for_review
    )

    if not pull_requests:
        print(f"No open pull requests with label {settings.ai_ready_for_review}.")
        return

    git = GitWorkspace(workspace)

    for pull_request in pull_requests:
        print(f"Reviewing #{pull_request.number} {pull_request.title}")

        git.checkout_remote_branch(pull_request.head)
        review = review_pull_request(pull_request, workspace)
        if review is None:
            continue

        client.publish_review(pull_request.repository, pull_request.number, review)
        _swap_review_label(
            client, pull_request.repository, pull_request.number, settings
        )

        issue_number = _implemented_issue_number(pull_request.body)
        if issue_number is not None:
            _swap_review_label(client, repository, issue_number, settings)

        print(pull_request.html_url)


def _swap_review_label(
    client: GitHubClient, repository: str, number: int, settings: Settings
) -> None:
    client.add_label(repository, number, settings.human_ready_for_review)
    client.remove_label(repository, number, settings.ai_ready_for_review)


def _implemented_issue_number(body: str | None) -> int | None:
    """Return the issue number from an ``Implements #<number>`` pull request body."""
    if not body:
        return None
    match = re.search(r"Implements #(\d+)", body)
    if match is None:
        return None
    return int(match.group(1))
