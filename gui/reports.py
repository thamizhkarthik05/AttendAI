"""Reports, Analytics, Matplotlib charts, and CSV export screen."""

from pathlib import Path
from tkinter import filedialog, messagebox
import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from gui.components import PRIMARY_BLUE, SUCCESS_GREEN, SimpleTable
from services.report_service import ReportService
from services.settings_service import SettingsService


class ReportsFrame(ctk.CTkFrame):
    """Attendance percentage summary, shortage analysis, chart, and CSV export."""

    def __init__(
        self,
        master,
        report_service: ReportService,
        settings_service: SettingsService,
    ) -> None:
        super().__init__(master, fg_color="transparent")
        self.report_service = report_service
        self.settings_service = settings_service
        self._current_summary: list[dict] = []
        self._canvas: FigureCanvasTkAgg | None = None

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        self.grid_rowconfigure(3, weight=1)

        ctk.CTkLabel(
            self, text="Reports & Analytics", font=ctk.CTkFont(size=24, weight="bold")
        ).grid(row=0, column=0, padx=16, pady=(12, 8), sticky="w")

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=1, column=0, padx=12, pady=4, sticky="ew")

        ctk.CTkLabel(bar, text="Min Threshold (%):").pack(side="left", padx=(0, 6))
        self.thresh_entry = ctk.CTkEntry(bar, width=70)
        self.thresh_entry.insert(0, "75")
        self.thresh_entry.pack(side="left", padx=6)

        ctk.CTkButton(
            bar, text="Apply", fg_color=PRIMARY_BLUE, width=80, command=self.refresh
        ).pack(side="left", padx=6)
        ctk.CTkButton(
            bar, text="Export CSV", fg_color=SUCCESS_GREEN, command=self._export_csv
        ).pack(side="right", padx=6)

        self.table = SimpleTable(
            self,
            headers=["Reg No", "Name", "Attended", "Eligible", "Percentage", "Shortage"],
            height=220,
        )
        self.table.grid(row=2, column=0, padx=12, pady=6, sticky="nsew")

        self.chart_frame = ctk.CTkFrame(self, corner_radius=10)
        self.chart_frame.grid(row=3, column=0, padx=12, pady=8, sticky="nsew")

    def _export_csv(self) -> None:
        if not self._current_summary:
            messagebox.showinfo("No Data", "No student attendance data to export.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            title="Export Attendance Report",
        )
        if not path:
            return
        headers = ["RegistrationNumber", "StudentName", "Attended", "Eligible", "Percentage", "Shortage"]
        rows = [
            [
                r["registration_number"],
                r["student_name"],
                r["attended_sessions"],
                r["eligible_sessions"],
                r["percentage_display"],
                "Yes" if r["below_threshold"] else "No",
            ]
            for r in self._current_summary
        ]
        self.report_service.export_to_csv(Path(path), headers, rows)
        messagebox.showinfo("Exported", f"Report saved to {path}")

    def refresh(self) -> None:
        try:
            threshold = float(self.thresh_entry.get().strip())
        except ValueError:
            threshold = 75.0

        self._current_summary = self.report_service.get_student_attendance_summary(
            min_threshold=threshold
        )
        rows = [
            [
                r["registration_number"],
                r["student_name"],
                str(r["attended_sessions"]),
                str(r["eligible_sessions"]),
                r["percentage_display"],
                "Below Threshold" if r["below_threshold"] else "OK",
            ]
            for r in self._current_summary
        ]
        self.table.set_rows(rows, empty_text="No finalized attendance sessions yet.")

        if self._canvas is not None:
            self._canvas.get_tk_widget().destroy()
            self._canvas = None

        valid = [r for r in self._current_summary if r["percentage"] is not None][:15]
        if valid:
            fig = Figure(figsize=(6, 2.4), dpi=100)
            ax = fig.add_subplot(111)
            names = [r["registration_number"] for r in valid]
            pcts = [r["percentage"] for r in valid]
            ax.bar(names, pcts, color="#2563EB")
            ax.axhline(threshold, color="#DC2626", linestyle="--", linewidth=1)
            ax.set_ylim(0, 105)
            ax.set_ylabel("Attendance %")
            ax.set_title("Student Attendance Percentage")
            fig.tight_layout()

            self._canvas = FigureCanvasTkAgg(fig, master=self.chart_frame)
            self._canvas.draw()
            self._canvas.get_tk_widget().pack(fill="both", expand=True, padx=8, pady=8)
