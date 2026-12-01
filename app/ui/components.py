"""Reusable UI widgets and components."""

from pathlib import Path
from typing import Callable
import customtkinter as ctk


class FileListFrame(ctk.CTkScrollableFrame):
    """Scrollable list displaying queued files with reorder and remove controls."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        on_remove: Callable[[Path], None],
        on_move_up: Callable[[int], None] | None = None,
        on_move_down: Callable[[int], None] | None = None,
        empty_text: str = "No files selected. Click 'Add Files' or 'Add Folder' to begin.",
        **kwargs,
    ) -> None:
        super().__init__(master, **kwargs)
        self._on_remove = on_remove
        self._on_move_up = on_move_up
        self._on_move_down = on_move_down
        self._empty_text = empty_text
        self._render_empty()

    def _render_empty(self) -> None:
        label = ctk.CTkLabel(
            self,
            text=self._empty_text,
            text_color=("gray50", "gray60"),
        )
        label.pack(pady=40, padx=16)

    def set_files(
        self,
        files: list[Path],
        detail_provider: Callable[[Path], str] | None = None,
    ) -> None:
        """Render the current ordered list of files."""
        for widget in self.winfo_children():
            widget.destroy()

        if not files:
            self._render_empty()
            return

        total = len(files)
        for index, file_path in enumerate(files):
            row = ctk.CTkFrame(self, fg_color=("gray90", "gray20"), corner_radius=6)
            row.pack(fill="x", padx=6, pady=4)

            detail = f"  •  {detail_provider(file_path)}" if detail_provider else ""
            label = ctk.CTkLabel(
                row,
                text=f"#{index + 1}  {file_path.name}{detail}",
                anchor="w",
            )
            label.pack(side="left", fill="x", expand=True, padx=10, pady=6)

            remove_btn = ctk.CTkButton(
                row,
                text="Remove",
                width=68,
                height=26,
                fg_color=("gray75", "gray30"),
                hover_color=("#d9534f", "#c9302c"),
                command=lambda p=file_path: self._on_remove(p),
            )
            remove_btn.pack(side="right", padx=(4, 8), pady=6)

            if self._on_move_down is not None:
                down_btn = ctk.CTkButton(
                    row,
                    text="↓",
                    width=30,
                    height=26,
                    fg_color=("gray78", "gray28"),
                    state="normal" if index < total - 1 else "disabled",
                    command=lambda idx=index: self._on_move_down(idx),
                )
                down_btn.pack(side="right", padx=2, pady=6)

            if self._on_move_up is not None:
                up_btn = ctk.CTkButton(
                    row,
                    text="↑",
                    width=30,
                    height=26,
                    fg_color=("gray78", "gray28"),
                    state="normal" if index > 0 else "disabled",
                    command=lambda idx=index: self._on_move_up(idx),
                )
                up_btn.pack(side="right", padx=2, pady=6)
