"""Background QThread worker with verbose start/completion/traceback logging."""
from __future__ import annotations

import time
import traceback
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QThread, Signal


class _TaskWorker(QThread):
    log_line = Signal(str)
    finished_ok = Signal(object, int)
    finished_err = Signal(str, str, int)

    def __init__(self, fn: Callable[..., Any], kwargs: dict[str, Any]) -> None:
        super().__init__()
        self._fn = fn
        self._kwargs = kwargs

    def run(self) -> None:
        t0 = time.perf_counter()
        try:
            res = self._fn(report=self.log_line.emit, **self._kwargs)
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            self.finished_ok.emit(res, elapsed_ms)
        except Exception as exc:
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)).strip()
            self.finished_err.emit(f"{type(exc).__name__}: {exc}", tb, elapsed_ms)


class BackgroundRunner(QObject):
    log = Signal(str)
    busy_changed = Signal(bool)

    def __init__(self) -> None:
        super().__init__()
        self._worker: _TaskWorker | None = None

    @property
    def busy(self) -> bool:
        return self._worker is not None and self._worker.isRunning()

    def submit(
        self,
        title: str,
        fn: Callable[..., Any],
        *,
        on_done: Callable[[Any, int], None] | None = None,
        on_error: Callable[[str, str, int], None] | None = None,
        **kwargs: Any,
    ) -> bool:
        if self.busy:
            self.log.emit(f"[WORKER_BUSY] Rejected '{title}' because another task is still active.")
            return False
        self.log.emit(f"[WORKER_START] {title}")
        self.busy_changed.emit(True)
        worker = _TaskWorker(fn, kwargs)
        self._worker = worker
        worker.log_line.connect(self.log.emit)

        def _ok(result: Any, elapsed_ms: int) -> None:
            self.busy_changed.emit(False)
            self._worker = None
            self.log.emit(f"[WORKER_DONE] {title} finished in {elapsed_ms}ms")
            if on_done is not None:
                on_done(result, elapsed_ms)

        def _err(msg: str, tb: str, elapsed_ms: int) -> None:
            self.busy_changed.emit(False)
            self._worker = None
            self.log.emit(f"[WORKER_ERROR] {title} failed in {elapsed_ms}ms -> {msg}\n{tb}")
            if on_error is not None:
                on_error(msg, tb, elapsed_ms)

        worker.finished_ok.connect(_ok)
        worker.finished_err.connect(_err)
        worker.start()
        return True
