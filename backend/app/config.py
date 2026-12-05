import os
import logging
from pathlib import Path
from typing import List


def _load_dotenv(env_path: Path) -> None:
    """Lightweight .env loader without extra runtime dependencies."""
    if not env_path.exists():
        return
    try:
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val
    except Exception:
        pass


# Base directories for the backend
BASE_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BASE_DIR.parent
_load_dotenv(ROOT_DIR / ".env")
_load_dotenv(BASE_DIR / ".env")

DATA_DIR = ROOT_DIR / "data"
DEMO_SCENARIOS_DIR = DATA_DIR / "demo_scenarios"
STATIC_DIR = BASE_DIR / "static"
OVERLAYS_DIR = STATIC_DIR / "overlays"
REPORTS_DIR = STATIC_DIR / "reports"
SAMPLES_DIR = STATIC_DIR / "samples"
THUMBS_DIR = STATIC_DIR / "thumbs"
LOGS_DIR = BASE_DIR / "logs"

# Ensure runtime directories exist
for folder in [DATA_DIR, DEMO_SCENARIOS_DIR, STATIC_DIR, OVERLAYS_DIR, REPORTS_DIR, SAMPLES_DIR, THUMBS_DIR, LOGS_DIR]:
    folder.mkdir(parents=True, exist_ok=True)


def configure_logging(debug: bool = True) -> None:
    """Configures structured application logging."""
    level = logging.DEBUG if debug else logging.INFO
    root_logger = logging.getLogger()
    if not root_logger.handlers:
        logging.basicConfig(
            level=level,
            format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S"
        )
    else:
        root_logger.setLevel(level)
    for noisy_lib in ("PIL", "pydot", "urllib3", "matplotlib", "multipart"):
        logging.getLogger(noisy_lib).setLevel(logging.WARNING)


class Settings:
    PROJECT_NAME: str = "SatQuery AI"
    VERSION: str = "1.2.0"
    SIH_PS_ID: str = "26167"
    THEME: str = "Space Technology"
    ORGANIZATION: str = "ISRO / Department of Space"

    # Environment & Device
    ENV: str = os.environ.get("APP_ENV", "development").strip().lower()
    DEVICE: str = "cuda" if os.environ.get("USE_CUDA", "0") == "1" else "cpu"
    DEBUG: bool = os.environ.get("DEBUG", "true").lower() == "true"

    # Security & Rate Limiting
    CORS_ORIGINS_RAW: str = os.environ.get(
        "CORS_ORIGINS",
        "http://localhost:3000,http://localhost:8000,http://127.0.0.1:8000,http://127.0.0.1:3000"
    )
    RATE_LIMIT_RPM: int = int(os.environ.get("RATE_LIMIT_RPM", "120"))
    MAX_SESSION_TRACES: int = int(os.environ.get("MAX_SESSION_TRACES", "100"))

    # Image constraints
    MAX_IMAGE_SIZE_MB: int = int(os.environ.get("MAX_IMAGE_SIZE_MB", "50"))
    MAX_DIMENSION: int = int(os.environ.get("MAX_DIMENSION", "4096"))
    MAX_IMAGE_PIXELS: int = int(os.environ.get("MAX_IMAGE_PIXELS", "67108864"))  # 8192x8192 max
    DEFAULT_CONFIDENCE_THRESHOLD: float = 0.50

    # Database & Storage
    SQLITE_DB_PATH: Path = Path(os.environ.get("SQLITE_DB_PATH", str(DATA_DIR / "satquery.db")))

    # Static paths
    BASE_DIR: Path = BASE_DIR
    ROOT_DIR: Path = ROOT_DIR
    DATA_DIR: Path = DATA_DIR
    DEMO_SCENARIOS_DIR: Path = DEMO_SCENARIOS_DIR
    STATIC_DIR: Path = STATIC_DIR
    OVERLAYS_DIR: Path = OVERLAYS_DIR
    REPORTS_DIR: Path = REPORTS_DIR
    SAMPLES_DIR: Path = SAMPLES_DIR
    THUMBS_DIR: Path = THUMBS_DIR
    LOGS_DIR: Path = LOGS_DIR

    @property
    def cors_origins(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS_RAW.split(",") if o.strip()]


settings = Settings()
configure_logging(settings.DEBUG)
