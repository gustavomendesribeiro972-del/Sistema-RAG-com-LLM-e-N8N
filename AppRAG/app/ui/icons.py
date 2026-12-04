from pathlib import Path
from PyQt6.QtCore import QSize
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QAbstractButton

# Aponta para <raiz_do_projeto>/assets/icons
PROJECT_ROOT = Path(__file__).resolve().parents[2]
ICONS_DIR = PROJECT_ROOT / "assets" / "icons"


def load_icon(name: str) -> QIcon:
    candidate = ICONS_DIR / name
    if candidate.is_file():
        return QIcon(str(candidate))
    stem = Path(name).stem
    for ext in (".svg", ".png", ".ico"):
        file_path = ICONS_DIR / f"{stem}{ext}"
        if file_path.is_file():
            return QIcon(str(file_path))
    return QIcon()


def apply_button_icon(button: QAbstractButton, icon_name: str, size: int = 20) -> None:
    icon = load_icon(icon_name)
    if not icon.isNull():
        button.setIcon(icon)
        button.setIconSize(QSize(size, size))