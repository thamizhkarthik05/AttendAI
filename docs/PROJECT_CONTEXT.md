# AttendAI Version 1 — Project Context

## Project Overview

**AttendAI** is a local, CPU-based real-time automatic attendance system built in Python using OpenCV's `FaceDetectorYN` (YuNet) and `FaceRecognizerSF` (SFace) APIs. It recognizes registered students from a laptop webcam and records their attendance in per-session CSV files without requiring an internet connection after setup.

## Technology Stack

- **Language:** Python 3.11+
- **Computer Vision:** OpenCV (`opencv-python`), YuNet (`face_detection_yunet_2023mar.onnx`), SFace (`face_recognition_sface_2021dec.onnx`)
- **Numerical:** NumPy
- **Storage:** CSV (attendance records), JSON (session metadata)
- **Standard Library:** `pathlib`, `datetime`, `time`, `argparse`, `logging`
- **Testing:** `pytest` / `unittest`

## Functional Requirements Summary

- **FR-01:** Student dataset in `students/<RegistrationNumber>_<StudentName>/` supporting `.jpg`, `.jpeg`, `.png`.
- **FR-02:** Startup enrollment using YuNet (exactly 1 face per reference image) and SFace embeddings in memory.
- **FR-03:** Live video capture supporting both local webcam index (`--camera 0`) and smartphone HTTP/RTSP stream URLs (`--camera "http://<ip>:8080/video"`), with `Q` to exit, `try-finally` cleanup, and aspect-ratio-preserving resize to `TARGET_FRAME_WIDTH` (640 px).
- **FR-04:** Real-time multi-face detection with configurable resolution and frame-skipping for CPU performance.
- **FR-05:** Cosine similarity recognition with configurable threshold (`0.363` default per OpenCV Zoo SFace), ambiguity margin, and multi-frame confirmation. Unknown faces are never recorded.
- **FR-06:** Automatic CSV recording (`attendance_YYYY-MM-DD_HHMMSS.csv`) with `SessionID,RegistrationNumber,Name,Date,PunchTime,Status`.
- **FR-07:** Duplicate prevention per session using an in-memory set of registration numbers, updated only after successful CSV write.
- **FR-08:** 15-minute default session timer (configurable for testing), monotonic elapsed time, JSON metadata persistence, and session resumption preserving original deadline.
- **FR-09:** OpenCV live UI with green/red bounding boxes, status text, countdown timer, and counts.
- **FR-10:** Terminal session summary with attendance percentage and safe division-by-zero handling.

## Out-of-Scope (Version 1)

- Web/mobile dashboards, databases, cloud APIs, email notifications, automatic timetable scheduling, liveness detection / anti-spoofing, and custom model training.
