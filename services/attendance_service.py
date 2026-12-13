"""SQLite-backed attendance session and record management for AttendAI V2."""

from datetime import datetime, timedelta
import sqlite3
import time

from database.db_manager import DatabaseManager


class AttendanceService:
    """Manages V2 attendance sessions, historical rosters, and SQLite records."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def start_session(
        self,
        subject_id: int,
        class_id: int,
        duration_seconds: int,
        roster_students: list[dict],
    ) -> dict:
        """Create a new Active session and snapshot the eligible student roster."""
        if not roster_students:
            raise ValueError("Cannot start session: selected subject has no enrolled students.")

        now_dt = datetime.now()
        session_id = now_dt.strftime("%Y%m%d_%H%M%S")
        deadline_dt = now_dt + timedelta(seconds=duration_seconds)

        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO attendance_sessions (
                    session_id, subject_id, class_id, session_date,
                    start_time, deadline, duration_seconds, session_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Active')
                """,
                (
                    session_id,
                    subject_id,
                    class_id,
                    now_dt.strftime("%Y-%m-%d"),
                    now_dt.isoformat(),
                    deadline_dt.isoformat(),
                    duration_seconds,
                ),
            )
            for st in roster_students:
                conn.execute(
                    """
                    INSERT INTO session_roster (
                        session_id, student_id, registration_number_snapshot, student_name_snapshot
                    ) VALUES (?, ?, ?, ?)
                    """,
                    (
                        session_id,
                        st["student_id"],
                        st["registration_number"],
                        st["student_name"],
                    ),
                )

        return {
            "session_id": session_id,
            "start_dt": now_dt,
            "deadline_dt": deadline_dt,
            "monotonic_deadline": time.monotonic() + max(0.0, float(duration_seconds)),
            "roster_map": {st["registration_number"]: st for st in roster_students},
        }

    def mark_present(
        self,
        session_id: str,
        student_id: int,
        deadline_dt: datetime,
        now_dt: datetime | None = None,
    ) -> str:
        """Record attendance in SQLite if within deadline and in session roster.

        Returns: 'marked', 'already_marked', 'expired', or 'not_in_roster'.
        """
        current = now_dt or datetime.now()
        if current >= deadline_dt:
            return "expired"

        punch_str = current.strftime("%H:%M:%S")
        with self.db.transaction() as conn:
            in_roster = conn.execute(
                "SELECT 1 FROM session_roster WHERE session_id = ? AND student_id = ?",
                (session_id, student_id),
            ).fetchone()
            if in_roster is None:
                return "not_in_roster"

            try:
                conn.execute(
                    """
                    INSERT INTO attendance_records (
                        session_id, student_id, punch_time, attendance_status
                    ) VALUES (?, ?, ?, 'Present')
                    """,
                    (session_id, student_id, punch_str),
                )
                return "marked"
            except sqlite3.IntegrityError:
                return "already_marked"

    def finalize_session(self, session_id: str, status: str = "Completed") -> None:
        """Update session end_time and status."""
        end_str = datetime.now().isoformat()
        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE attendance_sessions
                SET end_time = ?, session_status = ?
                WHERE session_id = ?
                """,
                (end_str, status, session_id),
            )

    def get_session_records(self, session_id: str) -> list[dict]:
        """Return committed attendance records for a session."""
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT r.registration_number_snapshot AS registration_number,
                       r.student_name_snapshot AS student_name,
                       ar.punch_time,
                       ar.attendance_status
                FROM attendance_records ar
                JOIN session_roster r
                  ON r.session_id = ar.session_id AND r.student_id = ar.student_id
                WHERE ar.session_id = ?
                ORDER BY ar.punch_time ASC
                """,
                (session_id,),
            ).fetchall()
            return [dict(r) for r in rows]
