"""Subject management and student-subject enrollment screen."""

from tkinter import messagebox
import customtkinter as ctk

from gui.components import PRIMARY_BLUE, SUCCESS_GREEN, SimpleTable
from services.student_service import StudentService
from services.subject_service import SubjectService


class SubjectManagementFrame(ctk.CTkFrame):
    """Create subjects and enroll students into subjects."""

    def __init__(
        self,
        master,
        subject_service: SubjectService,
        student_service: StudentService,
    ) -> None:
        super().__init__(master, fg_color="transparent")
        self.subject_service = subject_service
        self.student_service = student_service
        self._class_map: dict[str, int] = {}
        self._subject_map: dict[str, int] = {}
        self._student_map: dict[str, int] = {}

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        ctk.CTkLabel(
            self, text="Subject Management", font=ctk.CTkFont(size=24, weight="bold")
        ).grid(row=0, column=0, padx=16, pady=(12, 8), sticky="w")

        # Add Subject Form
        form = ctk.CTkFrame(self, corner_radius=10)
        form.grid(row=1, column=0, padx=12, pady=6, sticky="ew")

        self.code_entry = ctk.CTkEntry(form, placeholder_text="Course Code", width=130)
        self.name_entry = ctk.CTkEntry(form, placeholder_text="Course Name", width=200)
        self.class_menu = ctk.CTkOptionMenu(form, values=["Select Class"], width=150)
        self.faculty_entry = ctk.CTkEntry(form, placeholder_text="Faculty (opt)", width=140)
        self.slot_entry = ctk.CTkEntry(form, placeholder_text="Slot (opt)", width=90)

        self.code_entry.pack(side="left", padx=5, pady=10)
        self.name_entry.pack(side="left", padx=5, pady=10)
        self.class_menu.pack(side="left", padx=5, pady=10)
        self.faculty_entry.pack(side="left", padx=5, pady=10)
        self.slot_entry.pack(side="left", padx=5, pady=10)
        ctk.CTkButton(
            form, text="Add Subject", fg_color=PRIMARY_BLUE, command=self._add_subject
        ).pack(side="left", padx=6, pady=10)

        # Enrollment Bar
        enroll_bar = ctk.CTkFrame(self, corner_radius=10)
        enroll_bar.grid(row=2, column=0, padx=12, pady=6, sticky="ew")
        ctk.CTkLabel(enroll_bar, text="Enroll Student:", font=ctk.CTkFont(weight="bold")).pack(
            side="left", padx=10, pady=10
        )
        self.enroll_subject_menu = ctk.CTkOptionMenu(
            enroll_bar, values=["Select Subject"], width=220
        )
        self.enroll_student_menu = ctk.CTkOptionMenu(
            enroll_bar, values=["Select Student"], width=220
        )
        self.enroll_subject_menu.pack(side="left", padx=6, pady=10)
        self.enroll_student_menu.pack(side="left", padx=6, pady=10)
        ctk.CTkButton(
            enroll_bar, text="Enroll", fg_color=SUCCESS_GREEN, command=self._enroll_student
        ).pack(side="left", padx=8, pady=10)

        self.table = SimpleTable(
            self,
            headers=["ID", "Code", "Course Name", "Class", "Faculty", "Enrolled"],
            height=300,
        )
        self.table.grid(row=3, column=0, padx=12, pady=8, sticky="nsew")

    def _add_subject(self) -> None:
        class_id = self._class_map.get(self.class_menu.get())
        if class_id is None:
            messagebox.showwarning("Missing Class", "Please create and select a class first.")
            return
        try:
            self.subject_service.create_subject(
                self.code_entry.get(),
                self.name_entry.get(),
                class_id,
                self.faculty_entry.get(),
                self.slot_entry.get(),
            )
            self.code_entry.delete(0, "end")
            self.name_entry.delete(0, "end")
            self.faculty_entry.delete(0, "end")
            self.slot_entry.delete(0, "end")
            self.refresh()
        except Exception as exc:
            messagebox.showerror("Subject Error", str(exc))

    def _enroll_student(self) -> None:
        sub_id = self._subject_map.get(self.enroll_subject_menu.get())
        st_id = self._student_map.get(self.enroll_student_menu.get())
        if sub_id is None or st_id is None:
            messagebox.showwarning("Selection Required", "Select both a subject and a student.")
            return
        self.subject_service.enroll_student(st_id, sub_id)
        messagebox.showinfo("Enrolled", "Student enrolled in subject.")
        self.refresh()

    def refresh(self) -> None:
        classes = self.student_service.list_classes()
        self._class_map = {
            f"{c['class_name']} {c['section']}".strip(): c["class_id"] for c in classes
        }
        self.class_menu.configure(
            values=list(self._class_map.keys()) or ["No Classes"]
        )

        subjects = self.subject_service.list_subjects()
        self._subject_map = {
            f"{s['course_code']} - {s['course_name']}": s["subject_id"] for s in subjects
        }
        self.enroll_subject_menu.configure(
            values=list(self._subject_map.keys()) or ["No Subjects"]
        )

        students = self.student_service.list_students()
        self._student_map = {
            f"{s['registration_number']} - {s['student_name']}": s["student_id"]
            for s in students
        }
        self.enroll_student_menu.configure(
            values=list(self._student_map.keys()) or ["No Students"]
        )

        rows = [
            [
                str(s["subject_id"]),
                s["course_code"],
                s["course_name"],
                s["class_name"],
                s["faculty_name"] or "-",
                str(s["enrolled_count"]),
            ]
            for s in subjects
        ]
        self.table.set_rows(rows, empty_text="No subjects created yet.")
