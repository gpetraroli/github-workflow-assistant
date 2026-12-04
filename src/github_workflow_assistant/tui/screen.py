"""Full-screen Rich display for one workflow run."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass

from rich.console import Console, ConsoleOptions, RenderResult
from rich.layout import Layout
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

_LOG_LIMIT = 200
_PHASES = ("analysis", "implementation", "review")
_STATUS_STYLE = {
    "pending": "dim",
    "running": "yellow",
    "done": "green",
    "failed": "red",
}


@dataclass
class WorkItem:
    """One issue or pull request shown in the queue."""

    phase: str
    number: int
    title: str
    status: str = "pending"
    detail: str = ""


class WorkflowScreen:
    """A live view of the queue, the current output, and the next-run countdown.

    Use it as a context manager. The workflow calls the methods below; this
    class does not fetch GitHub data or run commands.
    """

    def __init__(self, repository: str, workspace: str) -> None:
        self._repository = repository
        self._workspace = workspace
        self._iteration = 0
        self._items: list[WorkItem] = []
        self._log: list[str] = []
        self._footer = "running"
        self._lock = threading.RLock()
        self._console = Console()
        self._live: Live | None = None

    def __enter__(self) -> WorkflowScreen:
        self._live = Live(
            self._render(),
            console=self._console,
            screen=True,
            refresh_per_second=8,
        )
        self._live.__enter__()
        return self

    def __exit__(self, exc_type, exc, traceback) -> bool | None:
        live = self._live
        self._live = None
        if live is None:
            return None
        return live.__exit__(exc_type, exc, traceback)

    def start_iteration(self, number: int) -> None:
        """Start a numbered pass and clear the previous queue and log."""
        with self._lock:
            self._iteration = number
            self._items = []
            self._log = []
            self._footer = "running"
            self._refresh()

    def set_items(self, items: list[WorkItem]) -> None:
        """Replace the queue with the items found for this iteration."""
        with self._lock:
            self._items = items
            self._refresh()

    def begin(self, phase: str, number: int) -> None:
        """Mark one queue row as running."""
        with self._lock:
            item = self._find(phase, number)
            item.status = "running"
            item.detail = ""
            self._footer = "running"
            self._refresh()

    def succeed(self, phase: str, number: int, detail: str = "") -> None:
        """Mark one queue row as done."""
        with self._lock:
            item = self._find(phase, number)
            item.status = "done"
            item.detail = _first_line(detail)
            self._refresh()

    def fail(self, phase: str, number: int, detail: str = "") -> None:
        """Mark one queue row as failed and record the first line in the log."""
        with self._lock:
            item = self._find(phase, number)
            item.status = "failed"
            item.detail = _first_line(detail)
            if item.detail and (not self._log or self._log[-1] != item.detail):
                self._append(item.detail)
            self._refresh()

    def write(self, text: str) -> None:
        """Append process output to the log."""
        with self._lock:
            self._append(text)
            self._refresh()

    def wait(self, seconds: int) -> None:
        """Count down ``seconds`` in the footer, then return."""
        remaining = seconds
        while remaining > 0:
            mins, secs = divmod(remaining, 60)
            with self._lock:
                self._footer = f"next run in {mins:02d}:{secs:02d}"
                self._refresh()
            time.sleep(1)
            remaining -= 1
        with self._lock:
            self._footer = "running"
            self._refresh()

    def _append(self, text: str) -> None:
        for line in text.splitlines():
            if line:
                self._log.append(line)
        if len(self._log) > _LOG_LIMIT:
            self._log = self._log[-_LOG_LIMIT:]

    def _find(self, phase: str, number: int) -> WorkItem:
        for item in self._items:
            if item.phase == phase and item.number == number:
                return item
        raise KeyError(f"{phase} #{number}")

    def _refresh(self) -> None:
        if self._live is not None:
            self._live.update(self._render(), refresh=True)

    def _render(self) -> Layout:
        layout = Layout()
        layout.split_column(
            Layout(name="header", size=5),
            Layout(name="queue", size=self._queue_height()),
            Layout(name="log"),
            Layout(name="footer", size=3),
        )
        layout["header"].update(self._header())
        layout["queue"].update(self._queue())
        layout["log"].update(Panel(_TailLog(self._log), title="Log"))
        layout["footer"].update(self._footer_panel())
        return layout

    def _queue_height(self) -> int:
        """Rows for the panel, the table header, and one line per item.

        Leave the header, the footer, and at least eight log rows in place.
        """
        needed = len(self._items) + 6
        room = max(self._console.height - 16, 6)
        return min(needed, room)

    def _header(self) -> Panel:
        text = Text()
        text.append(self._repository, style="bold")
        text.append("  ")
        text.append(self._workspace, style="dim")
        text.append("\n")
        text.append(f"iteration {self._iteration}")
        for phase in _PHASES:
            items = [item for item in self._items if item.phase == phase]
            done = sum(item.status == "done" for item in items)
            failed = sum(item.status == "failed" for item in items)
            text.append(f"    {phase} {done}/{len(items)}")
            if failed:
                text.append(f"  {failed} failed", style="red")
        return Panel(text, title="github-workflow-assistant")

    def _queue(self) -> Panel:
        table = Table(expand=True)
        table.add_column("Phase", style="cyan", no_wrap=True, width=16)
        table.add_column("#", justify="right", no_wrap=True, width=6)
        table.add_column("Title", ratio=2, no_wrap=True, overflow="ellipsis")
        table.add_column("Status", no_wrap=True, width=8)
        table.add_column("Detail", ratio=3, no_wrap=True, overflow="ellipsis")
        for item in self._items:
            table.add_row(
                item.phase,
                str(item.number),
                Text(item.title),
                Text(item.status, style=_STATUS_STYLE.get(item.status, "")),
                Text(item.detail),
            )
        return Panel(table, title="Queue")

    def _footer_panel(self) -> Panel:
        text = Text()
        text.append(self._footer, style="bold")
        text.append("    Ctrl+C to stop", style="dim")
        return Panel(text)


class _TailLog:
    """The newest log lines that fit in the panel."""

    def __init__(self, lines: list[str]) -> None:
        self._lines = list(lines)

    def __rich_console__(
        self, console: Console, options: ConsoleOptions
    ) -> RenderResult:
        height = options.max_height or 1
        visible = self._lines[-height:]
        if not visible:
            yield Text("Waiting for output…", style="dim")
            return
        for line in visible:
            yield Text(line, no_wrap=True, overflow="ellipsis")


def _first_line(detail: str) -> str:
    lines = [line for line in detail.splitlines() if line]
    if not lines:
        return ""
    return lines[0]
