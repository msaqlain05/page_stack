"""Reusable UI widgets and components."""

from pathlib import Path
from typing import Callable
import customtkinter as ctk


class FileListFrame(ctk.CTkScrollableFrame):
    """Scrollable list displaying selected PowerPoint files with remove buttons."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        on_remove: Callable[[Path], None],
        **kwargs,
    ) -> None:
        super().__init__(master, **kwargs)
        self._on_remove = on_remove
        self._empty_label = ctk.CTkLabel(
            self,
            text="No files selected. Click 'Add Files' or 'Add Folder' to begin.",
            text_color=("gray50", "gray60"),
        )
        self._empty_label.pack(pady=40, padx=16)

    def set_files(self, files: list[Path]) -> None:
        """Render the current list of selected files."""
        for widget in self.winfo_children():
            widget.destroy()

        if not files:
            self._empty_label = ctk.CTkLabel(
                self,
                text="No files selected. Click 'Add Files' or 'Add Folder' to begin.",
                text_color=("gray50", "gray60"),
            )
            self._empty_label.pack(pady=40, padx=16)
            return

        for file_path in files:
            row = ctk.CTkFrame(self, fg_color=("gray90", "gray20"), corner_radius=6)
            row.pack(fill="x", padx=6, pady=4)

            label = ctk.CTkLabel(
                row,
                text=f"{file_path.name}  ({file_path.parent})",
                anchor="w",
            )
            label.pack(side="left", fill="x", expand=True, padx=10, pady=6)

            remove_btn = ctk.CTkButton(
                row,
                text="Remove",
                width=70,
                height=26,
                fg_color=("gray75", "gray30"),
                hover_color=("#d9534f", "#c9302c"),
                command=lambda p=file_path: self._on_remove(p),
            )
            remove_btn.pack(side="right", padx=8, pady=6)
