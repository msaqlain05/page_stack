"""Main application window."""

from pathlib import Path
import threading
from tkinter import filedialog, messagebox
import customtkinter as ctk

from app.config import APP_NAME, APP_VERSION, WINDOW_SIZE
from app.core.converter import ConversionResult, PPTConverter
from app.core.validator import collect_ppt_files
from app.ui.components import FileListFrame


class MainWindow:
    """Main GUI window for the PPT to PDF Converter."""

    def __init__(self) -> None:
        ctk.set_appearance_mode("System")
        ctk.set_default_color_theme("blue")

        self.root = ctk.CTk()
        self.root.title(f"{APP_NAME} v{APP_VERSION}")
        self.root.geometry(WINDOW_SIZE)
        self.root.minsize(640, 440)

        self._converter = PPTConverter()
        self._files: list[Path] = []
        self._output_dir: Path | None = None
        self._is_converting = False

        self._build_ui()

    def _build_ui(self) -> None:
        """Construct all UI widgets and layout."""
        container = ctk.CTkFrame(self.root, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=20, pady=18)

        header = ctk.CTkLabel(
            container,
            text=APP_NAME,
            font=ctk.CTkFont(size=22, weight="bold"),
        )
        header.pack(anchor="w")

        subtitle = ctk.CTkLabel(
            container,
            text="Convert .ppt and .pptx presentations into PDF documents.",
            text_color=("gray45", "gray65"),
        )
        subtitle.pack(anchor="w", pady=(2, 12))

        toolbar = ctk.CTkFrame(container, fg_color="transparent")
        toolbar.pack(fill="x", pady=(0, 10))

        self._add_files_btn = ctk.CTkButton(
            toolbar, text="Add Files", width=110, command=self._on_add_files
        )
        self._add_files_btn.pack(side="left", padx=(0, 8))

        self._add_folder_btn = ctk.CTkButton(
            toolbar, text="Add Folder", width=110, command=self._on_add_folder
        )
        self._add_folder_btn.pack(side="left", padx=(0, 8))

        self._clear_btn = ctk.CTkButton(
            toolbar,
            text="Clear List",
            width=100,
            fg_color=("gray75", "gray30"),
            command=self._on_clear,
        )
        self._clear_btn.pack(side="right")

        self._file_list = FileListFrame(
            container, on_remove=self._on_remove_file, height=180
        )
        self._file_list.pack(fill="both", expand=True, pady=(0, 12))

        output_row = ctk.CTkFrame(container, fg_color="transparent")
        output_row.pack(fill="x", pady=(0, 12))

        output_label = ctk.CTkLabel(output_row, text="Output Folder:")
        output_label.pack(side="left", padx=(0, 8))

        self._output_entry = ctk.CTkEntry(
            output_row,
            placeholder_text="Same folder as source file (default)",
        )
        self._output_entry.configure(state="readonly")
        self._output_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self._browse_btn = ctk.CTkButton(
            output_row, text="Browse", width=90, command=self._on_select_output_dir
        )
        self._browse_btn.pack(side="left")

        self._progress = ctk.CTkProgressBar(container)
        self._progress.set(0)
        self._progress.pack(fill="x", pady=(0, 6))

        footer = ctk.CTkFrame(container, fg_color="transparent")
        footer.pack(fill="x")

        self._status_label = ctk.CTkLabel(
            footer, text="Ready", text_color=("gray45", "gray65")
        )
        self._status_label.pack(side="left")

        self._convert_btn = ctk.CTkButton(
            footer,
            text="Convert to PDF",
            width=150,
            height=36,
            font=ctk.CTkFont(weight="bold"),
            command=self._on_convert,
        )
        self._convert_btn.pack(side="right")

    def _on_add_files(self) -> None:
        selected = filedialog.askopenfilenames(
            title="Select PowerPoint Files",
            filetypes=[("PowerPoint Files", "*.ppt *.pptx")],
        )
        if not selected:
            return
        self._merge_files([Path(p) for p in selected])

    def _on_add_folder(self) -> None:
        folder = filedialog.askdirectory(title="Select Folder Containing Presentations")
        if not folder:
            return
        self._merge_files([Path(folder)])

    def _merge_files(self, paths: list[Path]) -> None:
        new_files = collect_ppt_files(self._files + paths)
        self._files = new_files
        self._file_list.set_files(self._files)
        self._status_label.configure(text=f"{len(self._files)} file(s) queued")

    def _on_remove_file(self, file_path: Path) -> None:
        if self._is_converting:
            return
        self._files = [f for f in self._files if f != file_path]
        self._file_list.set_files(self._files)
        self._status_label.configure(text=f"{len(self._files)} file(s) queued")

    def _on_clear(self) -> None:
        if self._is_converting:
            return
        self._files.clear()
        self._file_list.set_files(self._files)
        self._progress.set(0)
        self._status_label.configure(text="Ready")

    def _on_select_output_dir(self) -> None:
        folder = filedialog.askdirectory(title="Select Output Folder")
        if not folder:
            return
        self._output_dir = Path(folder)
        self._output_entry.configure(state="normal")
        self._output_entry.delete(0, "end")
        self._output_entry.insert(0, str(self._output_dir))
        self._output_entry.configure(state="readonly")

    def _set_controls_enabled(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        self._add_files_btn.configure(state=state)
        self._add_folder_btn.configure(state=state)
        self._clear_btn.configure(state=state)
        self._browse_btn.configure(state=state)
        self._convert_btn.configure(state=state)

    def _on_convert(self) -> None:
        if self._is_converting:
            return
        if not self._files:
            messagebox.showwarning("No Files", "Please add at least one .ppt or .pptx file.")
            return

        self._is_converting = True
        self._set_controls_enabled(False)
        self._progress.set(0)
        self._status_label.configure(text="Starting conversion...")

        files_snapshot = list(self._files)
        output_dir = self._output_dir

        thread = threading.Thread(
            target=self._run_conversion,
            args=(files_snapshot, output_dir),
            daemon=True,
        )
        thread.start()

    def _run_conversion(self, files: list[Path], output_dir: Path | None) -> None:
        def on_progress(done: int, total: int, result: ConversionResult) -> None:
            self.root.after(0, self._handle_progress, done, total, result)

        results = self._converter.convert_batch(
            files, output_dir=output_dir, on_progress=on_progress
        )
        self.root.after(0, self._handle_complete, results)

    def _handle_progress(self, done: int, total: int, result: ConversionResult) -> None:
        self._progress.set(done / total if total else 1)
        status = "Converted" if result.success else "Failed"
        self._status_label.configure(
            text=f"[{done}/{total}] {status}: {result.input_path.name}"
        )

    def _handle_complete(self, results: list[ConversionResult]) -> None:
        self._is_converting = False
        self._set_controls_enabled(True)

        succeeded = sum(1 for r in results if r.success)
        failed = [r for r in results if not r.success]

        if failed:
            errors = "\n".join(f"- {r.input_path.name}: {r.error}" for r in failed)
            self._status_label.configure(
                text=f"Completed with errors ({succeeded} succeeded, {len(failed)} failed)"
            )
            messagebox.showerror(
                "Conversion Completed with Errors",
                f"Succeeded: {succeeded}\nFailed: {len(failed)}\n\n{errors}",
            )
        else:
            self._status_label.configure(
                text=f"Done! Converted {succeeded} file(s) to PDF."
            )
            messagebox.showinfo(
                "Conversion Complete",
                f"Successfully converted {succeeded} file(s) to PDF.",
            )

    def run(self) -> None:
        """Start the UI event loop."""
        self.root.mainloop()
