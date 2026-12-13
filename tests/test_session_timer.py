"""Automated tests for session_manager.py (TC-11, TC-17)."""

from datetime import datetime, timedelta
from pathlib import Path
import pytest

from session_manager import SessionManager


def test_active_session_within_duration(tmp_path: Path) -> None:
    """Session is active when remaining time > 0."""
    session = SessionManager(tmp_path, duration_seconds=60)
    assert session.is_active() is True
    assert session.remaining_seconds() > 0


def test_tc11_expired_session_rejected(tmp_path: Path) -> None:
    """TC-11: Session at or past deadline is not active."""
    past_start = datetime.now() - timedelta(minutes=20)
    past_deadline = datetime.now() - timedelta(minutes=5)
    session = SessionManager(
        tmp_path,
        duration_seconds=900,
        session_id="20261213_090000",
        start_dt=past_start,
        deadline_dt=past_deadline,
    )
    assert session.is_active() is False
    assert session.remaining_seconds() == 0.0


def test_tc17_resume_preserves_original_deadline(tmp_path: Path) -> None:
    """TC-17: Resuming an existing session preserves its original deadline."""
    session1 = SessionManager(tmp_path, duration_seconds=300)
    original_deadline = session1.deadline_dt

    session2 = SessionManager.resume_session(session1.metadata_path)
    assert session2.session_id == session1.session_id
    assert session2.deadline_dt == original_deadline


def test_corrupted_metadata_raises_value_error(tmp_path: Path) -> None:
    """Corrupted session JSON raises ValueError."""
    bad_json = tmp_path / "session_bad.json"
    bad_json.write_text("{invalid json", encoding="utf-8")

    with pytest.raises(ValueError):
        SessionManager.resume_session(bad_json)
