# AttendAI (Version 1)

A simple, local, CPU-based real-time automatic attendance system built with Python, OpenCV, YuNet, and SFace.

## 1. Project Overview

AttendAI uses a laptop webcam to recognize registered students from local reference photographs and automatically records their attendance—along with their first punch time—into a per-session CSV file. It runs completely offline after initial setup.

## 2. Features

- **Automatic Student Discovery:** Reads student folders from `students/<RegistrationNumber>_<StudentName>/`.
- **Real-Time Face Detection & Recognition:** Uses OpenCV `FaceDetectorYN` (YuNet) and `FaceRecognizerSF` (SFace).
- **Duplicate Prevention:** Marks each student at most once per session and preserves their original punch time.
- **15-Minute Session Timer:** Live countdown timer with automatic stop at deadline and `--resume` support.
- **Live OpenCV Interface:** Displays bounding boxes (green = recognized, red = unknown), status labels, timer, and counts.
- **Terminal Summary:** Prints attendance statistics and CSV path when the session ends.

## 3. Technology Stack

- **Python 3.11+**
- **OpenCV (`opencv-python`)** — Webcam capture, UI, YuNet & SFace APIs
- **NumPy** — Array and image buffer operations
- **CSV / JSON / Pathlib / Datetime / Time** — Storage and session management
- **Pytest** — Automated unit testing

## 4. Folder Structure

```text
STUDENT ATTENDANCE SYSTEM/
├── students/              # Student reference photo folders (ignored by Git)
├── models/                # YuNet and SFace ONNX models
├── attendance/            # Generated CSVs and session JSONs (ignored by Git)
├── tests/                 # Automated unit tests
├── docs/                  # Project context and progress logs
├── main.py                # Application entry point
├── config.py              # Centralized configuration
├── student_loader.py      # Dataset discovery & image loading
├── face_recognition_engine.py  # YuNet + SFace wrapper
├── attendance_manager.py  # CSV persistence & duplicate prevention
├── session_manager.py     # Countdown timer & session metadata
├── requirements.txt       # Python dependencies
├── AGENTS.md              # AI coding agent instructions
└── README.md              # This file
```

## 5. Setup & Installation (Windows)

1. **Create and activate a virtual environment:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
2. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```
3. **Verify ONNX models:**
   Ensure `models/face_detection_yunet.onnx` and `models/face_recognition_sface.onnx` are present.

## 6. Enrolling Student Photographs

Create a subfolder inside `students/` for each consenting participant using the format `<RegistrationNumber>_<StudentName>`:

```text
students/
├── 23MIS0001_Rahul/
│   ├── photo1.jpg
│   └── photo2.jpg
└── 23MIS0002_Arun_Kumar/
    └── photo1.png
```

- Supported formats: `.jpg`, `.jpeg`, `.png`
- Each photo should contain **exactly one clear, front-facing face**.

## 7. Running the Application

### Version 2 Desktop GUI (Recommended)
```powershell
.\.venv\Scripts\python.exe app.py
```

### Version 1 Command-Line Mode
Start a new 15-minute attendance session using the default local webcam (`0`):
```powershell
.\.venv\Scripts\python.exe main.py --camera 0
```

Start a session using a smartphone IP Webcam stream:
```powershell
.\.venv\Scripts\python.exe main.py --camera "http://<phone-ip>:8080/video"
```

Start a shorter session for testing (e.g., 60 seconds):
```powershell
.\.venv\Scripts\python.exe main.py --duration 60
```

Resume an existing session (preserves original deadline and records):
```powershell
.\.venv\Scripts\python.exe main.py --resume attendance\session_20261213_090000.json
```

Press **`Q`** in the webcam window to exit early.

### Smartphone Camera Troubleshooting
- Ensure both the laptop and smartphone are on the same Wi-Fi network.
- Verify the stream URL opens in your laptop browser before running AttendAI.
- Incoming 1920×1080 frames are automatically resized to `TARGET_FRAME_WIDTH` (640 px) in `config.py` to keep CPU usage low.

## 8. Sample Attendance Output

`attendance/attendance_2026-12-13_090000.csv`:
```csv
SessionID,RegistrationNumber,Name,Date,PunchTime,Status
20261213_090000,23MIS0001,Rahul,2026-12-13,09:02:15,Present
```

## 9. Running Automated Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

## 10. Privacy & Known Limitations

- **Local Processing:** All images and embeddings are processed locally in memory; no live video or embeddings are saved to disk.
- **No Anti-Spoofing:** Version 1 does not include liveness detection; printed photos or phone screens may be accepted. It is an educational prototype and not intended for high-stakes deployment.
