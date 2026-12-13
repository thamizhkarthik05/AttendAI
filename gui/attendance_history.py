"""Attendance History screen with session list and detail viewer."""

import customtkinter as ctk

from gui.components import PRIMARY_BLUE, SimpleTable
from services.report_service import ReportService


class AttendanceHistoryFrame(ctk.CTkFrame):
    """Browse past attendance sessions and inspect per-student records."""

    def __init__(self, master, report_service: ReportService) -> None:
        super().__init__(master, fg_color="transparent")
        self.report_service = report_service
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        self.grid_rowconfigure(4, weight=1)

        ctk.CTkLabel(
            self, text="Attendance History", font=ctk.CTkFont(size=24, weight="bold")
        ).grid(row=0, column=0, padx=16, pady=(12, 8), sticky="w")

        filter_bar = ctk.CTkFrame(self, fg_color="transparent")
        filter_bar.grid(row=1, column=0, padx=12, pady=4, sticky="ew")

        self.status_menu = ctk.CTkOptionMenu(
            filter_bar,
            values=["All", "Completed", "Finalized", "Stopped", "Interrupted", "Legacy"],
            command=lambda _: self.refresh(),
        )
        self.status_menu.pack(side="left", padx=(0, 10))

        self.session_id_entry = ctk.CTkEntry(
            filter_bar, placeholder_text="Enter Session ID to inspect", width=220
        )
        self.session_id_entry.pack(side="left", padx=6)
        ctk.CTkButton(
            filter_bar,
            text="View Details",
            fg_color=PRIMARY_BLUE,
            command=self._load_details,
        ).pack(side="left", padx=6)

        self.sessions_table = SimpleTable(
            self,
            headers=["Session ID", "Date", "Subject", "Present/Eligible", "Pct", "Status"],
            height=200,
        )
        self.sessions_table.grid(row=2, column=0, padx=12, pady=6, sticky="nsew")

        ctk.CTkLabel(
            self, text="Session Details", font=ctk.CTkFont(size=16, weight="bold")
        ).grid(row=3, column=0, padx=16, pady=(8, 2), sticky="w")

        self.details_table = SimpleTable(
            self,
            headers=["Reg No", "Student Name", "Punch Time", "Status"],
            height=200,
        )
        self.details_table.grid(row=4, column=0, padx=12, pady=6, sticky="nsew")

    def _load_details(self) -> None:
        sid = self.session_id_entry.get().strip()
        if not sid:
            return
        details = self.report_service.get_session_details(sid)
        rows = [
            [
                d["registration_number"],
                d["student_name"],
                d["punch_time"],
                d["status"],
            ]
            for d in details
        ]
        self.details_table.set_rows(rows, empty_text="No records for this Session ID.")

    def refresh(self) -> None:
        sessions = self.report_service.list_sessions(status=self.status_menu.get())
        rows = [
            [
                s["session_id"],
                s["session_date"],
                s["course_name"] or "Legacy",
                f"{s['present_count']} / {s['eligible_count']}",
                s["percentage_display"],
                s["session_status"],
            ]
            for s in sessions
        ]
        self.sessions_table.set_rows(rows, empty_text="No attendance sessions found.")
