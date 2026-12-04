import argparse
import re
import subprocess
from collections.abc import Callable

from github_workflow_assistant.claude import review_pull_request
from github_workflow_assistant.cursor import analyze_issue, implement_issue
from github_workflow_assistant.git_workspace import GitWorkspace
from github_workflow_assistant.github import GitHubClient
from github_workflow_assistant.github.models import Issue, PullRequest
from github_workflow_assistant.settings import Settings, load_settings
from github_workflow_assistant.tui import WorkItem, WorkflowScreen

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

    iteration = 0
    try:
        with WorkflowScreen(args.repository, args.workspace) as screen:
            while True:
                iteration += 1
                screen.start_iteration(iteration)
                _run(client, args.repository, args.workspace, settings, screen)
                if args.loop is None:
                    return
                screen.wait(args.loop * 60)
    except KeyboardInterrupt:
        print("Stopped.")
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
    client: GitHubClient,
    repository: str,
    workspace: str,
    settings: Settings,
    screen: WorkflowScreen,
) -> None:
    analysis = client.fetch_open_issues_by_tag(
        repository, settings.ai_ready_for_analysis
    )
    implementation = client.fetch_open_issues_by_tag(
        repository, settings.ai_ready_for_development
    )
    reviews = client.fetch_open_pull_requests_by_tag(
        repository, settings.ai_ready_for_review
    )
    screen.set_items(
        [WorkItem("analysis", issue.number, issue.title) for issue in analysis]
        + [
            WorkItem("implementation", issue.number, issue.title)
            for issue in implementation
        ]
        + [
            WorkItem("review", pull_request.number, pull_request.title)
            for pull_request in reviews
        ]
    )
    _analyze_ready_issues(client, analysis, workspace, settings, screen)
    _implement_ready_issues(client, implementation, workspace, settings, screen)
    _review_ready_pull_requests(
        client, reviews, repository, workspace, settings, screen
    )


def _analyze_ready_issues(
    github_client: GitHubClient,
    issues: list[Issue],
    workspace: str,
    settings: Settings,
    screen: WorkflowScreen,
) -> None:
    for issue in issues:

        def analyze(issue: Issue = issue) -> str:
            analyze_issue(
                issue,
                github_client,
                workspace,
                remove_tag=settings.ai_ready_for_analysis,
                add_tag=settings.human_ready_for_solution_review,
                on_output=screen.write,
            )
            return issue.html_url

        _watch(screen, "analysis", issue.number, analyze)


def _implement_ready_issues(
    client: GitHubClient,
    issues: list[Issue],
    workspace: str,
    settings: Settings,
    screen: WorkflowScreen,
) -> None:
    git = GitWorkspace(workspace, on_output=screen.write)

    for issue in issues:

        def implement(issue: Issue = issue) -> str:
            branch = git.start_issue_branch(
                issue.number, issue.title, settings.base_branch
            )
            implement_issue(issue, client, workspace, on_output=screen.write)
            git.push(branch, settings.github_token)
            pull_request_url = client.create_pull_request(
                issue.repository,
                title=issue.title,
                body=f"Implements #{issue.number}.\n\n{issue.html_url}",
                head=branch,
                base=settings.base_branch,
                label=settings.ai_ready_for_review,
            )
            client.add_label(
                issue.repository, issue.number, settings.ai_ready_for_review
            )
            client.remove_label(
                issue.repository, issue.number, settings.ai_ready_for_development
            )
            return pull_request_url

        _watch(screen, "implementation", issue.number, implement)


def _review_ready_pull_requests(
    client: GitHubClient,
    pull_requests: list[PullRequest],
    repository: str,
    workspace: str,
    settings: Settings,
    screen: WorkflowScreen,
) -> None:
    git = GitWorkspace(workspace, on_output=screen.write)

    for pull_request in pull_requests:

        def review(pull_request: PullRequest = pull_request) -> str:
            git.checkout_remote_branch(pull_request.head)
            body = review_pull_request(
                pull_request, workspace, on_output=screen.write
            )
            client.publish_review(
                pull_request.repository, pull_request.number, body
            )
            _swap_review_label(
                client, pull_request.repository, pull_request.number, settings
            )
            issue_number = _implemented_issue_number(pull_request.body)
            if issue_number is not None:
                _swap_review_label(client, repository, issue_number, settings)
            return pull_request.html_url

        _watch(screen, "review", pull_request.number, review)


def _watch(
    screen: WorkflowScreen, phase: str, number: int, action: Callable[[], str]
) -> None:
    """Mark one queue row running, then done or failed."""
    screen.begin(phase, number)
    try:
        detail = action()
    except Exception as error:
        screen.fail(phase, number, _failure_detail(error))
        return
    screen.succeed(phase, number, detail)


def _failure_detail(error: Exception) -> str:
    if isinstance(error, subprocess.CalledProcessError):
        command = error.cmd
        rendered = " ".join(command) if isinstance(command, list) else str(command)
        output = (error.stderr or error.stdout or "").strip()
        first = output.splitlines()[0] if output else f"exit {error.returncode}"
        return f"{rendered}: {first}"
    message = str(error).strip()
    return message or error.__class__.__name__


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
