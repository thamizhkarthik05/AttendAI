"""Student dataset discovery and reference photograph loader for AttendAI."""

from dataclasses import dataclass, field
import logging
from pathlib import Path
import cv2
import numpy as np

from config import SUPPORTED_IMAGE_EXTENSIONS

logger = logging.getLogger(__name__)


@dataclass
class StudentData:
    """Holds a registered student's metadata and loaded reference images."""

    registration_number: str
    name: str
    folder_path: Path
    images: list[tuple[Path, np.ndarray]] = field(default_factory=list)


def parse_student_folder_name(folder_name: str) -> tuple[str, str] | None:
    """Parse '<RegistrationNumber>_<StudentName>' into (reg_no, name).

    Returns None if the folder name does not follow the required convention.
    """
    if "_" not in folder_name:
        return None

    reg_no, raw_name = folder_name.split("_", 1)
    reg_no = reg_no.strip()
    name = raw_name.replace("_", " ").strip()

    if not reg_no or not name:
        return None

    return reg_no, name


def load_image_safe(image_path: Path) -> np.ndarray | None:
    """Load an image from disk safely, returning None if corrupted or unreadable."""
    try:
        data = np.fromfile(str(image_path), dtype=np.uint8)
        if data.size == 0:
            return None
        image = cv2.imdecode(data, cv2.IMREAD_COLOR)
        if image is None or image.size == 0:
            return None
        return image
    except Exception as exc:
        logger.warning("Failed to read image '%s': %s", image_path, exc)
        return None


def load_students(
    students_dir: Path,
    supported_extensions: tuple[str, ...] = SUPPORTED_IMAGE_EXTENSIONS,
) -> tuple[list[StudentData], list[str]]:
    """Scan students_dir and load valid student folders and reference images.

    Returns:
        A tuple of (valid_students, warnings).
    Raises:
        FileNotFoundError: If students_dir does not exist.
    """
    if not students_dir.exists() or not students_dir.is_dir():
        raise FileNotFoundError(
            f"Students directory not found at '{students_dir}'. "
            "Please create it and add subfolders named '<RegistrationNumber>_<StudentName>'."
        )

    valid_students: list[StudentData] = []
    warnings: list[str] = []
    seen_reg_numbers: set[str] = set()

    for entry in sorted(students_dir.iterdir()):
        if not entry.is_dir():
            continue

        parsed = parse_student_folder_name(entry.name)
        if parsed is None:
            msg = (
                f"Skipping invalid student folder '{entry.name}'. "
                "Expected format: '<RegistrationNumber>_<StudentName>'."
            )
            logger.warning(msg)
            warnings.append(msg)
            continue

        reg_no, name = parsed
        if reg_no in seen_reg_numbers:
            msg = (
                f"Duplicate registration number '{reg_no}' in folder '{entry.name}'. "
                "Skipping duplicate."
            )
            logger.warning(msg)
            warnings.append(msg)
            continue

        image_files = [
            p
            for p in sorted(entry.iterdir())
            if p.is_file() and p.suffix.lower() in supported_extensions
        ]

        if not image_files:
            msg = f"No supported images found in student folder '{entry.name}'. Skipping."
            logger.warning(msg)
            warnings.append(msg)
            continue

        loaded_images: list[tuple[Path, np.ndarray]] = []
        for img_path in image_files:
            img = load_image_safe(img_path)
            if img is None:
                msg = f"Skipping corrupted or unreadable image '{img_path}'."
                logger.warning(msg)
                warnings.append(msg)
                continue
            loaded_images.append((img_path, img))

        if not loaded_images:
            msg = f"All images in '{entry.name}' were invalid or corrupted. Skipping student."
            logger.warning(msg)
            warnings.append(msg)
            continue

        seen_reg_numbers.add(reg_no)
        valid_students.append(
            StudentData(
                registration_number=reg_no,
                name=name,
                folder_path=entry,
                images=loaded_images,
            )
        )

    return valid_students, warnings
