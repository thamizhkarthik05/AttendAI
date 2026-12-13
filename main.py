"""Main entry point for AttendAI Version 1 — Real-Time Automatic Attendance System."""

import argparse
from collections import defaultdict
from datetime import datetime
import logging
from pathlib import Path
import sys
import cv2

from attendance_manager import AttendanceManager, AttendanceSummary
import config
from face_recognition_engine import FaceMatchResult, FaceRecognitionEngine
from session_manager import SessionManager
from student_loader import load_students

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("AttendAI")

# BGR colors for OpenCV drawing
COLOR_GREEN = (0, 200, 0)
COLOR_RED = (0, 0, 220)
COLOR_YELLOW = (0, 220, 220)
COLOR_WHITE = (255, 255, 255)
COLOR_BLACK = (0, 0, 0)


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="AttendAI V1 — Local Real-Time Automatic Attendance System"
    )
    parser.add_argument(
        "--camera",
        type=str,
        default=str(config.CAMERA_SOURCE),
        help="Camera index (e.g., 0) or smartphone stream URL (e.g., http://<ip>:8080/video).",
    )
    parser.add_argument(
        "--resume",
        type=Path,
        default=None,
        help="Path to an existing session JSON metadata file to resume.",
    )
    parser.add_argument(
        "--duration",
        type=int,
        default=config.SESSION_DURATION_SECONDS,
        help="Session duration in seconds (default: 900 seconds / 15 minutes).",
    )
    return parser.parse_args()


def parse_camera_source(raw_source: str) -> int | str:
    """Parse a CLI/config camera source into an integer index or stream URL."""
    cleaned = raw_source.strip()
    if not cleaned:
        raise ValueError("Camera source cannot be empty.")
    if cleaned.isdigit():
        return int(cleaned)
    lowered = cleaned.lower()
    if lowered.startswith(("http://", "https://", "rtsp://")):
        return cleaned
    raise ValueError(
        f"Invalid camera source '{raw_source}'. "
        "Provide a non-negative integer index (e.g., 0) or an HTTP/RTSP stream URL."
    )


def resize_frame(
    frame: cv2.typing.MatLike, target_width: int = config.TARGET_FRAME_WIDTH
) -> cv2.typing.MatLike:
    """Resize a frame to target_width while preserving its original aspect ratio."""
    h, w = frame.shape[:2]
    if target_width <= 0 or w <= target_width:
        return frame
    scale = target_width / float(w)
    target_height = max(1, int(round(h * scale)))
    return cv2.resize(frame, (target_width, target_height), interpolation=cv2.INTER_AREA)


def open_camera(source: int | str) -> cv2.VideoCapture:
    """Open a local webcam or network video stream and verify it delivers frames."""
    if isinstance(source, str):
        cap = cv2.VideoCapture(source, cv2.CAP_FFMPEG)
        if hasattr(cv2, "CAP_PROP_OPEN_TIMEOUT_MSEC"):
            cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, config.CAMERA_OPEN_TIMEOUT_MS)
        if hasattr(cv2, "CAP_PROP_READ_TIMEOUT_MSEC"):
            cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, config.CAMERA_READ_TIMEOUT_MS)
    else:
        cap = cv2.VideoCapture(source)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.FRAME_WIDTH)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.FRAME_HEIGHT)

    if not cap.isOpened():
        cap.release()
        raise RuntimeError(
            f"Unable to open camera source '{source}'. "
            "Verify the camera index, stream URL, and network connection."
        )

    ret, test_frame = cap.read()
    if not ret or test_frame is None:
        cap.release()
        raise RuntimeError(
            f"Connected to camera source '{source}', but failed to receive a valid frame."
        )

    return cap


def print_summary(summary: AttendanceSummary) -> None:
    """Print the final attendance session summary to the terminal."""
    print("\n" + "=" * 55)
    print("              ATTENDAI SESSION SUMMARY")
    print("=" * 55)
    print(f"Session ID               : {summary.session_id}")
    print(f"Session Start Time       : {summary.start_time}")
    print(f"Session End Time         : {summary.end_time}")
    print(f"Completion Status        : {summary.completion_status}")
    print("-" * 55)
    print(f"Total Registered Students: {summary.total_registered}")
    print(f"Total Present Students   : {summary.total_present}")
    print(f"Total Not Marked         : {summary.total_not_marked}")
    print(f"Attendance Percentage    : {summary.attendance_percentage:.2f}%")
    print(f"Attendance CSV File      : {summary.csv_path}")
    print("=" * 55 + "\n")


def draw_hud(
    frame: cv2.typing.MatLike,
    remaining_str: str,
    total_registered: int,
    total_present: int,
) -> None:
    """Draw the AttendAI header, timer, counts, and exit instruction on the frame."""
    h, w = frame.shape[:2]
    # Top bar
    cv2.rectangle(frame, (0, 0), (w, 60), COLOR_BLACK, -1)
    cv2.putText(
        frame, config.WINDOW_TITLE, (12, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.8, COLOR_WHITE, 2
    )
    cv2.putText(
        frame,
        f"Time Left: {remaining_str}",
        (w - 210, 26),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        COLOR_YELLOW,
        2,
    )
    cv2.putText(
        frame,
        f"Registered: {total_registered}  |  Present: {total_present}",
        (12, 50),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        COLOR_WHITE,
        1,
    )
    # Bottom exit instruction
    cv2.rectangle(frame, (0, h - 28), (w, h), COLOR_BLACK, -1)
    cv2.putText(
        frame,
        "Press Q to Exit",
        (12, h - 8),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        COLOR_WHITE,
        1,
    )


def draw_face_overlay(
    frame: cv2.typing.MatLike,
    match: FaceMatchResult,
    status_text: str,
    status_color: tuple[int, int, int],
) -> None:
    """Draw bounding box, identity label, and attendance status for a detected face."""
    x, y, fw, fh = match.bbox
    box_color = COLOR_GREEN if match.is_recognized else COLOR_RED
    cv2.rectangle(frame, (x, y), (x + fw, y + fh), box_color, 2)

    if match.is_recognized and match.registration_number:
        label = f"{match.name} ({match.registration_number})"
    else:
        label = "Unknown"

    cv2.putText(
        frame,
        label,
        (x, max(75, y - 24)),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        box_color,
        2,
    )
    if status_text:
        cv2.putText(
            frame,
            status_text,
            (x, max(95, y - 6)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            status_color,
            2,
        )


def main() -> int:
    """Run the AttendAI Version 1 application."""
    args = parse_args()

    # 1. Load student dataset
    try:
        students, load_warnings = load_students(config.STUDENTS_DIR)
    except FileNotFoundError as exc:
        logger.error(str(exc))
        return 1

    for w in load_warnings:
        logger.warning(w)

    if not students:
        logger.error(
            "No valid student folders found in '%s'. "
            "Add folders named '<RegistrationNumber>_<StudentName>' with clear face photos.",
            config.STUDENTS_DIR,
        )
        return 1

    # 2. Initialize computer vision models
    try:
        engine = FaceRecognitionEngine(
            yunet_model_path=config.YUNET_MODEL_PATH,
            sface_model_path=config.SFACE_MODEL_PATH,
        )
    except (FileNotFoundError, RuntimeError) as exc:
        logger.error(str(exc))
        return 1

    # 3. Enroll students in memory
    enrolled_count, enroll_warnings = engine.enroll_students(students)
    for w in enroll_warnings:
        logger.warning(w)

    if enrolled_count == 0:
        logger.error(
            "No students could be enrolled from '%s'. "
            "Ensure each reference photo contains exactly one clear face.",
            config.STUDENTS_DIR,
        )
        return 1

    logger.info("Successfully enrolled %d student(s).", enrolled_count)

    # 4. Parse and verify camera source before starting a new session
    try:
        camera_source = parse_camera_source(args.camera)
        cap = open_camera(camera_source)
    except (ValueError, RuntimeError) as exc:
        logger.error(str(exc))
        return 1

    # 5. Initialize or resume attendance session
    try:
        if args.resume is not None:
            session = SessionManager.resume_session(args.resume)
            logger.info("Resumed session %s.", session.session_id)
        else:
            session = SessionManager(
                attendance_dir=config.ATTENDANCE_DIR,
                duration_seconds=args.duration,
            )
            logger.info("Started new session %s.", session.session_id)

        attendance_mgr = AttendanceManager(
            attendance_dir=config.ATTENDANCE_DIR,
            session_id=session.session_id,
        )
    except (FileNotFoundError, ValueError, OSError) as exc:
        cap.release()
        logger.error(str(exc))
        return 1

    if not session.is_active():
        cap.release()
        logger.warning("Session %s has already expired.", session.session_id)
        session.finalize("Expired")
        summary = attendance_mgr.generate_summary(
            total_registered=enrolled_count,
            start_time=session.start_dt.strftime("%Y-%m-%d %H:%M:%S"),
            end_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            completion_status="Expired",
        )
        print_summary(summary)
        return 0

    frame_count = 0
    last_results: list[FaceMatchResult] = []
    last_statuses: list[tuple[str, tuple[int, int, int]]] = []
    observation_counts: dict[str, int] = defaultdict(int)
    completion_status = "Completed"

    try:
        while session.is_active():
            ret, raw_frame = cap.read()
            if not ret or raw_frame is None:
                logger.error("Failed to capture frame from camera. Stopping session.")
                completion_status = "Stopped (Camera Disconnected)"
                break

            frame = resize_frame(raw_frame, config.TARGET_FRAME_WIDTH)
            frame_count += 1
            if frame_count % config.PROCESS_EVERY_N_FRAMES == 0:
                last_results = engine.detect_and_recognize(frame)
                last_statuses = []

                seen_this_cycle: set[str] = set()
                for match in last_results:
                    if match.is_recognized and match.registration_number:
                        reg_no = match.registration_number
                        seen_this_cycle.add(reg_no)
                        observation_counts[reg_no] += 1

                        if attendance_mgr.is_marked(reg_no):
                            last_statuses.append(("Already Marked", COLOR_YELLOW))
                        elif (
                            observation_counts[reg_no]
                            >= config.REQUIRED_CONSISTENT_OBSERVATIONS
                        ):
                            if session.is_active():
                                result = attendance_mgr.mark_attendance(
                                    reg_no, match.name
                                )
                                if result == "marked":
                                    last_statuses.append(
                                        ("Attendance Marked", COLOR_GREEN)
                                    )
                                elif result == "already_marked":
                                    last_statuses.append(
                                        ("Already Marked", COLOR_YELLOW)
                                    )
                                else:
                                    last_statuses.append(("Write Error", COLOR_RED))
                            else:
                                last_statuses.append(("Session Expired", COLOR_RED))
                        else:
                            last_statuses.append(("Verifying...", COLOR_YELLOW))
                    else:
                        last_statuses.append(("", COLOR_RED))

                # Reset counts for students not seen in this cycle
                for reg_no in list(observation_counts.keys()):
                    if reg_no not in seen_this_cycle:
                        observation_counts[reg_no] = 0

            # Draw overlays
            for match, (status_text, status_color) in zip(last_results, last_statuses):
                draw_face_overlay(frame, match, status_text, status_color)

            draw_hud(
                frame,
                remaining_str=session.format_remaining_time(),
                total_registered=enrolled_count,
                total_present=attendance_mgr.get_present_count(),
            )

            cv2.imshow(config.WINDOW_TITLE, frame)
            key = cv2.waitKey(1) & 0xFF
            if key == ord("q") or key == ord("Q"):
                completion_status = "Stopped by Operator"
                break
        else:
            completion_status = "Completed (Timer Expired)"
    finally:
        cap.release()
        cv2.destroyAllWindows()

    session.finalize(completion_status)
    summary = attendance_mgr.generate_summary(
        total_registered=enrolled_count,
        start_time=session.start_dt.strftime("%Y-%m-%d %H:%M:%S"),
        end_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        completion_status=completion_status,
    )
    print_summary(summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
