"""Automated tests for student_loader.py (TC-01, TC-02, TC-03, TC-04, TC-16)."""

from pathlib import Path
import cv2
import numpy as np
import pytest

from student_loader import load_students, parse_student_folder_name


def _create_dummy_image(path: Path) -> None:
    """Create a valid 100x100 BGR PNG/JPG image at path."""
    img = np.zeros((100, 100, 3), dtype=np.uint8)
    success, encoded = cv2.imencode(path.suffix, img)
    assert success
    path.write_bytes(encoded.tobytes())


def test_tc01_valid_student_folder(tmp_path: Path) -> None:
    """TC-01: Valid student folder extracts registration number and name."""
    student_dir = tmp_path / "23MIS0001_Rahul"
    student_dir.mkdir()
    _create_dummy_image(student_dir / "photo1.jpg")

    students, warnings = load_students(tmp_path)
    assert len(students) == 1
    assert students[0].registration_number == "23MIS0001"
    assert students[0].name == "Rahul"
    assert len(students[0].images) == 1
    assert warnings == []


def test_parse_multi_word_name() -> None:
    """Underscores in student name are replaced with spaces."""
    parsed = parse_student_folder_name("23MIS0003_Arun_Kumar")
    assert parsed == ("23MIS0003", "Arun Kumar")


def test_tc02_invalid_folder_name(tmp_path: Path) -> None:
    """TC-02: Invalid folder name generates a warning and is skipped."""
    bad_dir = tmp_path / "InvalidFolderWithoutUnderscore"
    bad_dir.mkdir()
    _create_dummy_image(bad_dir / "photo1.jpg")

    students, warnings = load_students(tmp_path)
    assert students == []
    assert len(warnings) == 1
    assert "InvalidFolderWithoutUnderscore" in warnings[0]


def test_tc03_multiple_student_photographs(tmp_path: Path) -> None:
    """TC-03: Multiple valid photographs in JPG/JPEG/PNG are all loaded."""
    student_dir = tmp_path / "23MIS0002_Priya"
    student_dir.mkdir()
    _create_dummy_image(student_dir / "p1.jpg")
    _create_dummy_image(student_dir / "p2.jpeg")
    _create_dummy_image(student_dir / "p3.png")

    students, warnings = load_students(tmp_path)
    assert len(students) == 1
    assert len(students[0].images) == 3
    assert warnings == []


def test_tc04_corrupted_photograph_skipped(tmp_path: Path) -> None:
    """TC-04: Corrupted photograph is safely skipped while valid ones load."""
    student_dir = tmp_path / "23MIS0001_Rahul"
    student_dir.mkdir()
    _create_dummy_image(student_dir / "valid.jpg")
    (student_dir / "corrupted.jpg").write_bytes(b"not-an-image")

    students, warnings = load_students(tmp_path)
    assert len(students) == 1
    assert len(students[0].images) == 1
    assert any("corrupted" in w.lower() for w in warnings)


def test_duplicate_registration_number_skipped(tmp_path: Path) -> None:
    """Duplicate registration numbers are rejected with a warning."""
    s1 = tmp_path / "23MIS0001_Rahul"
    s2 = tmp_path / "23MIS0001_Rahul_Dup"
    s1.mkdir()
    s2.mkdir()
    _create_dummy_image(s1 / "a.jpg")
    _create_dummy_image(s2 / "b.jpg")

    students, warnings = load_students(tmp_path)
    assert len(students) == 1
    assert any("Duplicate registration number" in w for w in warnings)


def test_tc16_empty_student_dataset(tmp_path: Path) -> None:
    """TC-16: Empty student dataset returns empty list."""
    students, warnings = load_students(tmp_path)
    assert students == []
    assert warnings == []


def test_missing_students_directory(tmp_path: Path) -> None:
    """Missing students directory raises FileNotFoundError."""
    with pytest.raises(FileNotFoundError):
        load_students(tmp_path / "does_not_exist")
