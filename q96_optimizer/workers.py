"""Qt background worker utilities so ADB calls never block the UI thread."""

from __future__ import annotations

import traceback
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QRunnable, Signal, Slot


class WorkerSignals(QObject):
    """Signals emitted by an async AdbWorker task (must live on the GUI thread)."""

    result = Signal(object)
    error = Signal(Exception, str)
    finished = Signal()


class AdbWorker(QRunnable):
    """QRunnable executing a callable off the main GUI thread safely."""

    def __init__(
        self,
        fn: Callable[..., Any],
        *args: Any,
        parent: QObject | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__()
        self.fn = fn
        self.args = args
        self.kwargs = kwargs
        self.signals = WorkerSignals(parent)
        # Prevent C++ QThreadPool from deleting QRunnable while Python/queued signals still reference it.
        self.setAutoDelete(False)

    @Slot()
    def run(self) -> None:
        try:
            value = self.fn(*self.args, **self.kwargs)
        except Exception as exc:  # noqa: BLE001
            self.signals.error.emit(exc, traceback.format_exc())
        else:
            self.signals.result.emit(value)
        finally:
            self.signals.finished.emit()
