# AGENTS.md — Instructions for AI Coding Agents

## Project Objective

**AttendAI (Version 1)** is a local, CPU-based real-time automatic attendance system built in Python. It uses a laptop webcam to recognize registered students from local reference photographs and records their attendance in per-session CSV files.

## Technology Stack

- **Language:** Python 3.11+
- **Computer Vision:** OpenCV (`opencv-python`), YuNet (`FaceDetectorYN`), SFace (`FaceRecognizerSF`)
- **Numerical:** NumPy
- **Storage:** CSV (`attendance/`), JSON (`attendance/session_*.json`)
- **Testing:** `pytest`

## Project Structure

- `config.py`: Centralized configuration (camera, thresholds, paths, session duration).
- `student_loader.py`: Scans `students/<RegNo>_<Name>/` and loads `.jpg`, `.jpeg`, `.png` reference images.
- `face_recognition_engine.py`: Loads YuNet and SFace ONNX models, enrolls students in memory, detects and recognizes faces.
- `attendance_manager.py`: Creates/loads per-session CSVs, prevents duplicate attendance, generates summaries.
- `session_manager.py`: Manages 15-minute monotonic countdown timer, JSON metadata, and session resumption.
- `main.py`: Integrates webcam capture, recognition pipeline, OpenCV UI, and safe shutdown.
- `tests/`: Automated unit tests (`test_student_loader.py`, `test_attendance_manager.py`, `test_session_timer.py`).

## Coding Standards

1. Keep code simple, readable, and modular (beginner-friendly).
2. Use `pathlib.Path` for all file operations; never hardcode absolute paths.
3. Centralize configurable parameters in `config.py`.
4. Use type hints and concise docstrings.
5. Do not introduce web frameworks, databases, cloud APIs, or `dlib` in Version 1.

## Privacy & Security Rules

- Process all facial images locally; never upload photos or embeddings to external services.
- Never permanently store live webcam footage or facial embeddings in Version 1.
- `.gitignore` excludes `students/*` (except `.gitkeep`) and `attendance/*` (except `.gitkeep`).
- Do not fabricate student photos or attendance records.
- Version 1 has **no liveness detection or anti-spoofing**; do not claim it is production-secure.

## Attendance Business Rules

- One attendance record per student per session (keyed by `RegistrationNumber`).
- Original `PunchTime` is never overwritten.
- In-memory `marked_students` set is updated **only after** a successful CSV write.
- Unknown or ambiguous faces never generate attendance records.
- Resuming a session (`--resume`) preserves its original deadline and existing CSV records.

## Testing Requirements

Run automated tests with:
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
Physical webcam/smartphone recognition and GUI interactions must be validated separately with consenting participants.

## Skill Utilization Policy (Version 2)

- **writing-plans:** Prepare sequential, testable implementation plans before major changes.
- **systematic-debugging:** Investigate root causes before fixing defects.
- **test-driven-development:** Write tests for new business logic before or alongside implementation.
- **verification-before-completion:** Execute actual verification commands (`pytest`, import checks) before claiming completion.
- **python-design-patterns / python-resource-management:** Keep GUI separated from services, database, and CV engine; ensure safe camera, thread, and SQLite resource cleanup.
- **database-migration:** Use parameterized SQLite queries, atomic transactions, and repeatable legacy CSV/JSON imports.
- **ui-ux-pro-max (adapted to CustomTkinter):** Maintain consistent spacing, accessible contrast, light/dark theme support, and responsive layouts.
- **Restrictions:** Never introduce React, Flask, FastAPI, Django, PostgreSQL, or Docker in Version 2; never commit student photos, biometric data, or private camera URLs; never push to GitHub without explicit approval.
