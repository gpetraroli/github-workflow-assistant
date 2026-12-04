"""Run a child process and forward its output line by line."""

from __future__ import annotations

import subprocess
import threading
from collections.abc import Callable


def stream_subprocess(
    args: list[str],
    *,
    cwd: str | None = None,
    env: dict[str, str] | None = None,
    on_output: Callable[[str], None] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run ``args`` and return the completed process.

    Each stdout and stderr line is passed to ``on_output`` as it arrives.
    The result keeps the full stdout and stderr. The caller decides whether
    a non-zero exit is a failure.
    """
    process = subprocess.Popen(
        args,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )
    stdout_lines: list[str] = []
    stderr_lines: list[str] = []

    def read_stderr() -> None:
        assert process.stderr is not None
        for line in process.stderr:
            stderr_lines.append(_forward(line, on_output))

    thread = threading.Thread(target=read_stderr)
    thread.start()
    assert process.stdout is not None
    try:
        for line in process.stdout:
            stdout_lines.append(_forward(line, on_output))
    finally:
        returncode = process.wait()
        thread.join()
    return subprocess.CompletedProcess(
        args,
        returncode,
        stdout="\n".join(stdout_lines),
        stderr="\n".join(stderr_lines),
    )


def _forward(line: str, on_output: Callable[[str], None] | None) -> str:
    text = line.rstrip("\r\n")
    if on_output is not None and text:
        on_output(text)
    return text
