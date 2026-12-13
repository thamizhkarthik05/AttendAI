"""Dashboard screen for AttendAI Version 2."""

from typing import Callable
import customtkinter as ctk

from gui.components import PRIMARY_BLUE, SimpleTable, StatCard
from services.report_service import ReportService


class DashboardFrame(ctk.CTkFrame):
    """Displays system summary cards, recent sessions, and quick actions."""

    def __init__(
        self,
        master,
        report_service: ReportService,
        on_navigate: Callable[[str], None],
    ) -> None:
        super().__init__(master, fg_color="transparent")
        self.report_service = report_service
        self.on_navigate = on_navigate
        self.grid_columnconfigure((0, 1, 2, 3), weight=1)

        ctk.CTkLabel(
            self,
            text="Dashboard",
            font=ctk.CTkFont(size=24, weight="bold"),
        ).grid(row=0, column=0, columnspan=4, padx=16, pady=(12, 12), sticky="w")

        self.card_students = StatCard(self, "Active Students", "0", "Registered in database")
        self.card_classes = StatCard(self, "Classes", "0", "Active classes/sections")
        self.card_subjects = StatCard(self, "Subjects", "0", "Active course offerings")
        self.card_sessions = StatCard(self, "Finalized Sessions", "0", "Completed sessions")

        self.card_students.grid(row=1, column=0, padx=8, pady=8, sticky="ew")
        self.card_classes.grid(row=1, column=1, padx=8, pady=8, sticky="ew")
        self.card_subjects.grid(row=1, column=2, padx=8, pady=8, sticky="ew")
        self.card_sessions.grid(row=1, column=3, padx=8, pady=8, sticky="ew")

        # Quick Actions
        actions = ctk.CTkFrame(self, corner_radius=10)
        actions.grid(row=2, column=0, columnspan=4, padx=8, pady=10, sticky="ew")
        ctk.CTkLabel(
            actions, text="Quick Actions", font=ctk.CTkFont(size=14, weight="bold")
        ).pack(side="left", padx=14, pady=12)

        for label, target in [
            ("Start Attendance", "live_attendance"),
            ("Register Student", "student_management"),
            ("View History", "attendance_history"),
            ("Configure Camera", "settings"),
        ]:
            ctk.CTkButton(
                actions,
                text=label,
                fg_color=PRIMARY_BLUE,
                command=lambda t=target: self.on_navigate(t),
            ).pack(side="left", padx=6, pady=10)

        # Recent Sessions
        ctk.CTkLabel(
            self,
            text="Recent Attendance Sessions",
            font=ctk.CTkFont(size=16, weight="bold"),
        ).grid(row=3, column=0, columnspan=4, padx=12, pady=(12, 4), sticky="w")

        self.recent_table = SimpleTable(
            self,
            headers=["Session ID", "Date", "Subject", "Present / Eligible", "Status"],
            height=260,
        )
        self.recent_table.grid(row=4, column=0, columnspan=4, padx=8, pady=8, sticky="nsew")
        self.grid_rowconfigure(4, weight=1)

    def refresh(self) -> None:
        metrics = self.report_service.get_dashboard_metrics()
        self.card_students.set_value(str(metrics["active_students"]))
        self.card_classes.set_value(str(metrics["total_classes"]))
        self.card_subjects.set_value(str(metrics["total_subjects"]))
        self.card_sessions.set_value(str(metrics["finalized_sessions"]))

        sessions = self.report_service.list_sessions()[:10]
        rows = [
            [
                s["session_id"],
                s["session_date"],
                s["course_name"] or "Legacy Session",
                f"{s['present_count']} / {s['eligible_count']}",
                s["session_status"],
            ]
            for s in sessions
        ]
        self.recent_table.set_rows(rows, empty_text="No attendance sessions recorded yet.")
