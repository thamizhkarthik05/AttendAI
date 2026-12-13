"""Reusable CustomTkinter UI components for AttendAI Version 2."""

from tkinter import ttk
import customtkinter as ctk

# Color palette
SIDEBAR_BG = "#0F172A"
PRIMARY_BLUE = "#2563EB"
SUCCESS_GREEN = "#16A34A"
WARNING_AMBER = "#D97706"
ERROR_RED = "#DC2626"


class StatCard(ctk.CTkFrame):
    """A clean summary metric card."""

    def __init__(self, master, title: str, value: str = "0", subtitle: str = "") -> None:
        super().__init__(master, corner_radius=10)
        self.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            self, text=title, font=ctk.CTkFont(size=12, weight="bold"), text_color="gray"
        ).grid(row=0, column=0, padx=14, pady=(12, 2), sticky="w")

        self.value_label = ctk.CTkLabel(
            self, text=value, font=ctk.CTkFont(size=26, weight="bold")
        )
        self.value_label.grid(row=1, column=0, padx=14, pady=(0, 2), sticky="w")

        self.sub_label = ctk.CTkLabel(
            self, text=subtitle, font=ctk.CTkFont(size=11), text_color="gray"
        )
        self.sub_label.grid(row=2, column=0, padx=14, pady=(0, 10), sticky="w")

    def set_value(self, value: str, subtitle: str | None = None) -> None:
        self.value_label.configure(text=value)
        if subtitle is not None:
            self.sub_label.configure(text=subtitle)


class SimpleTable(ctk.CTkFrame):
    """A lightweight scrollable table using ttk.Treeview."""

    def __init__(self, master, headers: list[str], height: int = 260) -> None:
        super().__init__(master, corner_radius=8)
        self.headers = headers
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        style = ttk.Style()
        style.configure("AttendAI.Treeview", rowheight=26, font=("Segoe UI", 10))
        style.configure("AttendAI.Treeview.Heading", font=("Segoe UI", 10, "bold"))

        self.tree = ttk.Treeview(
            self,
            columns=headers,
            show="headings",
            style="AttendAI.Treeview",
            height=max(4, height // 28),
        )
        for h in headers:
            self.tree.heading(h, text=h, anchor="w")
            self.tree.column(h, anchor="w", width=110)

        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew", padx=(6, 0), pady=6)
        vsb.grid(row=0, column=1, sticky="ns", padx=(0, 6), pady=6)

    def set_rows(self, rows: list[list[str]], empty_text: str = "No records found.") -> None:
        for item in self.tree.get_children():
            self.tree.delete(item)
        if not rows:
            placeholder = [empty_text] + [""] * (len(self.headers) - 1)
            self.tree.insert("", "end", values=placeholder)
            return
        for row in rows:
            self.tree.insert("", "end", values=[str(v) for v in row])
