"""Console and file progress logging for on-site runs."""

from __future__ import annotations

import sys
import time
from datetime import datetime
from pathlib import Path

from scripts.onsite.schema import CheckResult


class ProgressLogger:
    """Lightweight progress lines for terminal + run_log file."""

    def __init__(
        self,
        output_dir: Path | None = None,
        *,
        quiet: bool = False,
        verbose: bool = False,
    ) -> None:
        self.quiet = quiet
        self.verbose = verbose
        self._lines: list[str] = []
        self._phase_start = time.time()
        self._log_path: Path | None = None
        if output_dir is not None:
            output_dir.mkdir(parents=True, exist_ok=True)
            today = datetime.now().strftime("%Y-%m-%d")
            self._log_path = output_dir / f"run_log_{today}.txt"

    def _emit(self, line: str) -> None:
        self._lines.append(line)
        if not self.quiet:
            print(line, flush=True)

    def start(self, data_dir: Path) -> None:
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._emit(f"NIDS validation started — {ts}")
        self._emit(f"[data-dir] {data_dir}")

    def phase_begin(self, name: str) -> None:
        self._phase_start = time.time()
        if self.verbose:
            self._emit(f"[phase] {name} ...")

    def phase_done(self, name: str, detail: str = "") -> None:
        elapsed = time.time() - self._phase_start
        suffix = f" — {detail}" if detail else ""
        self._emit(f"[phase] {name} done ({elapsed:.1f}s){suffix}")

    def load(self, label: str) -> None:
        if self.verbose or not self.quiet:
            self._emit(f"[load] {label}")

    def check(self, result: CheckResult, elapsed: float | None = None) -> None:
        if self.quiet:
            return
        dur = f" ({elapsed:.1f}s)" if elapsed is not None and elapsed >= 1.0 else ""
        dots = "." * max(1, 28 - len(result.name))
        self._emit(f"[check] {result.name} {dots} {result.status}{dur}")

    def info(self, message: str) -> None:
        if self.verbose:
            self._emit(f"[info] {message}")

    def finish(self, checks: list[CheckResult], output_dir: Path) -> Path | None:
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._emit(f"NIDS validation finished — {ts}")
        counts = {"PASS": 0, "FLAG": 0, "FAIL": 0}
        for c in checks:
            counts[c.status] = counts.get(c.status, 0) + 1
        self._emit(
            f"=== Summary: PASS {counts['PASS']} | "
            f"FLAG {counts['FLAG']} | FAIL {counts['FAIL']} ==="
        )
        if self._log_path is not None:
            self._log_path.write_text("\n".join(self._lines) + "\n", encoding="utf-8")
            if not self.quiet:
                print(f"Log: {self._log_path}", flush=True)
            return self._log_path
        return None


class TimedCheck:
    """Context helper to time individual checks."""

    def __init__(self, log: ProgressLogger) -> None:
        self.log = log
        self._start = 0.0
        self.result: CheckResult | None = None

    def __enter__(self) -> TimedCheck:
        self._start = time.time()
        return self

    def __exit__(self, *args: object) -> None:
        if self.result is not None:
            self.log.check(self.result, time.time() - self._start)

    def complete(self, result: CheckResult) -> CheckResult:
        self.result = result
        return result
