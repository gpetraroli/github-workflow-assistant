# github-workflow-assistant

Moves labeled GitHub issues through analysis, implementation, and review. For each matching issue it runs the Cursor agent against a local checkout, then updates GitHub. After a pull request is opened, Claude Code reviews it.

On every run it does three passes:

1. **Analysis.** Open issues labeled `ai-ready-for-analysis` are read in the local checkout. The agent writes a proposed solution. That text is posted as an issue comment, `ai-ready-for-analysis` is removed, and `human-ready-for-solution-review` is added.
2. **Implementation.** Open issues labeled `ai-ready-for-development` are implemented on a new branch cut from the configured base branch. The agent reads the issue and its comments, makes atomic commits, and the tool pushes the branch and opens a pull request. `ai-ready-for-development` is removed and `ai-ready-for-review` is added to both the issue and the pull request.
3. **Review.** Open pull requests labeled `ai-ready-for-review` are checked out in the local workspace. Claude Code writes a review. That text is posted as a pull request review comment, `ai-ready-for-review` is removed, and `human-ready-for-review` is added to the pull request and the linked issue.

## Prerequisites

- Python 3.13 or newer
- [uv](https://docs.astral.sh/uv/)
- Git
- The Cursor agent CLI (`agent`) on your `PATH`
- The Claude Code CLI (`claude`) on your `PATH`, already signed in
- A GitHub token that can read issues, post comments, post pull request reviews, manage labels, push branches, and open pull requests on the target repository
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
ai_ready_for_review: ai-ready-for-review
human_ready_for_review: human-ready-for-review
base_branch: main
```

| Key | Meaning |
| --- | --- |
| `github_token` | Token used for the GitHub API and for pushing over HTTPS |
| `ai_ready_for_analysis` | Label that selects issues for the AI to analyze (`ai-ready-for-analysis`) |
| `human_ready_for_solution_review` | Label applied after a solution comment is posted, for a human to review (`human-ready-for-solution-review`) |
| `ai_ready_for_development` | Label that selects issues for the AI to implement (`ai-ready-for-development`) |
| `ai_ready_for_review` | Label applied to the issue and the new pull request after implementation. Selects pull requests for Claude Code to review (`ai-ready-for-review`) |
| `human_ready_for_review` | Label applied to the issue and the pull request after the AI review is published, for a human to review (`human-ready-for-review`) |
| `base_branch` | Branch the implementation branch is cut from. It must exist on `origin` |

Create those five labels on the target repository. Names in the file must match the labels exactly.

## Run

```bash
uv run github-workflow-assistant owner/name --workspace /path/to/checkout
```

`owner/name` is the GitHub repository. `--workspace` is the local clone the agent reads and edits. Cursor must already trust that directory: open the checkout in Cursor and trust the folder before the first run. `settings.yaml` is loaded from the current directory, which can be different from the workspace.

The command takes over the terminal. The header shows the repository, the workspace, the iteration, and how many items in each phase are done. The queue lists every issue and pull request found for this iteration, with a status of pending, running, done, or failed. The log shows agent, Claude, and git output as it arrives. The footer shows `running` during a pass. Ctrl+C restores the terminal and stops the command.

Pass `--loop MINUTES` to repeat the run. The wait starts when the current iteration finishes, and the footer counts down the time left until the next one. `MINUTES` must be a positive integer. Ctrl+C stops the loop.

```bash
uv run github-workflow-assistant owner/name --workspace /path/to/checkout --loop 15
```

### Analysis

Issues that are open and carry `ai_ready_for_analysis` are handled one by one. Pull requests are skipped. For each issue the tool runs:

```bash
agent --workspace <workspace> --yolo -p <prompt>
```

The agent's reply is posted as a comment. The tool then adds `human_ready_for_solution_review` and removes `ai_ready_for_analysis`. The agent is instructed to inspect the repository and write only the solution. It does not push or open a pull request. If the agent exits with an error, the queue row is marked failed and `ai_ready_for_analysis` stays on the issue.

Review that comment. When you want the change built, replace `human-ready-for-solution-review` with `ai-ready-for-development`.

### Implementation

Issues that are open and carry `ai_ready_for_development` are handled next. For each issue the tool:

1. Fetches `origin` and checks out `base_branch`, fast-forwarding to `origin/<base_branch>`.
2. Creates a branch named `<number>-<slug>`, for example `12-add-expiration-date`.
3. Runs the Cursor agent in the workspace. The prompt includes the issue body and existing comments. The agent commits on the current branch. Each commit message starts with `Implement #<number>`.
4. Pushes the branch to `origin`.
5. Opens a pull request into `base_branch` with the issue title, a body that links the issue, and the `ai_ready_for_review` label.
6. Adds `ai_ready_for_review` to the issue and removes `ai_ready_for_development`.

The pull request URL is shown on the queue row when the issue is done. If the agent exits with an error, the tool does not push or open a pull request, and `ai_ready_for_development` stays on the issue.

The workspace checkout is left on the last issue branch the tool created. Start from a clean tree on the base branch so the fast-forward and the agent's commits are the only changes.

### Review

Pull requests that are open and carry `ai_ready_for_review` are handled after implementation. For each pull request the tool:

1. Fetches the head branch from `origin` and checks it out.
2. Runs Claude Code in the workspace. The prompt includes the pull request title, body, URL, and base branch. Claude inspects the current branch against that base and writes only the review. It does not post to GitHub.

```bash
claude -p <prompt> --permission-mode bypassPermissions --output-format text
```

3. Posts the reply as a pull request review comment.
4. Adds `human_ready_for_review` to the pull request and removes `ai_ready_for_review`.
5. When the pull request body contains `Implements #<number>`, makes the same label swap on that issue.

If Claude exits with an error or writes nothing, the queue row is marked failed and `ai_ready_for_review` stays in place.

The review pass checks out each pull request branch, so start from a clean tree. The workspace checkout is left on the last pull request branch that was reviewed.
