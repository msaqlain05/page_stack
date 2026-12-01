"""Reusable UI widgets and components."""

from pathlib import Path
from typing import Callable
import customtkinter as ctk


class ToolCard(ctk.CTkFrame):
    """iLovePDF-style tool card with colored icon badge, title, and description."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        title: str,
        description: str,
        badge_text: str,
        badge_color: str,
        on_click: Callable[[], None],
        **kwargs,
    ) -> None:
        super().__init__(
            master,
            fg_color="#FFFFFF",
            corner_radius=14,
            border_width=1,
            border_color="#E2E8F0",
            cursor="hand2",
            **kwargs,
        )
        self._on_click = on_click

        inner = ctk.CTkFrame(self, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=20, pady=20)

        badge = ctk.CTkFrame(
            inner,
            width=44,
            height=44,
            corner_radius=10,
            fg_color=badge_color,
        )
        badge.pack(anchor="w", pady=(0, 14))
        badge.pack_propagate(False)

        badge_lbl = ctk.CTkLabel(
            badge,
            text=badge_text,
            text_color="#FFFFFF",
            font=ctk.CTkFont(size=18, weight="bold"),
        )
        badge_lbl.place(relx=0.5, rely=0.5, anchor="center")

        title_lbl = ctk.CTkLabel(
            inner,
            text=title,
            text_color="#111827",
            font=ctk.CTkFont(size=17, weight="bold"),
            anchor="w",
        )
        title_lbl.pack(anchor="w", pady=(0, 6))

        desc_lbl = ctk.CTkLabel(
            inner,
            text=description,
            text_color="#6B7280",
            font=ctk.CTkFont(size=12),
            justify="left",
            wraplength=220,
            anchor="w",
        )
        desc_lbl.pack(anchor="w", fill="x")

        for widget in (self, inner, badge, badge_lbl, title_lbl, desc_lbl):
            widget.bind("<Button-1>", self._handle_click)
            widget.bind("<Enter>", self._on_enter)
            widget.bind("<Leave>", self._on_leave)

    def _handle_click(self, _event=None) -> None:
        self._on_click()

    def _on_enter(self, _event=None) -> None:
        self.configure(border_color="#111827", border_width=2)

    def _on_leave(self, _event=None) -> None:
        self.configure(border_color="#E2E8F0", border_width=1)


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
        super().__init__(
            master,
            fg_color="#F8FAFC",
            corner_radius=10,
            border_width=1,
            border_color="#E2E8F0",
            **kwargs,
        )
        self._on_remove = on_remove
        self._on_move_up = on_move_up
        self._on_move_down = on_move_down
        self._empty_text = empty_text
        self._render_empty()

    def _render_empty(self) -> None:
        label = ctk.CTkLabel(
            self,
            text=self._empty_text,
            text_color="#6B7280",
        )
        label.pack(pady=48, padx=16)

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
            row = ctk.CTkFrame(
                self,
                fg_color="#FFFFFF",
                corner_radius=8,
                border_width=1,
                border_color="#E5E7EB",
            )
            row.pack(fill="x", padx=6, pady=4)

            detail = f"  •  {detail_provider(file_path)}" if detail_provider else ""
            label = ctk.CTkLabel(
                row,
                text=f"#{index + 1}  {file_path.name}{detail}",
                text_color="#111827",
                anchor="w",
            )
            label.pack(side="left", fill="x", expand=True, padx=12, pady=8)

            remove_btn = ctk.CTkButton(
                row,
                text="Remove",
                width=68,
                height=26,
                fg_color="#F3F4F6",
                text_color="#374151",
                hover_color="#FEE2E2",
                command=lambda p=file_path: self._on_remove(p),
            )
            remove_btn.pack(side="right", padx=(4, 8), pady=6)

            if self._on_move_down is not None:
                down_btn = ctk.CTkButton(
                    row,
                    text="↓",
                    width=30,
                    height=26,
                    fg_color="#F3F4F6",
                    text_color="#111827",
                    hover_color="#E5E7EB",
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
                    fg_color="#F3F4F6",
                    text_color="#111827",
                    hover_color="#E5E7EB",
                    state="normal" if index > 0 else "disabled",
                    command=lambda idx=index: self._on_move_up(idx),
                )
                up_btn.pack(side="right", padx=2, pady=6)
