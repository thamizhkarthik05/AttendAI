"""Main CustomTkinter window with sidebar navigation and safe shutdown."""

import logging
import customtkinter as ctk

import config
from database.db_manager import DatabaseManager
from face_recognition_engine import FaceRecognitionEngine
from gui.attendance_history import AttendanceHistoryFrame
from gui.class_management import ClassManagementFrame
from gui.components import PRIMARY_BLUE, SIDEBAR_BG
from gui.dashboard import DashboardFrame
from gui.live_attendance import LiveAttendanceFrame
from gui.reports import ReportsFrame
from gui.settings import SettingsFrame
from gui.student_management import StudentManagementFrame
from gui.subject_management import SubjectManagementFrame
from services.attendance_service import AttendanceService
from services.migration_service import MigrationService
from services.report_service import ReportService
from services.settings_service import SettingsService
from services.student_service import StudentService
from services.subject_service import SubjectService

logger = logging.getLogger(__name__)

# Guard against CustomTkinter 6.0.0 _draw() firing when _canvas is None
_orig_ctkframe_draw = ctk.CTkFrame._draw


def _safe_ctkframe_draw(self, *args, **kwargs):
    if getattr(self, "_canvas", None) is None:
        return None
    return _orig_ctkframe_draw(self, *args, **kwargs)


ctk.CTkFrame._draw = _safe_ctkframe_draw


class AttendAIApp(ctk.CTk):
    """Main desktop application window for AttendAI Version 2."""

    def __init__(self) -> None:
        super().__init__()

        self.settings_service = SettingsService()
        settings = self.settings_service.load()
        ctk.set_appearance_mode(settings.theme)
        ctk.set_default_color_theme("blue")

        self.title(f"{config.WINDOW_TITLE} — Intelligent Attendance Management System")
        self.geometry("1200x760")
        self.minsize(980, 640)

        # Initialize Database & Services
        self.db = DatabaseManager(config.DB_PATH)
        self.student_service = StudentService(self.db)
        self.subject_service = SubjectService(self.db)
        self.attendance_service = AttendanceService(self.db)
        self.report_service = ReportService(self.db)
        self.migration_service = MigrationService(self.db)

        # Initialize CV Engine (non-fatal if models missing, surfaces in UI)
        try:
            self.engine: FaceRecognitionEngine | None = FaceRecognitionEngine(
                yunet_model_path=config.YUNET_MODEL_PATH,
                sface_model_path=config.SFACE_MODEL_PATH,
            )
        except Exception as exc:
            logger.error("Failed to initialize CV engine: %s", exc)
            self.engine = None

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Sidebar
        self.sidebar = ctk.CTkFrame(self, width=220, corner_radius=0, fg_color=SIDEBAR_BG)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)

        ctk.CTkLabel(
            self.sidebar,
            text=config.WINDOW_TITLE,
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color="white",
        ).pack(padx=18, pady=(20, 2), anchor="w")
        ctk.CTkLabel(
            self.sidebar,
            text="Intelligent Attendance",
            font=ctk.CTkFont(size=11),
            text_color="#94A3B8",
        ).pack(padx=18, pady=(0, 18), anchor="w")

        self._nav_buttons: dict[str, ctk.CTkButton] = {}
        nav_items = [
            ("dashboard", "Dashboard"),
            ("live_attendance", "Live Attendance"),
            ("student_management", "Student Management"),
            ("class_management", "Class Management"),
            ("subject_management", "Subject Management"),
            ("attendance_history", "Attendance History"),
            ("reports", "Reports & Analytics"),
            ("settings", "Settings"),
        ]
        for key, label in nav_items:
            btn = ctk.CTkButton(
                self.sidebar,
                text=label,
                anchor="w",
                fg_color="transparent",
                hover_color="#1E293B",
                text_color="white",
                command=lambda k=key: self.show_screen(k),
            )
            btn.pack(fill="x", padx=12, pady=3)
            self._nav_buttons[key] = btn

        ctk.CTkLabel(
            self.sidebar,
            text=f"v{config.APP_VERSION}",
            font=ctk.CTkFont(size=11),
            text_color="#64748B",
        ).pack(side="bottom", padx=18, pady=12, anchor="w")

        # Content Container
        self.container = ctk.CTkFrame(self, fg_color="transparent")
        self.container.grid(row=0, column=1, sticky="nsew", padx=8, pady=8)
        self.container.grid_rowconfigure(0, weight=1)
        self.container.grid_columnconfigure(0, weight=1)

        self.screens: dict[str, ctk.CTkFrame] = {
            "dashboard": DashboardFrame(
                self.container, self.report_service, on_navigate=self.show_screen
            ),
            "live_attendance": LiveAttendanceFrame(
                self.container,
                self.subject_service,
                self.attendance_service,
                self.settings_service,
                self.engine,
            ),
            "student_management": StudentManagementFrame(
                self.container, self.student_service, self.engine
            ),
            "class_management": ClassManagementFrame(
                self.container, self.student_service
            ),
            "subject_management": SubjectManagementFrame(
                self.container, self.subject_service, self.student_service
            ),
            "attendance_history": AttendanceHistoryFrame(
                self.container, self.report_service
            ),
            "reports": ReportsFrame(
                self.container, self.report_service, self.settings_service
            ),
            "settings": SettingsFrame(
                self.container,
                self.settings_service,
                self.db,
                self.student_service,
                self.migration_service,
            ),
        }

        for frame in self.screens.values():
            frame.grid(row=0, column=0, sticky="nsew")

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.show_screen("dashboard")

    def show_screen(self, key: str) -> None:
        if key != "settings":
            settings = self.screens.get("settings")
            if isinstance(settings, SettingsFrame):
                settings.stop_preview()
        for k, btn in self._nav_buttons.items():
            btn.configure(fg_color=PRIMARY_BLUE if k == key else "transparent")
        frame = self.screens[key]
        if hasattr(frame, "refresh"):
            frame.refresh()
        frame.tkraise()

    def _on_close(self) -> None:
        live = self.screens.get("live_attendance")
        if isinstance(live, LiveAttendanceFrame):
            live.shutdown()
        settings = self.screens.get("settings")
        if isinstance(settings, SettingsFrame):
            settings.stop_preview()
        self.destroy()
