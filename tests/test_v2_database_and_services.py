"""Automated tests for AttendAI Version 2 database, services, migration, and reports."""

from datetime import datetime, timedelta
from pathlib import Path
import sqlite3
import cv2
import numpy as np
import pytest

from database.db_manager import DatabaseManager
from services.attendance_service import AttendanceService
from services.migration_service import MigrationService
from services.report_service import ReportService, sanitize_csv_cell
from services.student_service import StudentService
from services.subject_service import SubjectService


def _make_photo(path: Path) -> Path:
    img = np.zeros((80, 80, 3), dtype=np.uint8)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    path.write_bytes(buf.tobytes())
    return path


def test_db_init_and_backup(tmp_path: Path) -> None:
    db = DatabaseManager(tmp_path / "attendai.db")
    with db.connect() as conn:
        fk = conn.execute("PRAGMA foreign_keys").fetchone()[0]
        assert fk == 1
        v = conn.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
        assert v == 1

    backup = db.backup_to(tmp_path / "backup.db")
    assert backup.exists()


def test_student_class_subject_and_attendance_flow(tmp_path: Path) -> None:
    db = DatabaseManager(tmp_path / "attendai.db")
    students_dir = tmp_path / "students"
    st_svc = StudentService(db, students_dir=students_dir)
    sub_svc = SubjectService(db)
    att_svc = AttendanceService(db)
    rep_svc = ReportService(db)

    cid = st_svc.create_class("23MIS", "Integrated M.Tech", "2026", "A")
    p1 = _make_photo(tmp_path / "p1.jpg")
    sid1 = st_svc.register_student("23MIS0001", "Rahul", "Integrated M.Tech", cid, [p1])

    with pytest.raises(ValueError):
        st_svc.register_student("23MIS0001", "Duplicate", "Integrated M.Tech", cid, [p1])

    sub_id = sub_svc.create_subject("COURSE001", "Soft Computing", cid)
    sub_svc.enroll_student(sid1, sub_id)
    roster = sub_svc.get_enrolled_students(sub_id)
    assert len(roster) == 1

    sess = att_svc.start_session(sub_id, cid, 900, roster)
    assert att_svc.mark_present(sess["session_id"], sid1, sess["deadline_dt"]) == "marked"
    assert att_svc.mark_present(sess["session_id"], sid1, sess["deadline_dt"]) == "already_marked"

    past_deadline = datetime.now() - timedelta(seconds=1)
    assert att_svc.mark_present(sess["session_id"], sid1, past_deadline) == "expired"

    att_svc.finalize_session(sess["session_id"], "Completed")
    summary = rep_svc.get_student_attendance_summary(min_threshold=75.0)
    assert len(summary) == 1
    assert summary[0]["percentage"] == 100.0
    assert summary[0]["below_threshold"] is False


def test_legacy_csv_migration_and_csv_injection(tmp_path: Path) -> None:
    db = DatabaseManager(tmp_path / "attendai.db")
    att_dir = tmp_path / "attendance"
    att_dir.mkdir()
    csv_file = att_dir / "attendance_2026-12-13_090000.csv"
    csv_file.write_text(
        "SessionID,RegistrationNumber,Name,Date,PunchTime,Status\n"
        "20261213_090000,23MIS0001,Rahul,2026-12-13,09:02:15,Present\n",
        encoding="utf-8",
    )

    mig = MigrationService(db, attendance_dir=att_dir)
    dry = mig.import_legacy_attendance(dry_run=True)
    assert dry["sessions_imported"] == 1
    assert dry["records_imported"] == 1

    res1 = mig.import_legacy_attendance(dry_run=False)
    assert res1["sessions_imported"] == 1
    assert res1["records_imported"] == 1

    res2 = mig.import_legacy_attendance(dry_run=False)
    assert res2["sessions_imported"] == 0
    assert res2["skipped"] == 1

    assert sanitize_csv_cell("=CMD()") == "'=CMD()"
    assert sanitize_csv_cell("+1+1") == "'+1+1"
    assert sanitize_csv_cell("Rahul") == "Rahul"
