from typing import Any, Callable
from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import QMessageBox, QWidget


class BaseTaskWorker(QThread):
    finished_ok = pyqtSignal(object)
    finished_err = pyqtSignal(str)

    def __init__(self, fn: Callable[[], Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._fn = fn

    def run(self) -> None:
        try:
            result = self._fn()
            self.finished_ok.emit(result)
        except Exception as exc:
            self.finished_err.emit(f"{type(exc).__name__}: {exc}")


def report_error(parent: QWidget | None, err_msg: str, on_log: Callable[[str], None] | None = None, title: str = "Erro na operação") -> None:
    line = f"[ERRO] {err_msg}"
    print(line, flush=True)
    if on_log:
        try:
            on_log(line)
        except Exception:
            pass
    if parent is not None:
        QMessageBox.critical(parent, title, err_msg)

def run_in_worker(
    parent: QWidget,
    workers_list: list[BaseTaskWorker],
    fn: Callable[[], Any],
    on_success: Callable[[Any], None],
    on_log: Callable[[str], None] | None = None,
    on_error: Callable[[str], None] | None = None,
) -> BaseTaskWorker:
    worker = BaseTaskWorker(fn, parent)
    workers_list.append(worker)

    def _on_finished() -> None:
        if worker in workers_list:
            workers_list.remove(worker)
        worker.deleteLater()

    def _handle_ok(result: Any) -> None:
        on_success(result)

    def _handle_err(err_msg: str) -> None:
        report_error(parent, err_msg, on_log=on_log)
        if on_error:
            on_error(err_msg)

    worker.finished_ok.connect(_handle_ok)
    worker.finished_err.connect(_handle_err)
    worker.finished.connect(_on_finished)
    worker.start()
    return worker