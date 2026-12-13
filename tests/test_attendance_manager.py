"""Automated tests for attendance_manager.py (TC-05, TC-07, TC-08, TC-09, TC-10, TC-14, TC-15)."""

import csv
from datetime import datetime
from pathlib import Path

from attendance_manager import AttendanceManager


def test_tc05_record_attendance(tmp_path: Path) -> None:
    """TC-05: Registered student recognition records attendance in CSV."""
    mgr = AttendanceManager(tmp_path, "20261213_090000")
    ts = datetime(2026, 12, 13, 9, 2, 15)
    status = mgr.mark_attendance("23MIS0001", "Rahul", now=ts)

    assert status == "marked"
    assert mgr.get_present_count() == 1

    with mgr.csv_path.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 1
    assert rows[0]["SessionID"] == "20261213_090000"
    assert rows[0]["RegistrationNumber"] == "23MIS0001"
    assert rows[0]["Name"] == "Rahul"
    assert rows[0]["Date"] == "2026-12-13"
    assert rows[0]["PunchTime"] == "09:02:15"
    assert rows[0]["Status"] == "Present"


def test_tc07_tc08_tc09_duplicate_prevention_and_punch_time(tmp_path: Path) -> None:
    """TC-07, TC-08, TC-09: Repeated recognition preserves original punch time and prevents duplicates."""
    mgr = AttendanceManager(tmp_path, "20261213_090000")
    first_ts = datetime(2026, 12, 13, 9, 2, 15)
    later_ts = datetime(2026, 12, 13, 9, 10, 45)

    assert mgr.mark_attendance("23MIS0001", "Rahul", now=first_ts) == "marked"
    assert mgr.mark_attendance("23MIS0001", "Rahul", now=later_ts) == "already_marked"
    assert mgr.get_present_count() == 1

    with mgr.csv_path.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 1
    assert rows[0]["PunchTime"] == "09:02:15"


def test_tc10_multiple_registered_students(tmp_path: Path) -> None:
    """TC-10: Multiple registered students get independent attendance records."""
    mgr = AttendanceManager(tmp_path, "20261213_090000")
    assert mgr.mark_attendance("23MIS0001", "Rahul") == "marked"
    assert mgr.mark_attendance("23MIS0002", "Priya") == "marked"
    assert mgr.get_present_count() == 2


def test_tc14_resume_preserves_existing_records(tmp_path: Path) -> None:
    """TC-14: Restarting/resuming loads existing CSV records and prevents duplicates."""
    mgr1 = AttendanceManager(tmp_path, "20261213_090000")
    assert mgr1.mark_attendance("23MIS0001", "Rahul") == "marked"

    mgr2 = AttendanceManager(tmp_path, "20261213_090000")
    assert mgr2.is_marked("23MIS0001") is True
    assert mgr2.mark_attendance("23MIS0001", "Rahul") == "already_marked"
    assert mgr2.get_present_count() == 1


def test_tc15_csv_write_failure_does_not_mark_student(tmp_path: Path, monkeypatch) -> None:
    """TC-15: If CSV write fails, student is not added to marked_students."""
    mgr = AttendanceManager(tmp_path, "20261213_090000")

    def fail_open(*args, **kwargs):
        raise OSError("Simulated disk write error")

    monkeypatch.setattr(Path, "open", fail_open)
    result = mgr.mark_attendance("23MIS0001", "Rahul")

    assert result == "write_failed"
    assert mgr.is_marked("23MIS0001") is False
    assert mgr.get_present_count() == 0


def test_summary_division_by_zero_safe(tmp_path: Path) -> None:
    """Summary handles 0 registered students safely."""
    mgr = AttendanceManager(tmp_path, "20261213_090000")
    summary = mgr.generate_summary(
        total_registered=0,
        start_time="2026-12-13 09:00:00",
        end_time="2026-12-13 09:15:00",
        completion_status="Completed",
    )
    assert summary.attendance_percentage == 0.0
