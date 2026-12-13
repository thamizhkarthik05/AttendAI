# AttendAI — Progress Log

## Current Status

**Version 3 Phase 1 (V3.0.0-alpha.1) Full-Stack Foundation & Auth is complete.**
- Backend (`backend/`): FastAPI + PyMongo Async API + Argon2id + PyJWT + CSRF + rate limiting + `bootstrap_admin.py` (3/3 backend auth tests passing).
- Frontend (`frontend/`): React + TypeScript + Vite + Tailwind CSS v4 + React Router + TanStack Query + React Hook Form + Zod (1/1 Vitest passing, `tsc -b && vite build` succeeded).
- V1/V2 Backward Compatibility: 30/30 existing tests passing.
- Redesigned `gui/settings.py` with a two-column layout, permanent visible labels, user-friendly camera source names, dynamic Device Index vs. Stream URL fields, processing resolution options, connection status badge, live diagnostics, General Settings, Appearance, and Data & Backup.
- Fixed CustomTkinter 6.0.0 `CTkFrame._draw()` `AttributeError` when `_canvas` is `None` and replaced `CTkScrollableFrame` in `SimpleTable` with `ttk.Treeview`.
- Fixed camera source persistence so `ip_stream` with an empty URL raises `ValueError` instead of silently falling back to index `0`, and auto-selects `ip_stream` when an HTTP/RTSP URL is saved in Settings.
Interactive GUI and live camera recognition with consenting participants remain to be manually verified.

## Completed Tasks

- **Phase 1 (Environment Setup):** Verified Python 3.11.4, pip 24.3.1, Git 2.43.0. Created `.venv`, installed `opencv-python` (5.1.0), `numpy` (2.4.6), `pytest` (9.2.0). Downloaded official OpenCV Zoo ONNX models (`face_detection_yunet.onnx`, `face_recognition_sface.onnx`).
- **Phase 2 (Student Dataset Management):** Implemented `student_loader.py` supporting `<RegNo>_<Name>` folders, `.jpg/.jpeg/.png`, duplicate detection, and corrupted image handling.
- **Phase 3 (Computer Vision Engine):** Implemented `face_recognition_engine.py` using `cv2.FaceDetectorYN` and `cv2.FaceRecognizerSF` with cosine similarity (`0.363` threshold) and ambiguity margin (`0.05`).
- **Phase 4 (Attendance & Session Management):** Implemented `attendance_manager.py` (CSV persistence, duplicate prevention) and `session_manager.py` (monotonic 15-minute timer, JSON metadata, `--resume` support).
- **Phase 5 (Live Application Integration):** Implemented `main.py` with OpenCV live UI, `Q` to exit, `try-finally` camera cleanup, and terminal summary.
- **Phase 6 (Testing):** Created and ran `tests/test_student_loader.py`, `tests/test_attendance_manager.py`, `tests/test_session_timer.py`, and `tests/test_camera_source.py` — **23/23 tests passed**.
- **Phase 7 (Documentation):** Created `AGENTS.md`, `docs/PROJECT_CONTEXT.md`, `docs/PROGRESS.md`, and `README.md`.
- **Smartphone Camera Integration:** Added `--camera` CLI support for integer indices and HTTP/RTSP stream URLs (`CAP_FFMPEG` + bounded timeouts), pre-session frame verification, and aspect-ratio-preserving resize to `640` px width. Verified live stream connectivity to `http://192.168.1.4:8080/video` (`1080x1920`).

## Pending Tasks (Manual Verification)

- Add consenting participant photographs to `students/<RegNo>_<Name>/`.
- Run `.\.venv\Scripts\python.exe main.py` to manually verify live webcam capture, YuNet/SFace recognition, and `Q` exit behavior.

## Technical Decisions

- Used `cv2.imdecode(np.fromfile(...), cv2.IMREAD_COLOR)` in `student_loader.py` for reliable image loading on Windows paths.
- Used `time.monotonic()` for active session countdowns and ISO 8601 `datetime` in JSON metadata for deadline preservation across `--resume`.
