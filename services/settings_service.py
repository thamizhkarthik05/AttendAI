"""Local application and camera settings persistence (ignored by Git)."""

from dataclasses import asdict, dataclass
import json
from pathlib import Path

import config

CAMERA_DISPLAY_TO_TYPE: dict[str, str] = {
    "Built-in Webcam": "local",
    "External USB Camera": "local",
    "Smartphone / IP Camera (HTTP)": "ip_stream",
    "Network Camera (RTSP)": "ip_stream",
}

PROCESSING_WIDTH_OPTIONS: dict[str, int] = {
    "320 pixels — Low resource usage": 320,
    "640 pixels — Recommended": 640,
    "960 pixels — Higher detail": 960,
    "1280 pixels — High resource usage": 1280,
}

THEME_DISPLAY_TO_VALUE: dict[str, str] = {
    "Dark Mode": "Dark",
    "Light Mode": "Light",
    "System Default": "System",
}


@dataclass
class AppSettings:
    """User-configurable settings stored in local_settings.json."""

    theme: str = "Dark"
    camera_type: str = "local"  # "local" or "ip_stream"
    camera_index: int = config.CAMERA_INDEX
    camera_url: str = ""
    target_frame_width: int = config.TARGET_FRAME_WIDTH
    open_timeout_ms: int = config.CAMERA_OPEN_TIMEOUT_MS
    read_timeout_ms: int = config.CAMERA_READ_TIMEOUT_MS
    default_duration_seconds: int = config.SESSION_DURATION_SECONDS
    min_attendance_pct: float = config.DEFAULT_MIN_ATTENDANCE_PCT
    export_dir: str = str(config.ATTENDANCE_DIR)

    def get_camera_source(self) -> int | str:
        """Return the active camera source (int index or stream URL)."""
        if self.camera_type == "ip_stream":
            url = self.camera_url.strip()
            if not url:
                raise ValueError(
                    "IP stream camera is selected, but Camera URL is empty. "
                    "Please enter a valid HTTP or RTSP stream URL in Settings."
                )
            return url
        return int(self.camera_index)


class SettingsService:
    """Loads and saves AppSettings to a local JSON file."""

    def __init__(self, settings_path: Path = config.LOCAL_SETTINGS_PATH) -> None:
        self.settings_path = settings_path

    def load(self) -> AppSettings:
        """Load settings from disk, returning defaults if missing or invalid."""
        if not self.settings_path.exists():
            return AppSettings()
        try:
            raw = json.loads(self.settings_path.read_text(encoding="utf-8"))
            defaults = asdict(AppSettings())
            defaults.update({k: v for k, v in raw.items() if k in defaults})
            return AppSettings(**defaults)
        except (OSError, json.JSONDecodeError, TypeError):
            return AppSettings()

    def save(self, settings: AppSettings) -> None:
        """Persist settings to disk."""
        self.settings_path.parent.mkdir(parents=True, exist_ok=True)
        self.settings_path.write_text(
            json.dumps(asdict(settings), indent=2),
            encoding="utf-8",
        )
