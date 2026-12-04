from typing import Any, Callable, TYPE_CHECKING
from PyQt6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.workers.base_worker import BaseTaskWorker, run_in_worker

if TYPE_CHECKING:
    from main import AppContainer


class IngestScreen(QWidget):
    def __init__(
        self,
        container: "AppContainer",
        workers_list: list[BaseTaskWorker],
        on_log: Callable[[str], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.container = container
        self._workers = workers_list
        self._log = on_log
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        group = QGroupBox("Ingestão de Documento (.txt / .md / .pdf)")
        form = QFormLayout(group)

        file_row = QHBoxLayout()
        self.txt_file_path = QLineEdit()
        self.txt_file_path.setPlaceholderText("Selecione ou informe o caminho do arquivo")
        self.btn_browse = QPushButton("Procurar...")
        self.btn_browse.clicked.connect(self._on_browse)
        file_row.addWidget(self.txt_file_path)
        file_row.addWidget(self.btn_browse)

        self.txt_user_id = QLineEdit()
        self.txt_user_id.setPlaceholderText("Obrigatório (preenchido ao autenticar)")

        self.chk_n8n = QCheckBox("Acionar n8n na ingestão")

        self.btn_ingest = QPushButton("Ingerir Documento")
        self.btn_ingest.clicked.connect(self._on_ingest)

        form.addRow("Arquivo:", file_row)
        form.addRow("user_id:", self.txt_user_id)
        form.addRow("", self.chk_n8n)
        form.addRow(self.btn_ingest)

        layout.addWidget(group)
        layout.addStretch()

    def set_user_id(self, user_id: str | None) -> None:
        if user_id:
            self.txt_user_id.setText(str(user_id))
        else:
            self.txt_user_id.clear()

    def _on_browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Selecionar arquivo para ingestão",
            "",
            "Documentos (*.txt *.md *.pdf);;Todos os arquivos (*.*)",
        )
        if path:
            self.txt_file_path.setText(path)

    def _on_ingest(self) -> None:
        file_path = self.txt_file_path.text().strip().strip('"')
        user_id = self.txt_user_id.text().strip()
        use_n8n = self.chk_n8n.isChecked()

        if not file_path:
            QMessageBox.warning(self, "Arquivo ausente", "Selecione um arquivo para ingerir.")
            return
        if not user_id:
            QMessageBox.warning(self, "user_id obrigatório", "Informe o user_id para ingerir documentos.")
            return

        doc_service = self.container.document_service
        self._log(f"[INGESTÃO] Enviando '{file_path}' para user_id='{user_id}' (n8n={use_n8n})...")

        def _run() -> dict[str, Any]:
            res = doc_service.ingest_document(file_path, user_id=user_id, use_n8n=use_n8n)
            if isinstance(res, dict):
                return {k: v for k, v in res.items() if k != "raw_text"}
            return {"result": res}

        def _ok(res: dict[str, Any]) -> None:
            self._log(f"[INGESTÃO OK] {res}")

        run_in_worker(self, self._workers, _run, _ok, on_log=self._log)