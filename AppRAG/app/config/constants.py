# Constantes fixas do app (extensões aceitas, chunk_size, nomes de índices)
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
CONFIG_ENV_PATH = BASE_DIR / "config.env"
DATA_DIR = BASE_DIR / "data"
TEMP_DIR = DATA_DIR / "temp"

SUPPORTED_EXTENSIONS = {".txt", ".md", ".pdf"}

DEFAULT_CHUNK_SIZE = 800
DEFAULT_CHUNK_OVERLAP = 120
DEFAULT_TOP_K = 4

REDIS_INDEX_NAME = "documents_idx"
REDIS_KEY_PREFIX = "document:"