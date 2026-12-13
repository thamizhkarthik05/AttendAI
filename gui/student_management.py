"""Student registration, photo upload/validation, V1 import, and table."""

from pathlib import Path
from tkinter import filedialog, messagebox
import customtkinter as ctk

from face_recognition_engine import FaceRecognitionEngine
from gui.components import ERROR_RED, PRIMARY_BLUE, SUCCESS_GREEN, SimpleTable
from services.student_service import StudentService


class StudentManagementFrame(ctk.CTkFrame):
    """Manage students, reference photos, and Version 1 folder imports."""

    def __init__(
        self,
        master,
        student_service: StudentService,
        engine: FaceRecognitionEngine | None,
    ) -> None:
        super().__init__(master, fg_color="transparent")
        self.student_service = student_service
        self.engine = engine
        self.selected_photos: list[Path] = []
        self._class_map: dict[str, int] = {}

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        ctk.CTkLabel(
            self, text="Student Management", font=ctk.CTkFont(size=24, weight="bold")
        ).grid(row=0, column=0, padx=16, pady=(12, 8), sticky="w")

        # Registration Form
        form = ctk.CTkFrame(self, corner_radius=10)
        form.grid(row=1, column=0, padx=12, pady=6, sticky="ew")

        self.reg_entry = ctk.CTkEntry(form, placeholder_text="Reg No (e.g. 23MIS0001)", width=170)
        self.name_entry = ctk.CTkEntry(form, placeholder_text="Student Name", width=180)
        self.prog_entry = ctk.CTkEntry(form, placeholder_text="Programme", width=180)
        self.class_menu = ctk.CTkOptionMenu(form, values=["No Class"], width=150)

        self.reg_entry.grid(row=0, column=0, padx=6, pady=8)
        self.name_entry.grid(row=0, column=1, padx=6, pady=8)
        self.prog_entry.grid(row=0, column=2, padx=6, pady=8)
        self.class_menu.grid(row=0, column=3, padx=6, pady=8)

        self.photo_label = ctk.CTkLabel(form, text="0 photos selected", text_color="gray")
        self.photo_label.grid(row=1, column=0, padx=8, pady=(0, 8), sticky="w")

        ctk.CTkButton(
            form, text="Select Photos", command=self._pick_photos
        ).grid(row=1, column=1, padx=6, pady=(0, 8), sticky="w")

        ctk.CTkButton(
            form,
            text="Register Student",
            fg_color=PRIMARY_BLUE,
            command=self._register_student,
        ).grid(row=1, column=2, padx=6, pady=(0, 8), sticky="w")

        ctk.CTkButton(
            form,
            text="Import V1 Students",
            fg_color=SUCCESS_GREEN,
            command=self._import_v1,
        ).grid(row=1, column=3, padx=6, pady=(0, 8), sticky="w")

        # Search Bar
        search_bar = ctk.CTkFrame(self, fg_color="transparent")
        search_bar.grid(row=2, column=0, padx=12, pady=4, sticky="ew")
        self.search_entry = ctk.CTkEntry(
            search_bar, placeholder_text="Search by Reg No or Name...", width=260
        )
        self.search_entry.pack(side="left", padx=(0, 8))
        ctk.CTkButton(search_bar, text="Search", width=90, command=self.refresh).pack(
            side="left"
        )

        # Student Table
        self.table = SimpleTable(
            self,
            headers=["ID", "Reg No", "Name", "Programme", "Class", "Photos"],
            height=280,
        )
        self.table.grid(row=3, column=0, padx=12, pady=6, sticky="nsew")

        # Deactivate Bar
        deact_bar = ctk.CTkFrame(self, fg_color="transparent")
        deact_bar.grid(row=4, column=0, padx=12, pady=(0, 10), sticky="w")
        self.deact_id_entry = ctk.CTkEntry(
            deact_bar, placeholder_text="Student ID to deactivate", width=180
        )
        self.deact_id_entry.pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            deact_bar,
            text="Deactivate Student",
            fg_color=ERROR_RED,
            command=self._deactivate_student,
        ).pack(side="left")

    def _pick_photos(self) -> None:
        files = filedialog.askopenfilenames(
            title="Select Student Reference Photographs",
            filetypes=[("Images", "*.jpg *.jpeg *.png")],
        )
        if files:
            self.selected_photos = [Path(f) for f in files]
            self.photo_label.configure(
                text=f"{len(self.selected_photos)} photo(s) selected"
            )

    def _register_student(self) -> None:
        class_label = self.class_menu.get()
        class_id = self._class_map.get(class_label)
        try:
            self.student_service.register_student(
                registration_number=self.reg_entry.get(),
                student_name=self.name_entry.get(),
                programme=self.prog_entry.get(),
                class_id=class_id,
                photo_paths=self.selected_photos,
                engine=self.engine,
            )
            messagebox.showinfo("Success", "Student registered successfully.")
            self.reg_entry.delete(0, "end")
            self.name_entry.delete(0, "end")
            self.prog_entry.delete(0, "end")
            self.selected_photos = []
            self.photo_label.configure(text="0 photos selected")
            self.refresh()
        except Exception as exc:
            messagebox.showerror("Registration Error", str(exc))

    def _import_v1(self) -> None:
        try:
            res = self.student_service.import_v1_students()
            messagebox.showinfo(
                "V1 Student Import",
                f"Imported: {res['imported']}\nSkipped (existing): {res['skipped']}",
            )
            self.refresh()
        except Exception as exc:
            messagebox.showerror("Import Error", str(exc))

    def _deactivate_student(self) -> None:
        raw = self.deact_id_entry.get().strip()
        if not raw.isdigit():
            messagebox.showwarning("Invalid ID", "Enter a numeric Student ID.")
            return
        if messagebox.askyesno("Confirm", f"Deactivate Student ID {raw}?"):
            self.student_service.deactivate_student(int(raw))
            self.deact_id_entry.delete(0, "end")
            self.refresh()

    def refresh(self) -> None:
        classes = self.student_service.list_classes()
        self._class_map = {
            f"{c['class_name']} {c['section']}".strip(): c["class_id"] for c in classes
        }
        options = ["No Class"] + list(self._class_map.keys())
        self.class_menu.configure(values=options)

        students = self.student_service.list_students(
            search_query=self.search_entry.get()
        )
        rows = [
            [
                str(s["student_id"]),
                s["registration_number"],
                s["student_name"],
                s["programme"] or "-",
                (s["class_name"] or "-"),
                str(s["photo_count"]),
            ]
            for s in students
        ]
        self.table.set_rows(rows, empty_text="No students registered yet.")
