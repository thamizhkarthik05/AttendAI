"""Live Attendance screen with background camera worker and SQLite persistence."""

from collections import defaultdict
from datetime import datetime
from pathlib import Path
import queue
import time
from tkinter import messagebox
import cv2
import customtkinter as ctk
from PIL import Image

import config
from face_recognition_engine import FaceRecognitionEngine
from gui.components import ERROR_RED, PRIMARY_BLUE, SUCCESS_GREEN, SimpleTable
from services.attendance_service import AttendanceService
from services.camera_service import CameraWorker
from services.settings_service import SettingsService
from services.subject_service import SubjectService
from student_loader import StudentData, load_image_safe


class LiveAttendanceFrame(ctk.CTkFrame):
    """Real-time face recognition and attendance marking screen."""

    def __init__(
        self,
        master,
        subject_service: SubjectService,
        attendance_service: AttendanceService,
        settings_service: SettingsService,
        engine: FaceRecognitionEngine | None,
    ) -> None:
        super().__init__(master, fg_color="transparent")
        self.subject_service = subject_service
        self.attendance_service = attendance_service
        self.settings_service = settings_service
        self.engine = engine

        self._subject_map: dict[str, dict] = {}
        self._worker: CameraWorker | None = None
        self._active_session: dict | None = None
        self._observation_counts: dict[str, int] = defaultdict(int)
        self._marked_regs: set[str] = set()
        self._poll_job: str | None = None

        self.grid_columnconfigure(0, weight=3)
        self.grid_columnconfigure(1, weight=2)
        self.grid_rowconfigure(2, weight=1)

        ctk.CTkLabel(
            self, text="Live Attendance", font=ctk.CTkFont(size=24, weight="bold")
        ).grid(row=0, column=0, columnspan=2, padx=16, pady=(12, 6), sticky="w")

        # Controls bar
        ctrl = ctk.CTkFrame(self, corner_radius=10)
        ctrl.grid(row=1, column=0, columnspan=2, padx=12, pady=6, sticky="ew")

        self.subject_menu = ctk.CTkOptionMenu(ctrl, values=["Select Subject"], width=250)
        self.duration_entry = ctk.CTkEntry(ctrl, placeholder_text="Duration (sec)", width=110)
        self.duration_entry.insert(0, str(config.SESSION_DURATION_SECONDS))

        self.start_btn = ctk.CTkButton(
            ctrl, text="Start Attendance", fg_color=PRIMARY_BLUE, command=self._start_session
        )
        self.stop_btn = ctk.CTkButton(
            ctrl,
            text="Stop Attendance",
            fg_color=ERROR_RED,
            state="disabled",
            command=lambda: self._stop_session("Stopped"),
        )
        self.timer_label = ctk.CTkLabel(
            ctrl, text="Time Left: --:--", font=ctk.CTkFont(size=15, weight="bold")
        )

        self.subject_menu.pack(side="left", padx=8, pady=10)
        self.duration_entry.pack(side="left", padx=6, pady=10)
        self.start_btn.pack(side="left", padx=6, pady=10)
        self.stop_btn.pack(side="left", padx=6, pady=10)
        self.timer_label.pack(side="right", padx=14, pady=10)

        # Left: Video Preview
        self.video_label = ctk.CTkLabel(
            self,
            text="Camera feed will appear here when attendance starts.",
            fg_color="#111827",
            corner_radius=10,
        )
        self.video_label.grid(row=2, column=0, padx=(12, 6), pady=8, sticky="nsew")

        # Right: Live Attendance Table
        right = ctk.CTkFrame(self, corner_radius=10)
        right.grid(row=2, column=1, padx=(6, 12), pady=8, sticky="nsew")
        right.grid_rowconfigure(1, weight=1)
        right.grid_columnconfigure(0, weight=1)

        self.stats_label = ctk.CTkLabel(
            right,
            text="Eligible: 0  |  Present: 0",
            font=ctk.CTkFont(size=13, weight="bold"),
        )
        self.stats_label.grid(row=0, column=0, padx=10, pady=(10, 4), sticky="w")

        self.table = SimpleTable(
            right, headers=["Reg No", "Name", "Punch Time", "Status"], height=340
        )
        self.table.grid(row=1, column=0, padx=8, pady=8, sticky="nsew")

    def _enroll_roster_into_engine(self, roster: list[dict]) -> int:
        """Load reference photos for the subject roster into the CV engine."""
        if self.engine is None:
            raise RuntimeError("Face recognition models are not initialized.")
        students_data: list[StudentData] = []
        for st in roster:
            folder = config.BASE_DIR / st["photo_directory"]
            if not folder.exists():
                continue
            imgs = []
            for p in sorted(folder.iterdir()):
                if p.is_file() and p.suffix.lower() in config.SUPPORTED_IMAGE_EXTENSIONS:
                    arr = load_image_safe(p)
                    if arr is not None:
                        imgs.append((p, arr))
            if imgs:
                students_data.append(
                    StudentData(
                        registration_number=st["registration_number"],
                        name=st["student_name"],
                        folder_path=folder,
                        images=imgs,
                    )
                )
        enrolled_count, _ = self.engine.enroll_students(students_data)
        return enrolled_count

    def _start_session(self) -> None:
        sub = self._subject_map.get(self.subject_menu.get())
        if sub is None:
            messagebox.showwarning("Subject Required", "Please select a valid subject.")
            return
        raw_dur = self.duration_entry.get().strip()
        if not raw_dur.isdigit() or int(raw_dur) <= 0:
            messagebox.showwarning("Invalid Duration", "Enter a positive duration in seconds.")
            return

        roster = self.subject_service.get_enrolled_students(sub["subject_id"])
        if not roster:
            messagebox.showwarning(
                "Empty Roster", "The selected subject has no enrolled students."
            )
            return

        try:
            enrolled = self._enroll_roster_into_engine(roster)
            if enrolled == 0:
                messagebox.showerror(
                    "Enrollment Error",
                    "No valid reference photographs found for the enrolled students.",
                )
                return
            self._active_session = self.attendance_service.start_session(
                subject_id=sub["subject_id"],
                class_id=sub["class_id"],
                duration_seconds=int(raw_dur),
                roster_students=roster,
            )
        except Exception as exc:
            messagebox.showerror("Session Error", str(exc))
            return

        self._marked_regs.clear()
        self._observation_counts.clear()
        try:
            settings = self.settings_service.load()
            camera_source = settings.get_camera_source()
        except ValueError as exc:
            self.attendance_service.finalize_session(
                self._active_session["session_id"], status="Interrupted"
            )
            self._active_session = None
            messagebox.showerror("Camera Configuration Error", str(exc))
            return

        self._worker = CameraWorker(
            source=camera_source,
            target_width=settings.target_frame_width,
            engine=self.engine,
        )
        self._worker.start()

        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.subject_menu.configure(state="disabled")
        self._refresh_table()
        self._poll_worker()

    def _poll_worker(self) -> None:
        if self._active_session is None or self._worker is None:
            return

        remaining = max(0.0, self._active_session["monotonic_deadline"] - time.monotonic())
        mins, secs = divmod(int(remaining), 60)
        self.timer_label.configure(text=f"Time Left: {mins:02d}:{secs:02d}")

        if remaining <= 0.0:
            self._stop_session("Completed")
            return

        try:
            packet = self._worker.frame_queue.get_nowait()
            if packet.error:
                self._stop_session("Interrupted")
                messagebox.showerror("Camera Error", packet.error)
                return

            frame = packet.frame_bgr.copy()
            seen: set[str] = set()
            for match in packet.matches:
                x, y, fw, fh = match.bbox
                color = (0, 200, 0) if match.is_recognized else (0, 0, 220)
                cv2.rectangle(frame, (x, y), (x + fw, y + fh), color, 2)
                label = (
                    f"{match.name} ({match.registration_number})"
                    if match.is_recognized and match.registration_number
                    else "Unknown"
                )
                cv2.putText(
                    frame, label, (x, max(20, y - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2
                )

                if match.is_recognized and match.registration_number:
                    reg = match.registration_number
                    seen.add(reg)
                    self._observation_counts[reg] += 1
                    if (
                        reg not in self._marked_regs
                        and self._observation_counts[reg]
                        >= config.REQUIRED_CONSISTENT_OBSERVATIONS
                    ):
                        st = self._active_session["roster_map"].get(reg)
                        if st is not None:
                            res = self.attendance_service.mark_present(
                                self._active_session["session_id"],
                                st["student_id"],
                                self._active_session["deadline_dt"],
                            )
                            if res in ("marked", "already_marked"):
                                self._marked_regs.add(reg)
                                self._refresh_table()

            for reg in list(self._observation_counts.keys()):
                if reg not in seen:
                    self._observation_counts[reg] = 0

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            pil_img = Image.fromarray(rgb)
            ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=pil_img.size)
            self.video_label.configure(image=ctk_img, text="")
            self.video_label._image_ref = ctk_img
        except queue.Empty:
            pass

        self._poll_job = self.after(30, self._poll_worker)

    def _refresh_table(self) -> None:
        if self._active_session is None:
            return
        records = self.attendance_service.get_session_records(
            self._active_session["session_id"]
        )
        eligible = len(self._active_session["roster_map"])
        self.stats_label.configure(
            text=f"Eligible: {eligible}  |  Present: {len(records)}"
        )
        rows = [
            [
                r["registration_number"],
                r["student_name"],
                r["punch_time"],
                r["attendance_status"],
            ]
            for r in records
        ]
        self.table.set_rows(rows, empty_text="Waiting for recognized students...")

    def _stop_session(self, status: str) -> None:
        if self._poll_job is not None:
            self.after_cancel(self._poll_job)
            self._poll_job = None
        if self._worker is not None:
            self._worker.stop()
            self._worker = None
        if self._active_session is not None:
            self.attendance_service.finalize_session(
                self._active_session["session_id"], status=status
            )
            self._active_session = None

        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self.subject_menu.configure(state="normal")
        self.video_label.configure(image=None, text="Session ended.")

    def shutdown(self) -> None:
        """Called on application exit to safely stop any active session."""
        if self._active_session is not None or self._worker is not None:
            self._stop_session("Interrupted")

    def refresh(self) -> None:
        subjects = self.subject_service.list_subjects()
        self._subject_map = {
            f"{s['course_code']} - {s['course_name']} ({s['class_name']})": s
            for s in subjects
        }
        self.subject_menu.configure(
            values=list(self._subject_map.keys()) or ["No Subjects"]
        )
