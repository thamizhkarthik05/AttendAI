"""Class and Section management screen."""

from tkinter import messagebox
import customtkinter as ctk

from gui.components import ERROR_RED, PRIMARY_BLUE, SimpleTable
from services.student_service import StudentService


class ClassManagementFrame(ctk.CTkFrame):
    """Create, view, and deactivate classes/sections."""

    def __init__(self, master, student_service: StudentService) -> None:
        super().__init__(master, fg_color="transparent")
        self.student_service = student_service
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        ctk.CTkLabel(
            self, text="Class Management", font=ctk.CTkFont(size=24, weight="bold")
        ).grid(row=0, column=0, padx=16, pady=(12, 8), sticky="w")

        form = ctk.CTkFrame(self, corner_radius=10)
        form.grid(row=1, column=0, padx=12, pady=8, sticky="ew")

        self.name_entry = ctk.CTkEntry(form, placeholder_text="Class Name (e.g. 23MIS)", width=180)
        self.prog_entry = ctk.CTkEntry(form, placeholder_text="Programme", width=220)
        self.year_entry = ctk.CTkEntry(form, placeholder_text="Academic Year", width=130)
        self.sec_entry = ctk.CTkEntry(form, placeholder_text="Section (e.g. A)", width=110)

        self.name_entry.pack(side="left", padx=6, pady=12)
        self.prog_entry.pack(side="left", padx=6, pady=12)
        self.year_entry.pack(side="left", padx=6, pady=12)
        self.sec_entry.pack(side="left", padx=6, pady=12)

        ctk.CTkButton(
            form, text="Add Class", fg_color=PRIMARY_BLUE, command=self._add_class
        ).pack(side="left", padx=8, pady=12)

        self.table = SimpleTable(
            self,
            headers=["ID", "Class Name", "Programme", "Year", "Section", "Active Students"],
            height=340,
        )
        self.table.grid(row=2, column=0, padx=12, pady=8, sticky="nsew")

        deact_bar = ctk.CTkFrame(self, fg_color="transparent")
        deact_bar.grid(row=3, column=0, padx=12, pady=(0, 10), sticky="w")
        self.deact_id_entry = ctk.CTkEntry(
            deact_bar, placeholder_text="Class ID to deactivate", width=180
        )
        self.deact_id_entry.pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            deact_bar,
            text="Deactivate Class",
            fg_color=ERROR_RED,
            command=self._deactivate_class,
        ).pack(side="left")

    def _add_class(self) -> None:
        try:
            self.student_service.create_class(
                self.name_entry.get(),
                self.prog_entry.get(),
                self.year_entry.get(),
                self.sec_entry.get(),
            )
            self.name_entry.delete(0, "end")
            self.prog_entry.delete(0, "end")
            self.year_entry.delete(0, "end")
            self.sec_entry.delete(0, "end")
            self.refresh()
        except Exception as exc:
            messagebox.showerror("Class Error", str(exc))

    def _deactivate_class(self) -> None:
        raw = self.deact_id_entry.get().strip()
        if not raw.isdigit():
            messagebox.showwarning("Invalid ID", "Enter a numeric Class ID.")
            return
        if messagebox.askyesno("Confirm", f"Deactivate Class ID {raw}?"):
            self.student_service.deactivate_class(int(raw))
            self.deact_id_entry.delete(0, "end")
            self.refresh()

    def refresh(self) -> None:
        classes = self.student_service.list_classes()
        rows = [
            [
                str(c["class_id"]),
                c["class_name"],
                c["programme"],
                c["academic_year"],
                c["section"],
                str(c["active_student_count"]),
            ]
            for c in classes
        ]
        self.table.set_rows(rows, empty_text="No classes created yet.")
