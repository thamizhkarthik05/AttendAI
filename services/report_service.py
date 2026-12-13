"""Reporting, analytics, attendance history, and safe CSV export service."""

import csv
from pathlib import Path

from database.db_manager import DatabaseManager

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
FINALIZED_STATUSES = ("Completed", "Finalized")


def sanitize_csv_cell(value: object) -> str:
    """Protect against CSV formula injection in spreadsheet applications."""
    text = "" if value is None else str(value)
    if text.startswith(FORMULA_PREFIXES):
        return "'" + text
    return text


class ReportService:
    """Provides dashboard metrics, session history, analytics, and CSV exports."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def get_dashboard_metrics(self) -> dict[str, int]:
        with self.db.connect() as conn:
            active_students = conn.execute(
                "SELECT COUNT(*) FROM students WHERE is_active = 1"
            ).fetchone()[0]
            total_classes = conn.execute(
                "SELECT COUNT(*) FROM classes WHERE is_active = 1"
            ).fetchone()[0]
            total_subjects = conn.execute(
                "SELECT COUNT(*) FROM subjects WHERE is_active = 1"
            ).fetchone()[0]
            finalized_sessions = conn.execute(
                "SELECT COUNT(*) FROM attendance_sessions WHERE session_status IN ('Completed', 'Finalized')"
            ).fetchone()[0]
        return {
            "active_students": active_students,
            "total_classes": total_classes,
            "total_subjects": total_subjects,
            "finalized_sessions": finalized_sessions,
        }

    def list_sessions(
        self,
        subject_id: int | None = None,
        class_id: int | None = None,
        status: str | None = None,
    ) -> list[dict]:
        query = """
            SELECT s.session_id, s.session_date, s.start_time, s.end_time,
                   s.session_status,
                   sub.course_code, sub.course_name,
                   c.class_name, c.section,
                   (SELECT COUNT(*) FROM session_roster sr WHERE sr.session_id = s.session_id) AS eligible_count,
                   (SELECT COUNT(*) FROM attendance_records ar WHERE ar.session_id = s.session_id) AS present_count
            FROM attendance_sessions s
            LEFT JOIN subjects sub ON sub.subject_id = s.subject_id
            LEFT JOIN classes c ON c.class_id = s.class_id
            WHERE 1=1
        """
        params: list[object] = []
        if subject_id is not None:
            query += " AND s.subject_id = ?"
            params.append(subject_id)
        if class_id is not None:
            query += " AND s.class_id = ?"
            params.append(class_id)
        if status and status != "All":
            query += " AND s.session_status = ?"
            params.append(status)
        query += " ORDER BY s.created_at DESC"

        with self.db.connect() as conn:
            rows = [dict(r) for r in conn.execute(query, params).fetchall()]
            for r in rows:
                if r["session_status"] == "Legacy" or r["eligible_count"] == 0:
                    r["percentage_display"] = "N/A"
                else:
                    pct = (r["present_count"] / r["eligible_count"]) * 100.0
                    r["percentage_display"] = f"{pct:.1f}%"
            return rows

    def get_session_details(self, session_id: str) -> list[dict]:
        """Return all roster students for a session with their attendance status."""
        with self.db.connect() as conn:
            sess = conn.execute(
                "SELECT session_status FROM attendance_sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            if sess is None:
                return []
            is_finalized = sess["session_status"] in FINALIZED_STATUSES
            missing_label = "Absent" if is_finalized else "Not Marked"

            rows = conn.execute(
                """
                SELECT sr.registration_number_snapshot AS registration_number,
                       sr.student_name_snapshot AS student_name,
                       COALESCE(ar.punch_time, '-') AS punch_time,
                       COALESCE(ar.attendance_status, ?) AS status
                FROM session_roster sr
                LEFT JOIN attendance_records ar
                  ON ar.session_id = sr.session_id AND ar.student_id = sr.student_id
                WHERE sr.session_id = ?
                ORDER BY sr.registration_number_snapshot
                """,
                (missing_label, session_id),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_student_attendance_summary(
        self, min_threshold: float = 75.0
    ) -> list[dict]:
        """Calculate attendance percentage per active student across finalized sessions."""
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT st.student_id, st.registration_number, st.student_name,
                       COUNT(DISTINCT CASE
                           WHEN s.session_status IN ('Completed', 'Finalized')
                           THEN sr.session_id END) AS eligible_sessions,
                       COUNT(DISTINCT CASE
                           WHEN s.session_status IN ('Completed', 'Finalized')
                            AND ar.attendance_id IS NOT NULL
                           THEN sr.session_id END) AS attended_sessions
                FROM students st
                LEFT JOIN session_roster sr ON sr.student_id = st.student_id
                LEFT JOIN attendance_sessions s ON s.session_id = sr.session_id
                LEFT JOIN attendance_records ar
                  ON ar.session_id = sr.session_id AND ar.student_id = sr.student_id
                WHERE st.is_active = 1
                GROUP BY st.student_id
                ORDER BY st.registration_number
                """
            ).fetchall()

        results: list[dict] = []
        for r in rows:
            eligible = r["eligible_sessions"]
            attended = r["attended_sessions"]
            if eligible == 0:
                pct = None
                pct_str = "Not Available"
                shortage = False
            else:
                pct = (attended / eligible) * 100.0
                pct_str = f"{pct:.1f}%"
                shortage = pct < min_threshold
            results.append(
                {
                    "student_id": r["student_id"],
                    "registration_number": r["registration_number"],
                    "student_name": r["student_name"],
                    "eligible_sessions": eligible,
                    "attended_sessions": attended,
                    "percentage": pct,
                    "percentage_display": pct_str,
                    "below_threshold": shortage,
                }
            )
        return results

    def export_to_csv(
        self, output_path: Path, headers: list[str], rows: list[list[object]]
    ) -> Path:
        """Write sanitized rows to CSV."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([sanitize_csv_cell(h) for h in headers])
            for row in rows:
                writer.writerow([sanitize_csv_cell(cell) for cell in row])
        return output_path
