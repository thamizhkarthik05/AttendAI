"""Student and Class management service backed by SQLite and local photo folders."""

import logging
from pathlib import Path
import re
import shutil
import sqlite3

import config
from database.db_manager import DatabaseManager
from face_recognition_engine import FaceRecognitionEngine
from student_loader import load_image_safe, load_students

logger = logging.getLogger(__name__)

SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9_-]+")


def sanitize_folder_component(value: str) -> str:
    """Sanitize a string for safe use in a student folder or file name."""
    cleaned = SAFE_NAME_RE.sub("_", value.strip()).strip("_")
    return cleaned or "unknown"


class StudentService:
    """Handles class CRUD, student registration, photo validation, and V1 import."""

    def __init__(
        self,
        db: DatabaseManager,
        students_dir: Path = config.STUDENTS_DIR,
    ) -> None:
        self.db = db
        self.students_dir = students_dir
        self.students_dir.mkdir(parents=True, exist_ok=True)

    # ── Class Management ──────────────────────────────────────────────────────

    def create_class(
        self,
        class_name: str,
        programme: str,
        academic_year: str = "",
        section: str = "",
    ) -> int:
        if not class_name.strip() or not programme.strip():
            raise ValueError("Class name and programme are required.")
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO classes (class_name, programme, academic_year, section)
                VALUES (?, ?, ?, ?)
                """,
                (
                    class_name.strip(),
                    programme.strip(),
                    academic_year.strip(),
                    section.strip(),
                ),
            )
            return int(cur.lastrowid)

    def update_class(
        self,
        class_id: int,
        class_name: str,
        programme: str,
        academic_year: str = "",
        section: str = "",
    ) -> None:
        if not class_name.strip() or not programme.strip():
            raise ValueError("Class name and programme are required.")
        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE classes
                SET class_name = ?, programme = ?, academic_year = ?, section = ?
                WHERE class_id = ?
                """,
                (
                    class_name.strip(),
                    programme.strip(),
                    academic_year.strip(),
                    section.strip(),
                    class_id,
                ),
            )

    def deactivate_class(self, class_id: int) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE classes SET is_active = 0 WHERE class_id = ?",
                (class_id,),
            )

    def list_classes(self, include_inactive: bool = False) -> list[dict]:
        query = """
            SELECT c.*, COUNT(s.student_id) AS active_student_count
            FROM classes c
            LEFT JOIN students s ON s.class_id = c.class_id AND s.is_active = 1
        """
        if not include_inactive:
            query += " WHERE c.is_active = 1"
        query += " GROUP BY c.class_id ORDER BY c.class_name, c.section"
        with self.db.connect() as conn:
            rows = conn.execute(query).fetchall()
            return [dict(r) for r in rows]

    # ── Student Management ────────────────────────────────────────────────────

    def validate_photo(
        self,
        image_path: Path,
        engine: FaceRecognitionEngine | None = None,
    ) -> tuple[bool, str]:
        """Validate that an image decodes and contains exactly one face (if engine given)."""
        if image_path.suffix.lower() not in config.SUPPORTED_IMAGE_EXTENSIONS:
            return False, f"Unsupported format: {image_path.suffix}"
        img = load_image_safe(image_path)
        if img is None:
            return False, "Image is corrupted or unreadable."
        if engine is not None:
            h, w = img.shape[:2]
            engine.detector.setInputSize((w, h))
            _, faces = engine.detector.detect(img)
            if faces is None or len(faces) == 0:
                return False, "No face detected in photograph."
            if len(faces) > 1:
                return False, f"Multiple faces ({len(faces)}) detected; expected 1."
        return True, "Valid"

    def register_student(
        self,
        registration_number: str,
        student_name: str,
        programme: str,
        class_id: int | None,
        photo_paths: list[Path],
        email: str = "",
        engine: FaceRecognitionEngine | None = None,
    ) -> int:
        """Register a new student, copy validated photos, and persist in SQLite."""
        reg_no = registration_number.strip()
        name = student_name.strip()
        if not reg_no or not name:
            raise ValueError("Registration number and student name are required.")
        if not photo_paths:
            raise ValueError("At least one reference photograph is required.")

        valid_photos: list[Path] = []
        for p in photo_paths:
            ok, reason = self.validate_photo(p, engine=engine)
            if not ok:
                raise ValueError(f"Invalid photo '{p.name}': {reason}")
            valid_photos.append(p)

        folder_name = f"{sanitize_folder_component(reg_no)}_{sanitize_folder_component(name.replace(' ', '_'))}"
        student_folder = self.students_dir / folder_name
        student_folder.mkdir(parents=True, exist_ok=True)

        copied_rel_paths: list[str] = []
        for idx, src in enumerate(valid_photos, start=1):
            dest = student_folder / f"photo_{idx}{src.suffix.lower()}"
            if src.resolve() != dest.resolve():
                shutil.copy2(src, dest)
            try:
                copied_rel_paths.append(str(dest.relative_to(config.BASE_DIR)))
            except ValueError:
                copied_rel_paths.append(str(dest))

        try:
            rel_dir = str(student_folder.relative_to(config.BASE_DIR))
        except ValueError:
            rel_dir = str(student_folder)

        with self.db.transaction() as conn:
            try:
                cur = conn.execute(
                    """
                    INSERT INTO students (
                        registration_number, student_name, programme, class_id, email, photo_directory
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (reg_no, name, programme.strip(), class_id, email.strip(), rel_dir),
                )
            except sqlite3.IntegrityError as exc:
                raise ValueError(
                    f"Registration number '{reg_no}' already exists."
                ) from exc

            student_id = int(cur.lastrowid)
            for rel_p in copied_rel_paths:
                conn.execute(
                    """
                    INSERT INTO student_photos (student_id, photo_path, validation_status)
                    VALUES (?, ?, 'valid')
                    """,
                    (student_id, rel_p),
                )
            return student_id

    def update_student(
        self,
        student_id: int,
        student_name: str,
        programme: str,
        class_id: int | None,
        email: str = "",
    ) -> None:
        if not student_name.strip():
            raise ValueError("Student name cannot be empty.")
        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE students
                SET student_name = ?, programme = ?, class_id = ?, email = ?,
                    updated_at = datetime('now', 'localtime')
                WHERE student_id = ?
                """,
                (student_name.strip(), programme.strip(), class_id, email.strip(), student_id),
            )

    def deactivate_student(self, student_id: int) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE students
                SET is_active = 0, updated_at = datetime('now', 'localtime')
                WHERE student_id = ?
                """,
                (student_id,),
            )

    def list_students(
        self,
        search_query: str = "",
        class_id: int | None = None,
        include_inactive: bool = False,
    ) -> list[dict]:
        query = """
            SELECT s.*, c.class_name, c.section,
                   COUNT(sp.photo_id) AS photo_count
            FROM students s
            LEFT JOIN classes c ON c.class_id = s.class_id
            LEFT JOIN student_photos sp ON sp.student_id = s.student_id
            WHERE 1=1
        """
        params: list[object] = []
        if not include_inactive:
            query += " AND s.is_active = 1"
        if class_id is not None:
            query += " AND s.class_id = ?"
            params.append(class_id)
        if search_query.strip():
            like = f"%{search_query.strip()}%"
            query += " AND (s.registration_number LIKE ? OR s.student_name LIKE ?)"
            params.extend([like, like])

        query += " GROUP BY s.student_id ORDER BY s.registration_number"
        with self.db.connect() as conn:
            return [dict(r) for r in conn.execute(query, params).fetchall()]

    def import_v1_students(self) -> dict[str, int | list[str]]:
        """Discover existing Version 1 student folders and import them into SQLite."""
        if not self.students_dir.exists():
            return {"imported": 0, "skipped": 0, "warnings": []}

        loaded, warnings = load_students(self.students_dir)
        imported = 0
        skipped = 0

        with self.db.transaction() as conn:
            for st in loaded:
                existing = conn.execute(
                    "SELECT student_id FROM students WHERE registration_number = ?",
                    (st.registration_number,),
                ).fetchone()
                if existing is not None:
                    skipped += 1
                    continue

                try:
                    rel_dir = str(st.folder_path.relative_to(config.BASE_DIR))
                except ValueError:
                    rel_dir = str(st.folder_path)

                cur = conn.execute(
                    """
                    INSERT INTO students (
                        registration_number, student_name, programme, class_id, photo_directory
                    ) VALUES (?, ?, '', NULL, ?)
                    """,
                    (st.registration_number, st.name, rel_dir),
                )
                student_id = int(cur.lastrowid)
                for img_path, _ in st.images:
                    try:
                        rel_img = str(img_path.relative_to(config.BASE_DIR))
                    except ValueError:
                        rel_img = str(img_path)
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO student_photos (student_id, photo_path, validation_status)
                        VALUES (?, ?, 'valid')
                        """,
                        (student_id, rel_img),
                    )
                imported += 1

        return {"imported": imported, "skipped": skipped, "warnings": warnings}
