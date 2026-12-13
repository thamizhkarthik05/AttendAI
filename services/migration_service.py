"""Legacy Version 1 CSV and JSON attendance migration service."""

import csv
import json
from pathlib import Path

import config
from database.db_manager import DatabaseManager


class MigrationService:
    """Safely imports Version 1 attendance CSVs and session JSONs into SQLite."""

    def __init__(
        self,
        db: DatabaseManager,
        attendance_dir: Path = config.ATTENDANCE_DIR,
    ) -> None:
        self.db = db
        self.attendance_dir = attendance_dir

    def import_legacy_attendance(self, dry_run: bool = False) -> dict[str, int | list[str]]:
        """Import V1 attendance_*.csv files as Legacy sessions without duplicates."""
        if not self.attendance_dir.exists():
            return {"sessions_imported": 0, "records_imported": 0, "skipped": 0, "errors": []}

        csv_files = sorted(self.attendance_dir.glob("attendance_*.csv"))
        sessions_imported = 0
        records_imported = 0
        skipped = 0
        errors: list[str] = []

        for csv_path in csv_files:
            source_id = csv_path.name
            with self.db.connect() as conn:
                already = conn.execute(
                    "SELECT 1 FROM import_history WHERE source_identifier = ?",
                    (source_id,),
                ).fetchone()
                if already is not None:
                    skipped += 1
                    continue

            try:
                with csv_path.open("r", newline="", encoding="utf-8") as f:
                    rows = list(csv.DictReader(f))
            except OSError as exc:
                errors.append(f"Failed to read {csv_path.name}: {exc}")
                continue

            if not rows:
                skipped += 1
                continue

            session_id = (rows[0].get("SessionID") or csv_path.stem.replace("attendance_", "")).strip()
            session_date = (rows[0].get("Date") or "").strip()
            meta_path = self.attendance_dir / f"session_{session_id}.json"
            start_time = session_date
            deadline = session_date
            duration_seconds = 900

            if meta_path.exists():
                try:
                    meta = json.loads(meta_path.read_text(encoding="utf-8"))
                    start_time = meta.get("start_time", start_time)
                    deadline = meta.get("deadline", deadline)
                    duration_seconds = int(meta.get("duration_seconds", 900))
                except (OSError, json.JSONDecodeError, ValueError):
                    pass

            if dry_run:
                sessions_imported += 1
                records_imported += len(rows)
                continue

            with self.db.transaction() as conn:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO attendance_sessions (
                        session_id, subject_id, class_id, session_date,
                        start_time, deadline, end_time, duration_seconds, session_status
                    ) VALUES (?, NULL, NULL, ?, ?, ?, '', ?, 'Legacy')
                    """,
                    (session_id, session_date, start_time, deadline, duration_seconds),
                )

                imported_for_file = 0
                for row in rows:
                    reg_no = (row.get("RegistrationNumber") or "").strip()
                    name = (row.get("Name") or "").strip()
                    punch_time = (row.get("PunchTime") or "").strip()
                    status = (row.get("Status") or "Present").strip()
                    if not reg_no:
                        continue

                    st_row = conn.execute(
                        "SELECT student_id FROM students WHERE registration_number = ?",
                        (reg_no,),
                    ).fetchone()
                    if st_row is None:
                        cur = conn.execute(
                            """
                            INSERT INTO students (
                                registration_number, student_name, programme, class_id, photo_directory
                            ) VALUES (?, ?, '', NULL, ?)
                            """,
                            (reg_no, name or reg_no, f"students/{reg_no}_{name}"),
                        )
                        student_id = int(cur.lastrowid)
                    else:
                        student_id = int(st_row["student_id"])

                    conn.execute(
                        """
                        INSERT OR IGNORE INTO session_roster (
                            session_id, student_id, registration_number_snapshot, student_name_snapshot
                        ) VALUES (?, ?, ?, ?)
                        """,
                        (session_id, student_id, reg_no, name or reg_no),
                    )
                    cur_rec = conn.execute(
                        """
                        INSERT OR IGNORE INTO attendance_records (
                            session_id, student_id, punch_time, attendance_status
                        ) VALUES (?, ?, ?, ?)
                        """,
                        (session_id, student_id, punch_time, status),
                    )
                    if cur_rec.rowcount > 0:
                        imported_for_file += 1

                conn.execute(
                    """
                    INSERT INTO import_history (source_type, source_identifier, records_imported)
                    VALUES ('legacy_csv', ?, ?)
                    """,
                    (source_id, imported_for_file),
                )
                sessions_imported += 1
                records_imported += imported_for_file

        return {
            "sessions_imported": sessions_imported,
            "records_imported": records_imported,
            "skipped": skipped,
            "errors": errors,
        }
