"""Attendance CSV persistence, duplicate prevention, and summary generation."""

import csv
from dataclasses import dataclass
from datetime import datetime
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

CSV_HEADERS: list[str] = [
    "SessionID",
    "RegistrationNumber",
    "Name",
    "Date",
    "PunchTime",
    "Status",
]


@dataclass
class AttendanceSummary:
    """Summary statistics for an attendance session."""

    session_id: str
    start_time: str
    end_time: str
    total_registered: int
    total_present: int
    total_not_marked: int
    attendance_percentage: float
    csv_path: Path
    completion_status: str


class AttendanceManager:
    """Manages per-session CSV attendance records and duplicate prevention."""

    def __init__(self, attendance_dir: Path, session_id: str, csv_path: Path | None = None) -> None:
        self.attendance_dir = attendance_dir
        self.session_id = session_id
        self.attendance_dir.mkdir(parents=True, exist_ok=True)

        if csv_path is not None:
            self.csv_path = csv_path
        else:
            # Convert session_id 'YYYYMMDD_HHMMSS' to 'attendance_YYYY-MM-DD_HHMMSS.csv'
            date_part = session_id[:8]
            time_part = session_id[9:] if len(session_id) > 9 else "000000"
            formatted_date = f"{date_part[:4]}-{date_part[4:6]}-{date_part[6:8]}"
            self.csv_path = self.attendance_dir / f"attendance_{formatted_date}_{time_part}.csv"

        self.marked_students: set[str] = set()
        self._initialize_or_load_csv()

    def _initialize_or_load_csv(self) -> None:
        """Create CSV with header if new, or load existing registration numbers if resuming."""
        if self.csv_path.exists():
            try:
                with self.csv_path.open("r", newline="", encoding="utf-8") as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        reg_no = (row.get("RegistrationNumber") or "").strip()
                        if reg_no:
                            self.marked_students.add(reg_no)
            except OSError as exc:
                raise OSError(
                    f"Unable to read existing attendance CSV '{self.csv_path}': {exc}"
                ) from exc
        else:
            try:
                with self.csv_path.open("w", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    writer.writerow(CSV_HEADERS)
            except OSError as exc:
                raise OSError(
                    f"Unable to create attendance CSV '{self.csv_path}': {exc}"
                ) from exc

    def mark_attendance(
        self,
        registration_number: str,
        name: str,
        now: datetime | None = None,
    ) -> str:
        """Record attendance for a recognized student.

        Returns:
            'marked' if newly recorded,
            'already_marked' if duplicate in this session,
            'write_failed' if writing to CSV failed.
        """
        if registration_number in self.marked_students:
            return "already_marked"

        timestamp = now or datetime.now()
        date_str = timestamp.strftime("%Y-%m-%d")
        punch_time_str = timestamp.strftime("%H:%M:%S")

        row = [
            self.session_id,
            registration_number,
            name,
            date_str,
            punch_time_str,
            "Present",
        ]

        try:
            with self.csv_path.open("a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(row)
                f.flush()
        except OSError as exc:
            logger.error("Failed to write attendance to '%s': %s", self.csv_path, exc)
            return "write_failed"

        # Update in-memory set ONLY after successful CSV write
        self.marked_students.add(registration_number)
        return "marked"

    def is_marked(self, registration_number: str) -> bool:
        """Return True if the student is already marked present in this session."""
        return registration_number in self.marked_students

    def get_present_count(self) -> int:
        """Return the number of unique students marked present."""
        return len(self.marked_students)

    def generate_summary(
        self,
        total_registered: int,
        start_time: str,
        end_time: str,
        completion_status: str,
    ) -> AttendanceSummary:
        """Build the final session attendance summary."""
        present = self.get_present_count()
        not_marked = max(0, total_registered - present)
        percentage = (present / total_registered * 100.0) if total_registered > 0 else 0.0

        return AttendanceSummary(
            session_id=self.session_id,
            start_time=start_time,
            end_time=end_time,
            total_registered=total_registered,
            total_present=present,
            total_not_marked=not_marked,
            attendance_percentage=percentage,
            csv_path=self.csv_path,
            completion_status=completion_status,
        )
