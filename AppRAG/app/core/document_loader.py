import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from pypdf import PdfReader
from app.config import SUPPORTED_EXTENSIONS

#Extracts plain text from supported document formats (.txt, .md, .pdf):
class DocumentLoader:
    @staticmethod
    def load_text(file_path: str | Path) -> str:
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {path}.")
        
        ext = path.suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            raise ValueError(
                f"Unsupported file extension '{ext}'. Allowed: {sorted(SUPPORTED_EXTENSIONS)}"
            )

        if ext in {".txt", ".md"}:
            return path.read_text(encoding="utf-8", errors="replace").strip()

        if ext == ".pdf":
            reader = PdfReader(str(path))
            pages = [page.extract_text() or "" for page in reader.pages]
            return "\n".join(pages).strip()

        return ""