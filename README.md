# github-workflow-assistant

Moves labeled GitHub issues through analysis and implementation. For each matching issue it runs the Cursor agent against a local checkout, then updates GitHub.

On every run it does two passes:

1. **Analysis.** Open issues labeled `ai-ready-for-analysis` are read in the local checkout. The agent writes a proposed solution. That text is posted as an issue comment, `ai-ready-for-analysis` is removed, and `human-ready-for-solution-review` is added.
2. **Implementation.** Open issues labeled `ai-ready-for-development` are implemented on a new branch cut from the configured base branch. The agent reads the issue and its comments, makes atomic commits, and the tool pushes the branch and opens a pull request. `ai-ready-for-development` is removed and `human-ready-for-review` is added to both the issue and the pull request.

## Prerequisites

- Python 3.13 or newer
- [uv](https://docs.astral.sh/uv/)
- Git
- The Cursor agent CLI (`agent`) on your `PATH`
- A GitHub token that can read issues, post comments, manage labels, push branches, and open pull requests on the target repository
- A local clone of that repository
- That clone trusted in Cursor. Open the checkout in Cursor and trust the folder. The agent does not run in an untrusted workspace.

## Install

From this repository:

```bash
uv sync
```

The `github-workflow-assistant` command is then available through uv.

## Configure

Create `settings.yaml` in the directory you run the command from. The file is gitignored.

```yaml
github_token: ghp_your_token
ai_ready_for_analysis: ai-ready-for-analysis
human_ready_for_solution_review: human-ready-for-solution-review
ai_ready_for_development: ai-ready-for-development
human_ready_for_review: human-ready-for-review
base_branch: main
```

| Key | Meaning |
| --- | --- |
| `github_token` | Token used for the GitHub API and for pushing over HTTPS |
| `ai_ready_for_analysis` | Label that selects issues for the AI to analyze (`ai-ready-for-analysis`) |
| `human_ready_for_solution_review` | Label applied after a solution comment is posted, for a human to review (`human-ready-for-solution-review`) |
| `ai_ready_for_development` | Label that selects issues for the AI to implement (`ai-ready-for-development`) |
| `human_ready_for_review` | Label applied to the issue and the new pull request after implementation, for a human to review (`human-ready-for-review`) |
| `base_branch` | Branch the implementation branch is cut from. It must exist on `origin` |

Create those four labels on the target repository. Names in the file must match the labels exactly.

## Run

```bash
uv run github-workflow-assistant owner/name --workspace /path/to/checkout
```

`owner/name` is the GitHub repository. `--workspace` is the local clone the agent reads and edits. Cursor must already trust that directory: open the checkout in Cursor and trust the folder before the first run. `settings.yaml` is loaded from the current directory, which can be different from the workspace.

### Analysis

Issues that are open and carry `ai_ready_for_analysis` are handled one by one. Pull requests are skipped. For each issue the tool runs:

```bash
agent --workspace <workspace> --yolo -p <prompt>
```

The agent's reply is posted as a comment. The tool then adds `human_ready_for_solution_review` and removes `ai_ready_for_analysis`. The agent is instructed to inspect the repository and write only the solution. It does not push or open a pull request.

Review that comment. When you want the change built, replace `human-ready-for-solution-review` with `ai-ready-for-development`.

### Implementation

Issues that are open and carry `ai_ready_for_development` are handled next. For each issue the tool:

1. Fetches `origin` and checks out `base_branch`, fast-forwarding to `origin/<base_branch>`.
2. Creates a branch named `<number>-<slug>`, for example `12-add-expiration-date`.
3. Runs the Cursor agent in the workspace. The prompt includes the issue body and existing comments. The agent commits on the current branch. Each commit message starts with `Implement #<number>`.
4. Pushes the branch to `origin`.
5. Opens a pull request into `base_branch` with the issue title, a body that links the issue, and the `human_ready_for_review` label.
6. Adds `human_ready_for_review` to the issue and removes `ai_ready_for_development`.

The pull request URL is printed when the issue is done.

The workspace checkout is left on the last issue branch the tool created. Start from a clean tree on the base branch so the fast-forward and the agent's commits are the only changes.
