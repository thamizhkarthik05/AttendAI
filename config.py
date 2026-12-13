"""Centralized configuration for AttendAI Version 1."""

from pathlib import Path

# Base project directory (resolved relative to this file)
BASE_DIR: Path = Path(__file__).resolve().parent

# Directories
STUDENTS_DIR: Path = BASE_DIR / "students"
MODELS_DIR: Path = BASE_DIR / "models"
ATTENDANCE_DIR: Path = BASE_DIR / "attendance"

# Pretrained ONNX model paths (from OpenCV Zoo)
YUNET_MODEL_PATH: Path = MODELS_DIR / "face_detection_yunet.onnx"
SFACE_MODEL_PATH: Path = MODELS_DIR / "face_recognition_sface.onnx"

# Supported student reference image extensions
SUPPORTED_IMAGE_EXTENSIONS: tuple[str, ...] = (".jpg", ".jpeg", ".png")

# Camera settings (integer index for local webcam, or HTTP/RTSP URL string)
CAMERA_INDEX: int = 0
CAMERA_SOURCE: int | str = CAMERA_INDEX
FRAME_WIDTH: int = 640
FRAME_HEIGHT: int = 480
TARGET_FRAME_WIDTH: int = 640
CAMERA_OPEN_TIMEOUT_MS: int = 5000
CAMERA_READ_TIMEOUT_MS: int = 5000

# Performance settings (CPU-friendly)
# Process every Nth frame for face detection/recognition; display remains smooth
PROCESS_EVERY_N_FRAMES: int = 3

# YuNet face detector settings
DETECTION_SCORE_THRESHOLD: float = 0.85
DETECTION_NMS_THRESHOLD: float = 0.3
DETECTION_TOP_K: int = 5000
MIN_FACE_SIZE: int = 40  # Minimum width/height in pixels for basic quality check

# SFace recognition settings
# Initial cosine similarity threshold = 0.363, sourced from the official
# OpenCV Zoo SFace benchmark (cosine distance/similarity threshold for LFW).
# Note: This is a similarity threshold, NOT a calibrated probability/percentage.
RECOGNITION_THRESHOLD: float = 0.363

# Minimum similarity margin between the best-matching student and the
# second-best-matching student to reject ambiguous matches.
AMBIGUITY_MARGIN: float = 0.05

# Number of consecutive/consistent observations required before confirming identity
REQUIRED_CONSISTENT_OBSERVATIONS: int = 3

# Attendance session settings
# Default: 15 minutes (900 seconds). Can be lowered (e.g., 30 or 60) for testing.
SESSION_DURATION_SECONDS: int = 15 * 60

# UI Window settings
WINDOW_TITLE: str = "AttendAI"
APP_VERSION: str = "2.0.2"

# Version 2 paths & defaults
DATA_DIR: Path = BASE_DIR / "data"
DB_PATH: Path = DATA_DIR / "attendai.db"
BACKUPS_DIR: Path = BASE_DIR / "backups"
LOCAL_SETTINGS_PATH: Path = BASE_DIR / "local_settings.json"
DEFAULT_MIN_ATTENDANCE_PCT: float = 75.0
