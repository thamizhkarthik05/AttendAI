"""Attendance session lifecycle, monotonic countdown timer, and JSON metadata."""

from datetime import datetime, timedelta
import json
import logging
from pathlib import Path
import time

logger = logging.getLogger(__name__)


class SessionManager:
    """Manages attendance session timing, deadlines, and JSON metadata persistence."""

    def __init__(
        self,
        attendance_dir: Path,
        duration_seconds: int,
        session_id: str | None = None,
        start_dt: datetime | None = None,
        deadline_dt: datetime | None = None,
        metadata_path: Path | None = None,
    ) -> None:
        self.attendance_dir = attendance_dir
        self.attendance_dir.mkdir(parents=True, exist_ok=True)
        self.duration_seconds = duration_seconds

        now_dt = start_dt or datetime.now()
        self.session_id = session_id or now_dt.strftime("%Y%m%d_%H%M%S")
        self.start_dt = now_dt
        self.deadline_dt = deadline_dt or (self.start_dt + timedelta(seconds=duration_seconds))
        self.status = "active"

        self.metadata_path = metadata_path or (
            self.attendance_dir / f"session_{self.session_id}.json"
        )

        # Monotonic clock tracking for the active run
        remaining = (self.deadline_dt - datetime.now()).total_seconds()
        self._monotonic_deadline = time.monotonic() + max(0.0, remaining)

        if not self.metadata_path.exists():
            self._save_metadata()

    def _save_metadata(self) -> None:
        """Persist session metadata to JSON."""
        payload = {
            "session_id": self.session_id,
            "start_time": self.start_dt.isoformat(),
            "deadline": self.deadline_dt.isoformat(),
            "duration_seconds": self.duration_seconds,
            "status": self.status,
        }
        try:
            with self.metadata_path.open("w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
        except OSError as exc:
            raise OSError(
                f"Failed to save session metadata to '{self.metadata_path}': {exc}"
            ) from exc

    @classmethod
    def resume_session(cls, metadata_path: Path) -> "SessionManager":
        """Resume an existing session from its JSON metadata file, preserving its deadline."""
        if not metadata_path.exists():
            raise FileNotFoundError(
                f"Session metadata file not found: '{metadata_path}'."
            )

        try:
            with metadata_path.open("r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError) as exc:
            raise ValueError(
                f"Corrupted or unreadable session metadata '{metadata_path}': {exc}"
            ) from exc

        required_keys = {"session_id", "start_time", "deadline", "duration_seconds"}
        if not required_keys.issubset(data.keys()):
            raise ValueError(
                f"Session metadata '{metadata_path}' is missing required fields."
            )

        try:
            start_dt = datetime.fromisoformat(data["start_time"])
            deadline_dt = datetime.fromisoformat(data["deadline"])
        except ValueError as exc:
            raise ValueError(
                f"Invalid timestamp format in session metadata '{metadata_path}': {exc}"
            ) from exc

        return cls(
            attendance_dir=metadata_path.parent,
            duration_seconds=int(data["duration_seconds"]),
            session_id=str(data["session_id"]),
            start_dt=start_dt,
            deadline_dt=deadline_dt,
            metadata_path=metadata_path,
        )

    def remaining_seconds(self) -> float:
        """Return remaining seconds until the session deadline (0.0 if expired)."""
        return max(0.0, self._monotonic_deadline - time.monotonic())

    def is_active(self) -> bool:
        """Return True if the session is still within its attendance window.

        Boundary rule: at exact deadline (remaining == 0.0), attendance is rejected.
        """
        return self.remaining_seconds() > 0.0

    def format_remaining_time(self) -> str:
        """Format remaining time as MM:SS."""
        total_secs = int(self.remaining_seconds())
        minutes, seconds = divmod(total_secs, 60)
        return f"{minutes:02d}:{seconds:02d}"

    def finalize(self, completion_status: str = "Completed") -> None:
        """Mark the session as finalized and update metadata."""
        self.status = completion_status
        self._save_metadata()
