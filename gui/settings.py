"""Redesigned Settings, Camera Configuration, Preview, and Diagnostics screen."""

from datetime import datetime
import queue
import sys
from tkinter import messagebox
import cv2
import customtkinter as ctk
from PIL import Image

import config
from database.db_manager import DatabaseManager
from gui.components import ERROR_RED, PRIMARY_BLUE, SUCCESS_GREEN, WARNING_AMBER
from services.camera_service import CameraWorker
from services.migration_service import MigrationService
from services.settings_service import (
    CAMERA_DISPLAY_TO_TYPE,
    PROCESSING_WIDTH_OPTIONS,
    THEME_DISPLAY_TO_VALUE,
    AppSettings,
    SettingsService,
)
from services.student_service import StudentService


class SettingsFrame(ctk.CTkFrame):
    """Configure camera, performance, general settings, theme, backup, and preview."""

    def __init__(
        self,
        master,
        settings_service: SettingsService,
        db: DatabaseManager,
        student_service: StudentService,
        migration_service: MigrationService,
    ) -> None:
        super().__init__(master, fg_color="transparent")
        self.settings_service = settings_service
        self.db = db
        self.student_service = student_service
        self.migration_service = migration_service

        self._preview_worker: CameraWorker | None = None
        self._poll_job: str | None = None

        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            self, text="Settings & Camera Configuration", font=ctk.CTkFont(size=22, weight="bold")
        ).grid(row=0, column=0, columnspan=2, padx=14, pady=(10, 6), sticky="w")

        # ── Left Column: Camera Configuration & Performance ───────────────────
        left = ctk.CTkFrame(self, corner_radius=10)
        left.grid(row=1, column=0, padx=(12, 6), pady=6, sticky="nsew")
        left.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            left, text="Camera Configuration", font=ctk.CTkFont(size=15, weight="bold")
        ).grid(row=0, column=0, padx=14, pady=(10, 6), sticky="w")

        ctk.CTkLabel(left, text="Camera Source Type", font=ctk.CTkFont(size=12, weight="bold")).grid(
            row=1, column=0, padx=14, pady=(4, 0), sticky="w"
        )
        self.source_type_menu = ctk.CTkOptionMenu(
            left,
            values=list(CAMERA_DISPLAY_TO_TYPE.keys()),
            command=lambda _: self._update_dynamic_fields(),
        )
        self.source_type_menu.grid(row=2, column=0, padx=14, pady=(2, 6), sticky="ew")

        # Dynamic: Device Index Frame
        self.index_frame = ctk.CTkFrame(left, fg_color="transparent")
        self.index_frame.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            self.index_frame, text="Camera Device Index", font=ctk.CTkFont(size=12, weight="bold")
        ).grid(row=0, column=0, sticky="w")
        self.cam_index_menu = ctk.CTkOptionMenu(
            self.index_frame, values=["0", "1", "2", "3"]
        )
        self.cam_index_menu.grid(row=1, column=0, pady=(2, 4), sticky="ew")

        # Dynamic: Stream URL Frame
        self.url_frame = ctk.CTkFrame(left, fg_color="transparent")
        self.url_frame.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            self.url_frame, text="Camera Stream URL", font=ctk.CTkFont(size=12, weight="bold")
        ).grid(row=0, column=0, sticky="w")
        self.cam_url_entry = ctk.CTkEntry(
            self.url_frame, placeholder_text="http://<phone-ip>:8080/video"
        )
        self.cam_url_entry.grid(row=1, column=0, pady=(2, 2), sticky="ew")
        self.url_helper_label = ctk.CTkLabel(
            self.url_frame,
            text="Ensure phone and laptop are on the same Wi-Fi network.",
            font=ctk.CTkFont(size=11),
            text_color="gray",
        )
        self.url_helper_label.grid(row=2, column=0, sticky="w")

        # Performance Section
        ctk.CTkLabel(
            left, text="Camera Performance", font=ctk.CTkFont(size=15, weight="bold")
        ).grid(row=5, column=0, padx=14, pady=(10, 4), sticky="w")

        ctk.CTkLabel(
            left, text="Processing Resolution", font=ctk.CTkFont(size=12, weight="bold")
        ).grid(row=6, column=0, padx=14, pady=(2, 0), sticky="w")
        self.width_menu = ctk.CTkOptionMenu(
            left, values=list(PROCESSING_WIDTH_OPTIONS.keys())
        )
        self.width_menu.grid(row=7, column=0, padx=14, pady=(2, 6), sticky="ew")

        timeouts_row = ctk.CTkFrame(left, fg_color="transparent")
        timeouts_row.grid(row=8, column=0, padx=14, pady=4, sticky="ew")
        timeouts_row.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkLabel(
            timeouts_row, text="Connection Timeout (ms)", font=ctk.CTkFont(size=11, weight="bold")
        ).grid(row=0, column=0, sticky="w", padx=(0, 6))
        ctk.CTkLabel(
            timeouts_row, text="Read Timeout (ms)", font=ctk.CTkFont(size=11, weight="bold")
        ).grid(row=0, column=1, sticky="w", padx=(6, 0))

        self.open_timeout_entry = ctk.CTkEntry(timeouts_row)
        self.read_timeout_entry = ctk.CTkEntry(timeouts_row)
        self.open_timeout_entry.grid(row=1, column=0, sticky="ew", padx=(0, 6), pady=(2, 0))
        self.read_timeout_entry.grid(row=1, column=1, sticky="ew", padx=(6, 0), pady=(2, 0))

        # Connection Controls
        ctrl_row = ctk.CTkFrame(left, fg_color="transparent")
        ctrl_row.grid(row=9, column=0, padx=14, pady=10, sticky="ew")
        self.test_btn = ctk.CTkButton(
            ctrl_row, text="Connect / Test Camera", fg_color=SUCCESS_GREEN, command=self._start_preview
        )
        self.test_btn.pack(side="left", padx=(0, 6))
        self.stop_btn = ctk.CTkButton(
            ctrl_row, text="Stop Preview", fg_color=ERROR_RED, state="disabled", command=self.stop_preview
        )
        self.stop_btn.pack(side="left", padx=(0, 6))
        ctk.CTkButton(
            ctrl_row, text="Save Settings", fg_color=PRIMARY_BLUE, command=self._save
        ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(
            ctrl_row, text="Restore Defaults", fg_color="gray", command=self._restore_defaults
        ).pack(side="left")

        # ── Right Column: Live Camera Preview & Diagnostics ───────────────────
        right = ctk.CTkFrame(self, corner_radius=10)
        right.grid(row=1, column=1, padx=(6, 12), pady=6, sticky="nsew")
        right.grid_rowconfigure(1, weight=1)
        right.grid_columnconfigure(0, weight=1)

        status_bar = ctk.CTkFrame(right, fg_color="transparent")
        status_bar.grid(row=0, column=0, padx=12, pady=(10, 4), sticky="ew")
        ctk.CTkLabel(
            status_bar, text="Live Camera Preview", font=ctk.CTkFont(size=15, weight="bold")
        ).pack(side="left")
        self.status_badge = ctk.CTkLabel(
            status_bar,
            text="Disconnected",
            fg_color="#475569",
            text_color="white",
            corner_radius=6,
            padx=10,
            pady=2,
        )
        self.status_badge.pack(side="right")

        self.preview_label = ctk.CTkLabel(
            right,
            text="No active camera connection.\nConfigure a camera on the left and click 'Connect / Test Camera'.",
            fg_color="#111827",
            corner_radius=8,
            height=240,
        )
        self.preview_label.grid(row=1, column=0, padx=12, pady=6, sticky="nsew")

        self.diag_label = ctk.CTkLabel(
            right,
            text="Diagnostics: Source: Not Available | Resolution: Not Available | FPS: Not Available",
            font=ctk.CTkFont(size=11),
            text_color="gray",
            justify="left",
        )
        self.diag_label.grid(row=2, column=0, padx=12, pady=(2, 10), sticky="w")

        # ── Bottom Row: General, Appearance, Data & System Info ───────────────
        bottom = ctk.CTkFrame(self, corner_radius=10)
        bottom.grid(row=2, column=0, columnspan=2, padx=12, pady=(4, 10), sticky="ew")
        bottom.grid_columnconfigure((0, 1, 2), weight=1)

        # General Settings
        gen = ctk.CTkFrame(bottom, fg_color="transparent")
        gen.grid(row=0, column=0, padx=12, pady=10, sticky="nsew")
        ctk.CTkLabel(gen, text="General Settings", font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w")
        ctk.CTkLabel(gen, text="Default Attendance Duration (minutes)", font=ctk.CTkFont(size=11)).pack(anchor="w", pady=(4, 0))
        self.duration_min_entry = ctk.CTkEntry(gen, width=140)
        self.duration_min_entry.pack(anchor="w", pady=(2, 4))
        ctk.CTkLabel(gen, text="Minimum Attendance Percentage (%)", font=ctk.CTkFont(size=11)).pack(anchor="w")
        self.min_pct_entry = ctk.CTkEntry(gen, width=140)
        self.min_pct_entry.pack(anchor="w", pady=(2, 0))

        # Appearance
        app_sec = ctk.CTkFrame(bottom, fg_color="transparent")
        app_sec.grid(row=0, column=1, padx=12, pady=10, sticky="nsew")
        ctk.CTkLabel(app_sec, text="Appearance", font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w")
        ctk.CTkLabel(app_sec, text="Application Theme", font=ctk.CTkFont(size=11)).pack(anchor="w", pady=(4, 0))
        self.theme_menu = ctk.CTkOptionMenu(
            app_sec, values=list(THEME_DISPLAY_TO_VALUE.keys()), command=self._change_theme
        )
        self.theme_menu.pack(anchor="w", pady=(2, 8))
        sys_text = f"AttendAI v{config.APP_VERSION} | Python {sys.version.split()[0]} | OpenCV {cv2.__version__}"
        ctk.CTkLabel(app_sec, text=sys_text, font=ctk.CTkFont(size=11), text_color="gray").pack(anchor="w")

        # Data & Backup
        data_sec = ctk.CTkFrame(bottom, fg_color="transparent")
        data_sec.grid(row=0, column=2, padx=12, pady=10, sticky="nsew")
        ctk.CTkLabel(data_sec, text="Data & Backup", font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w")
        ctk.CTkButton(data_sec, text="Backup Database", command=self._backup_db).pack(anchor="w", pady=(6, 4))
        ctk.CTkButton(data_sec, text="Import Version 1 CSVs", command=self._import_legacy_csvs).pack(anchor="w", pady=2)
        ctk.CTkButton(data_sec, text="Import Existing Students", command=self._import_v1_students).pack(anchor="w", pady=2)

    def _update_dynamic_fields(self) -> None:
        selected = self.source_type_menu.get()
        internal_type = CAMERA_DISPLAY_TO_TYPE.get(selected, "local")
        if internal_type == "local":
            self.url_frame.grid_forget()
            self.index_frame.grid(row=3, column=0, padx=14, pady=4, sticky="ew")
        else:
            self.index_frame.grid_forget()
            self.url_frame.grid(row=3, column=0, padx=14, pady=4, sticky="ew")
            if "RTSP" in selected:
                self.cam_url_entry.configure(placeholder_text="rtsp://<camera-ip>:554/stream")
                self.url_helper_label.configure(text="Enter a valid rtsp:// stream URL.")
            else:
                self.cam_url_entry.configure(placeholder_text="http://<phone-ip>:8080/video")
                self.url_helper_label.configure(text="Ensure phone and laptop are on the same Wi-Fi network.")

    def _build_settings_from_form(self) -> AppSettings:
        selected_source = self.source_type_menu.get()
        cam_type = CAMERA_DISPLAY_TO_TYPE.get(selected_source, "local")
        cam_url = self.cam_url_entry.get().strip()
        if cam_type == "ip_stream":
            if not cam_url:
                raise ValueError("Camera Stream URL is required for IP/Network cameras.")
            if "RTSP" in selected_source and not cam_url.lower().startswith("rtsp://"):
                raise ValueError("Network Camera (RTSP) URL must start with rtsp://")
            if "HTTP" in selected_source and not cam_url.lower().startswith(("http://", "https://")):
                raise ValueError("Smartphone / IP Camera (HTTP) URL must start with http:// or https://")

        open_to = self.open_timeout_entry.get().strip()
        read_to = self.read_timeout_entry.get().strip()
        dur_min = self.duration_min_entry.get().strip()
        min_pct = self.min_pct_entry.get().strip()
        if not open_to.isdigit() or int(open_to) <= 0:
            raise ValueError("Connection Timeout (ms) must be a positive integer.")
        if not read_to.isdigit() or int(read_to) <= 0:
            raise ValueError("Read Timeout (ms) must be a positive integer.")
        if not dur_min.isdigit() or int(dur_min) <= 0:
            raise ValueError("Default Attendance Duration (minutes) must be a positive integer.")
        try:
            pct_val = float(min_pct)
            if not (0.0 <= pct_val <= 100.0):
                raise ValueError()
        except ValueError:
            raise ValueError("Minimum Attendance Percentage (%) must be between 0 and 100.")

        return AppSettings(
            theme=THEME_DISPLAY_TO_VALUE.get(self.theme_menu.get(), "Dark"),
            camera_type=cam_type,
            camera_index=int(self.cam_index_menu.get()),
            camera_url=cam_url,
            target_frame_width=PROCESSING_WIDTH_OPTIONS.get(self.width_menu.get(), 640),
            open_timeout_ms=int(open_to),
            read_timeout_ms=int(read_to),
            default_duration_seconds=int(dur_min) * 60,
            min_attendance_pct=pct_val,
        )

    def _set_status(self, text: str, color: str) -> None:
        self.status_badge.configure(text=text, fg_color=color)

    def _change_theme(self, choice: str) -> None:
        ctk.set_appearance_mode(THEME_DISPLAY_TO_VALUE.get(choice, "Dark"))

    def _save(self) -> bool:
        try:
            s = self._build_settings_from_form()
        except ValueError as exc:
            messagebox.showerror("Validation Error", str(exc))
            return False
        self.settings_service.save(s)
        messagebox.showinfo("Saved", "Settings saved to local_settings.json.")
        return True

    def _restore_defaults(self) -> None:
        if messagebox.askyesno("Restore Defaults", "Reset all settings to factory defaults?"):
            self.settings_service.save(AppSettings())
            self.refresh()

    def _start_preview(self) -> None:
        if self._preview_worker is not None:
            return
        try:
            s = self._build_settings_from_form()
            source = s.get_camera_source()
        except ValueError as exc:
            messagebox.showerror("Invalid Camera Configuration", str(exc))
            return

        self._set_status("Connecting", WARNING_AMBER)
        self.preview_label.configure(image=None, text="Connecting to camera...")
        self.test_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")

        self._preview_worker = CameraWorker(
            source=source,
            target_width=s.target_frame_width,
            engine=None,
            open_timeout_ms=s.open_timeout_ms,
            read_timeout_ms=s.read_timeout_ms,
        )
        self._preview_worker.start()
        self._poll_preview()

    def _poll_preview(self) -> None:
        if self._preview_worker is None:
            return
        try:
            packet = self._preview_worker.frame_queue.get_nowait()
            if packet.error:
                self.stop_preview(status_text="Connection Failed", status_color=ERROR_RED)
                self.preview_label.configure(text=f"Connection Error:\n{packet.error}")
                return

            self._set_status("Connected", SUCCESS_GREEN)
            rgb = cv2.cvtColor(packet.frame_bgr, cv2.COLOR_BGR2RGB)
            pil_img = Image.fromarray(rgb)
            ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=pil_img.size)
            self.preview_label.configure(image=ctk_img, text="")
            self.preview_label._image_ref = ctk_img

            src_res = f"{packet.source_size[0]}x{packet.source_size[1]}" if packet.source_size else "N/A"
            proc_res = f"{packet.processed_size[0]}x{packet.processed_size[1]}" if packet.processed_size else "N/A"
            fps_str = f"{packet.fps:.1f}" if packet.fps > 0 else "Measuring..."
            conn_str = f"{packet.connect_time_ms:.0f} ms" if packet.connect_time_ms is not None else "N/A"
            self.diag_label.configure(
                text=f"Source: {src_res} | Processing: {proc_res} | FPS: {fps_str} | Connect Time: {conn_str}"
            )
        except queue.Empty:
            pass
        self._poll_job = self.after(30, self._poll_preview)

    def stop_preview(self, status_text: str = "Disconnected", status_color: str = "#475569") -> None:
        if self._poll_job is not None:
            self.after_cancel(self._poll_job)
            self._poll_job = None
        if self._preview_worker is not None:
            self._preview_worker.stop()
            self._preview_worker = None
        self.test_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self._set_status(status_text, status_color)
        self.preview_label.configure(
            image=None,
            text="No active camera connection.\nConfigure a camera on the left and click 'Connect / Test Camera'.",
        )

    def _backup_db(self) -> None:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        dest = config.BACKUPS_DIR / f"attendai_backup_{ts}.db"
        self.db.backup_to(dest)
        messagebox.showinfo("Backup Created", f"Database backed up to:\n{dest}")

    def _import_legacy_csvs(self) -> None:
        res = self.migration_service.import_legacy_attendance(dry_run=False)
        messagebox.showinfo(
            "Legacy Import Complete",
            f"Sessions imported: {res['sessions_imported']}\n"
            f"Records imported: {res['records_imported']}\n"
            f"Skipped: {res['skipped']}",
        )

    def _import_v1_students(self) -> None:
        res = self.student_service.import_v1_students()
        messagebox.showinfo(
            "V1 Student Import",
            f"Imported: {res['imported']}\nSkipped: {res['skipped']}",
        )

    def refresh(self) -> None:
        s = self.settings_service.load()
        if s.camera_type == "ip_stream":
            if s.camera_url.lower().startswith("rtsp://"):
                self.source_type_menu.set("Network Camera (RTSP)")
            else:
                self.source_type_menu.set("Smartphone / IP Camera (HTTP)")
        else:
            self.source_type_menu.set("Built-in Webcam")

        self.cam_index_menu.set(str(s.camera_index))
        self.cam_url_entry.delete(0, "end")
        self.cam_url_entry.insert(0, s.camera_url)
        self._update_dynamic_fields()

        width_label = next(
            (k for k, v in PROCESSING_WIDTH_OPTIONS.items() if v == s.target_frame_width),
            "640 pixels — Recommended",
        )
        self.width_menu.set(width_label)

        self.open_timeout_entry.delete(0, "end")
        self.open_timeout_entry.insert(0, str(s.open_timeout_ms))
        self.read_timeout_entry.delete(0, "end")
        self.read_timeout_entry.insert(0, str(s.read_timeout_ms))

        self.duration_min_entry.delete(0, "end")
        self.duration_min_entry.insert(0, str(max(1, s.default_duration_seconds // 60)))
        self.min_pct_entry.delete(0, "end")
        self.min_pct_entry.insert(0, str(s.min_attendance_pct))

        theme_label = next(
            (k for k, v in THEME_DISPLAY_TO_VALUE.items() if v == s.theme),
            "Dark Mode",
        )
        self.theme_menu.set(theme_label)
