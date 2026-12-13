"""Subject management and student-subject enrollment service."""

import sqlite3
from database.db_manager import DatabaseManager


class SubjectService:
    """Handles subject CRUD, student enrollments, and session roster snapshots."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def create_subject(
        self,
        course_code: str,
        course_name: str,
        class_id: int,
        faculty_name: str = "",
        slot: str = "",
    ) -> int:
        if not course_code.strip() or not course_name.strip():
            raise ValueError("Course code and course name are required.")
        with self.db.transaction() as conn:
            try:
                cur = conn.execute(
                    """
                    INSERT INTO subjects (course_code, course_name, class_id, faculty_name, slot)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        course_code.strip(),
                        course_name.strip(),
                        class_id,
                        faculty_name.strip(),
                        slot.strip(),
                    ),
                )
                return int(cur.lastrowid)
            except sqlite3.IntegrityError as exc:
                raise ValueError(
                    f"Subject '{course_code}' already exists for this class."
                ) from exc

    def update_subject(
        self,
        subject_id: int,
        course_code: str,
        course_name: str,
        class_id: int,
        faculty_name: str = "",
        slot: str = "",
    ) -> None:
        if not course_code.strip() or not course_name.strip():
            raise ValueError("Course code and course name are required.")
        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE subjects
                SET course_code = ?, course_name = ?, class_id = ?, faculty_name = ?, slot = ?
                WHERE subject_id = ?
                """,
                (
                    course_code.strip(),
                    course_name.strip(),
                    class_id,
                    faculty_name.strip(),
                    slot.strip(),
                    subject_id,
                ),
            )

    def deactivate_subject(self, subject_id: int) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE subjects SET is_active = 0 WHERE subject_id = ?",
                (subject_id,),
            )

    def list_subjects(
        self,
        class_id: int | None = None,
        search_query: str = "",
        include_inactive: bool = False,
    ) -> list[dict]:
        query = """
            SELECT sub.*, c.class_name, c.section,
                   COUNT(se.enrollment_id) AS enrolled_count
            FROM subjects sub
            JOIN classes c ON c.class_id = sub.class_id
            LEFT JOIN subject_enrollments se
                ON se.subject_id = sub.subject_id AND se.is_active = 1
            WHERE 1=1
        """
        params: list[object] = []
        if not include_inactive:
            query += " AND sub.is_active = 1"
        if class_id is not None:
            query += " AND sub.class_id = ?"
            params.append(class_id)
        if search_query.strip():
            like = f"%{search_query.strip()}%"
            query += " AND (sub.course_code LIKE ? OR sub.course_name LIKE ?)"
            params.extend([like, like])

        query += " GROUP BY sub.subject_id ORDER BY sub.course_code"
        with self.db.connect() as conn:
            return [dict(r) for r in conn.execute(query, params).fetchall()]

    def enroll_student(self, student_id: int, subject_id: int) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO subject_enrollments (student_id, subject_id, is_active)
                VALUES (?, ?, 1)
                ON CONFLICT(student_id, subject_id) DO UPDATE SET is_active = 1
                """,
                (student_id, subject_id),
            )

    def unenroll_student(self, student_id: int, subject_id: int) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE subject_enrollments
                SET is_active = 0
                WHERE student_id = ? AND subject_id = ?
                """,
                (student_id, subject_id),
            )

    def get_enrolled_students(self, subject_id: int) -> list[dict]:
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT s.*
                FROM students s
                JOIN subject_enrollments se ON se.student_id = s.student_id
                WHERE se.subject_id = ? AND se.is_active = 1 AND s.is_active = 1
                ORDER BY s.registration_number
                """,
                (subject_id,),
            ).fetchall()
            return [dict(r) for r in rows]
