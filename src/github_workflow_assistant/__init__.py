import argparse
import os
import sys

from github_workflow_assistant.github import GitHubApiError, GitHubClient

__all__ = ["GitHubApiError", "GitHubClient", "main"]


def main() -> None:
    parser = argparse.ArgumentParser(description="List open GitHub issues.")
    parser.add_argument("repository", help="Repository as owner/name")
    parser.add_argument(
        "--token",
        help="GitHub token. Defaults to GITHUB_TOKEN or GH_TOKEN.",
    )
    parser.add_argument("--tag", help="Only include issues with this label.")
    args = parser.parse_args()
    if not args.token:
        print("Pass --token or set GITHUB_TOKEN.", file=sys.stderr)
        raise SystemExit(2)

    try:
        issues = GitHubClient(args.token).fetch_open_issues(
            args.repository, tag=args.tag
        )
    except (GitHubApiError, ValueError) as error:
        print(error, file=sys.stderr)
        raise SystemExit(1) from error

    if not issues:
        if args.tag:
            print(f"No open issues with tag {args.tag}.")
        else:
            print("No open issues.")
        return

    for issue in issues:
        labels = f" [{', '.join(issue.labels)}]" if issue.labels else ""
        author = f" @{issue.author}" if issue.author else ""
        print(f"#{issue.number} {issue.title}{author}{labels}")
