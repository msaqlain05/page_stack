"""Main application window with iLovePDF-style card dashboard and tool views."""

from pathlib import Path
import threading
from tkinter import filedialog, messagebox
from typing import Callable
import webbrowser
import customtkinter as ctk

from app.config import (
    APP_NAME,
    APP_VERSION,
    AUTHOR_NAME,
    DEFAULT_OUTPUT_DIR,
    GITHUB_URL,
    WINDOW_SIZE,
    get_resource_path,
    load_settings,
    save_settings,
)
from app.core.converter import (
    ConversionResult,
    ExcelConverter,
    ImageConverter,
    PPTConverter,
    WordConverter,
)
from app.core.pdf_merger import MergeResult, PDFMerger
from app.core.pdf_tools import (
    CompressResult,
    PDFCompressor,
    PDFToImageConverter,
    PDFToImageResult,
)
from app.core.validator import (
    collect_excel_files,
    collect_image_files,
    collect_pdf_files,
    collect_ppt_files,
    collect_word_files,
)
from app.ui.components import FileListFrame, ToolCard

ACCENT_PRIMARY = "#E85D3F"
ACCENT_HOVER = "#D1492C"
BG_CANVAS = "#F5F6FA"
TEXT_DARK = "#111827"
TEXT_MUTED = "#6B7280"


class _OfficeConvertPanel:
    """Reusable tool workspace for batch converting PPT or Word files to PDF."""

    def __init__(
        self,
        root: ctk.CTk,
        parent: ctk.CTkFrame,
        converter: PPTConverter | WordConverter,
        merger: PDFMerger,
        collector: Callable[[list[Path]], list[Path]],
        file_dialog_title: str,
        file_types: list[tuple[str, str]],
        empty_text: str,
        merged_filename: str,
        accent_color: str = ACCENT_PRIMARY,
    ) -> None:
        self._root = root
        self._converter = converter
        self._merger = merger
        self._collector = collector
        self._file_dialog_title = file_dialog_title
        self._file_types = file_types
        self._merged_filename = merged_filename
        self._accent_color = accent_color

        saved_dir = load_settings().get("last_output_dir")
        self._files: list[Path] = []
        self._output_dir: Path = Path(saved_dir) if saved_dir else DEFAULT_OUTPUT_DIR
        self._is_converting = False

        self._build(parent, empty_text)

    def _build(self, parent: ctk.CTkFrame, empty_text: str) -> None:
        toolbar = ctk.CTkFrame(parent, fg_color="transparent")
        toolbar.pack(fill="x", pady=(4, 10))

        self._add_files_btn = ctk.CTkButton(
            toolbar,
            text="Add Files",
            width=115,
            height=34,
            corner_radius=8,
            fg_color=self._accent_color,
            command=self._on_add_files,
        )
        self._add_files_btn.pack(side="left", padx=(0, 8))

        self._add_folder_btn = ctk.CTkButton(
            toolbar,
            text="Add Folder",
            width=115,
            height=34,
            corner_radius=8,
            fg_color="#F3F4F6",
            text_color=TEXT_DARK,
            hover_color="#E5E7EB",
            command=self._on_add_folder,
        )
        self._add_folder_btn.pack(side="left", padx=(0, 8))

        self._clear_btn = ctk.CTkButton(
            toolbar,
            text="Clear List",
            width=100,
            height=34,
            corner_radius=8,
            fg_color="#F3F4F6",
            text_color=TEXT_MUTED,
            hover_color="#FEE2E2",
            command=self._on_clear,
        )
        self._clear_btn.pack(side="right")

        self._file_list = FileListFrame(
            parent,
            on_remove=self._on_remove,
            on_move_up=lambda idx: self._move_item(idx, -1),
            on_move_down=lambda idx: self._move_item(idx, 1),
            empty_text=empty_text,
            height=210,
        )
        self._file_list.pack(fill="both", expand=True, pady=(0, 12))

        output_row = ctk.CTkFrame(parent, fg_color="transparent")
        output_row.pack(fill="x", pady=(0, 10))

        ctk.CTkLabel(
            output_row, text="Output Folder:", text_color=TEXT_DARK
        ).pack(side="left", padx=(0, 8))
        self._output_entry = ctk.CTkEntry(
            output_row,
            fg_color="#F8FAFC",
            border_color="#E2E8F0",
            text_color=TEXT_DARK,
        )
        self._output_entry.insert(0, str(self._output_dir))
        self._output_entry.configure(state="readonly")
        self._output_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self._browse_btn = ctk.CTkButton(
            output_row,
            text="Browse",
            width=90,
            fg_color="#F3F4F6",
            text_color=TEXT_DARK,
            hover_color="#E5E7EB",
            command=self._on_select_output_dir,
        )
        self._browse_btn.pack(side="left")

        option_row = ctk.CTkFrame(parent, fg_color="transparent")
        option_row.pack(fill="x", pady=(0, 12))

        self._merge_var = ctk.BooleanVar(value=False)
        self._merge_chk = ctk.CTkCheckBox(
            option_row,
            text="Also merge all converted PDFs into one PDF (in order)",
            text_color=TEXT_DARK,
            fg_color=self._accent_color,
            variable=self._merge_var,
        )
        self._merge_chk.pack(side="left")

        self._progress = ctk.CTkProgressBar(parent, progress_color=self._accent_color)
        self._progress.set(0)
        self._progress.pack(fill="x", pady=(0, 8))

        footer = ctk.CTkFrame(parent, fg_color="transparent")
        footer.pack(fill="x")

        self._status_label = ctk.CTkLabel(footer, text="Ready", text_color=TEXT_MUTED)
        self._status_label.pack(side="left")

        self._convert_btn = ctk.CTkButton(
            footer,
            text="Convert to PDF",
            width=165,
            height=40,
            corner_radius=10,
            fg_color=self._accent_color,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._on_convert,
        )
        self._convert_btn.pack(side="right")

    def _move_item(self, index: int, delta: int) -> None:
        target = index + delta
        if 0 <= target < len(self._files):
            self._files[index], self._files[target] = (
                self._files[target],
                self._files[index],
            )
            self._refresh()

    def _on_add_files(self) -> None:
        selected = filedialog.askopenfilenames(
            title=self._file_dialog_title, filetypes=self._file_types
        )
        if selected:
            self._files = self._collector(self._files + [Path(p) for p in selected])
            self._refresh()

    def _on_add_folder(self) -> None:
        folder = filedialog.askdirectory(title="Select Folder")
        if folder:
            self._files = self._collector(self._files + [Path(folder)])
            self._refresh()

    def _on_remove(self, file_path: Path) -> None:
        if self._is_converting:
            return
        self._files = [f for f in self._files if f != file_path]
        self._refresh()

    def _on_clear(self) -> None:
        if self._is_converting:
            return
        self._files.clear()
        self._progress.set(0)
        self._refresh()

    def _refresh(self) -> None:
        self._file_list.set_files(self._files)
        text = f"{len(self._files)} file(s) queued" if self._files else "Ready"
        self._status_label.configure(text=text)

    def _on_select_output_dir(self) -> None:
        folder = filedialog.askdirectory(title="Select Output Folder")
        if not folder:
            return
        self._output_dir = Path(folder)
        settings = load_settings()
        settings["last_output_dir"] = str(self._output_dir)
        save_settings(settings)
        self._output_entry.configure(state="normal")
        self._output_entry.delete(0, "end")
        self._output_entry.insert(0, str(self._output_dir))
        self._output_entry.configure(state="readonly")

    def _set_controls(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        for widget in (
            self._add_files_btn,
            self._add_folder_btn,
            self._clear_btn,
            self._browse_btn,
            self._convert_btn,
            self._merge_chk,
        ):
            widget.configure(state=state)

    def _on_convert(self) -> None:
        if self._is_converting:
            return
        if not self._files:
            messagebox.showwarning("No Files", "Please add at least one file to convert.")
            return

        self._is_converting = True
        self._set_controls(False)
        self._progress.set(0)
        self._status_label.configure(text="Starting conversion...")

        snapshot = list(self._files)
        output_dir = self._output_dir
        merge_after = self._merge_var.get()

        threading.Thread(
            target=self._run_conversion,
            args=(snapshot, output_dir, merge_after),
            daemon=True,
        ).start()

    def _run_conversion(
        self, files: list[Path], output_dir: Path | None, merge_after: bool
    ) -> None:
        def on_progress(done: int, total: int, result: ConversionResult) -> None:
            self._root.after(0, self._handle_progress, done, total, result)

        results = self._converter.convert_batch(
            files, output_dir=output_dir, on_progress=on_progress
        )

        merge_result: MergeResult | None = None
        merge_error: str | None = None
        if merge_after:
            converted_pdfs = [r.output_path for r in results if r.success and r.output_path]
            if converted_pdfs:
                target_dir = output_dir if output_dir else converted_pdfs[0].parent
                merged_path = target_dir / self._merged_filename
                try:
                    merge_result = self._merger.merge(converted_pdfs, merged_path)
                except Exception as exc:
                    merge_error = str(exc)

        self._root.after(0, self._handle_complete, results, merge_result, merge_error)

    def _handle_progress(
        self, done: int, total: int, result: ConversionResult
    ) -> None:
        self._progress.set(done / total if total else 1)
        status = "Converted" if result.success else "Failed"
        self._status_label.configure(
            text=f"[{done}/{total}] {status}: {result.input_path.name}"
        )

    def _handle_complete(
        self,
        results: list[ConversionResult],
        merge_result: MergeResult | None,
        merge_error: str | None,
    ) -> None:
        self._is_converting = False
        self._set_controls(True)

        succeeded = sum(1 for r in results if r.success)
        failed = [r for r in results if not r.success]

        if failed or merge_error:
            lines = [f"- {r.input_path.name}: {r.error}" for r in failed]
            if merge_error:
                lines.append(f"- Merge failed: {merge_error}")
            self._status_label.configure(
                text=f"Completed with errors ({succeeded} converted, {len(failed)} failed)"
            )
            messagebox.showerror("Conversion Errors", "\n".join(lines))
            return

        if merge_result is not None:
            self._status_label.configure(
                text=f"Done! Converted {succeeded} file(s) and merged {merge_result.total_pages} pages."
            )
            messagebox.showinfo(
                "Conversion & Merge Complete",
                f"Converted {succeeded} file(s) and merged all {merge_result.total_pages} pages into:\n{merge_result.output_path}",
            )
        else:
            self._status_label.configure(
                text=f"Done! Converted {succeeded} file(s) to PDF."
            )
            messagebox.showinfo(
                "Conversion Complete",
                f"Successfully converted {succeeded} file(s) to PDF.",
            )


class _PDFBatchPanel:
    """Shared base panel for batch PDF tools (PDF-to-Image and Compress PDF)."""

    def __init__(
        self,
        root: ctk.CTk,
        parent: ctk.CTkFrame,
        empty_text: str,
        action_text: str,
        accent_color: str,
    ) -> None:
        self._root = root
        self._accent_color = accent_color
        self._files: list[Path] = []
        saved_dir = load_settings().get("last_output_dir")
        self._output_dir: Path = Path(saved_dir) if saved_dir else DEFAULT_OUTPUT_DIR
        self._is_running = False

        toolbar = ctk.CTkFrame(parent, fg_color="transparent")
        toolbar.pack(fill="x", pady=(4, 10))

        self._add_files_btn = ctk.CTkButton(
            toolbar,
            text="Add PDFs",
            width=115,
            height=34,
            corner_radius=8,
            fg_color=accent_color,
            command=self._on_add_files,
        )
        self._add_files_btn.pack(side="left", padx=(0, 8))

        self._add_folder_btn = ctk.CTkButton(
            toolbar,
            text="Add Folder",
            width=115,
            height=34,
            corner_radius=8,
            fg_color="#F3F4F6",
            text_color=TEXT_DARK,
            hover_color="#E5E7EB",
            command=self._on_add_folder,
        )
        self._add_folder_btn.pack(side="left", padx=(0, 8))

        self._clear_btn = ctk.CTkButton(
            toolbar,
            text="Clear List",
            width=100,
            height=34,
            corner_radius=8,
            fg_color="#F3F4F6",
            text_color=TEXT_MUTED,
            hover_color="#FEE2E2",
            command=self._on_clear,
        )
        self._clear_btn.pack(side="right")

        self._file_list = FileListFrame(
            parent,
            on_remove=self._on_remove,
            empty_text=empty_text,
            height=190,
        )
        self._file_list.pack(fill="both", expand=True, pady=(0, 12))

        self._options_frame = ctk.CTkFrame(parent, fg_color="transparent")
        self._options_frame.pack(fill="x", pady=(0, 10))
        self._build_options(self._options_frame)

        output_row = ctk.CTkFrame(parent, fg_color="transparent")
        output_row.pack(fill="x", pady=(0, 10))

        ctk.CTkLabel(output_row, text="Output Folder:", text_color=TEXT_DARK).pack(
            side="left", padx=(0, 8)
        )
        self._output_entry = ctk.CTkEntry(
            output_row,
            fg_color="#F8FAFC",
            border_color="#E2E8F0",
            text_color=TEXT_DARK,
        )
        self._output_entry.insert(0, str(self._output_dir))
        self._output_entry.configure(state="readonly")
        self._output_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self._browse_btn = ctk.CTkButton(
            output_row,
            text="Browse",
            width=90,
            fg_color="#F3F4F6",
            text_color=TEXT_DARK,
            hover_color="#E5E7EB",
            command=self._on_select_output_dir,
        )
        self._browse_btn.pack(side="left")

        self._progress = ctk.CTkProgressBar(parent, progress_color=accent_color)
        self._progress.set(0)
        self._progress.pack(fill="x", pady=(0, 8))

        footer = ctk.CTkFrame(parent, fg_color="transparent")
        footer.pack(fill="x")

        self._status_label = ctk.CTkLabel(footer, text="Ready", text_color=TEXT_MUTED)
        self._status_label.pack(side="left")

        self._action_btn = ctk.CTkButton(
            footer,
            text=action_text,
            width=165,
            height=40,
            corner_radius=10,
            fg_color=accent_color,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._on_run,
        )
        self._action_btn.pack(side="right")

    def _build_options(self, parent: ctk.CTkFrame) -> None:
        pass

    def _on_add_files(self) -> None:
        selected = filedialog.askopenfilenames(
            title="Select PDF Files", filetypes=[("PDF Files", "*.pdf")]
        )
        if selected:
            self._files = collect_pdf_files(self._files + [Path(p) for p in selected])
            self._refresh()

    def _on_add_folder(self) -> None:
        folder = filedialog.askdirectory(title="Select Folder Containing PDFs")
        if folder:
            self._files = collect_pdf_files(self._files + [Path(folder)])
            self._refresh()

    def _on_remove(self, file_path: Path) -> None:
        if self._is_running:
            return
        self._files = [f for f in self._files if f != file_path]
        self._refresh()

    def _on_clear(self) -> None:
        if self._is_running:
            return
        self._files.clear()
        self._progress.set(0)
        self._refresh()

    def _refresh(self) -> None:
        self._file_list.set_files(self._files)
        text = f"{len(self._files)} PDF(s) queued" if self._files else "Ready"
        self._status_label.configure(text=text)

    def _on_select_output_dir(self) -> None:
        folder = filedialog.askdirectory(title="Select Output Folder")
        if not folder:
            return
        self._output_dir = Path(folder)
        settings = load_settings()
        settings["last_output_dir"] = str(self._output_dir)
        save_settings(settings)
        self._output_entry.configure(state="normal")
        self._output_entry.delete(0, "end")
        self._output_entry.insert(0, str(self._output_dir))
        self._output_entry.configure(state="readonly")

    def _set_controls(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        for widget in (
            self._add_files_btn,
            self._add_folder_btn,
            self._clear_btn,
            self._browse_btn,
            self._action_btn,
        ):
            widget.configure(state=state)

    def _on_run(self) -> None:
        raise NotImplementedError


class _PDFToImagePanel(_PDFBatchPanel):
    """Tool workspace for exporting PDF pages to PNG or JPG images."""

    def __init__(self, root: ctk.CTk, parent: ctk.CTkFrame) -> None:
        self._converter = PDFToImageConverter()
        super().__init__(
            root=root,
            parent=parent,
            empty_text="No PDFs queued. Add PDF files to export each page as PNG or JPG.",
            action_text="Export Images",
            accent_color="#0EA5E9",
        )

    def _build_options(self, parent: ctk.CTkFrame) -> None:
        ctk.CTkLabel(parent, text="Format:", text_color=TEXT_DARK).pack(
            side="left", padx=(0, 6)
        )
        self._format_var = ctk.StringVar(value="PNG")
        self._format_menu = ctk.CTkOptionMenu(
            parent,
            values=["PNG", "JPG"],
            variable=self._format_var,
            width=100,
        )
        self._format_menu.pack(side="left", padx=(0, 18))

        ctk.CTkLabel(parent, text="Resolution (DPI):", text_color=TEXT_DARK).pack(
            side="left", padx=(0, 6)
        )
        self._dpi_var = ctk.StringVar(value="150")
        self._dpi_menu = ctk.CTkOptionMenu(
            parent,
            values=["100", "150", "200", "300"],
            variable=self._dpi_var,
            width=100,
        )
        self._dpi_menu.pack(side="left")

    def _on_run(self) -> None:
        if self._is_running:
            return
        if not self._files:
            messagebox.showwarning("No Files", "Please add at least one PDF file.")
            return

        self._is_running = True
        self._set_controls(False)
        self._progress.set(0)
        self._status_label.configure(text="Exporting PDF pages...")

        snapshot = list(self._files)
        fmt = self._format_var.get()
        dpi = int(self._dpi_var.get())
        out_dir = self._output_dir

        threading.Thread(
            target=self._run_worker,
            args=(snapshot, out_dir, fmt, dpi),
            daemon=True,
        ).start()

    def _run_worker(
        self, files: list[Path], out_dir: Path, fmt: str, dpi: int
    ) -> None:
        def on_progress(done: int, total: int, result: PDFToImageResult) -> None:
            self._root.after(0, self._handle_progress, done, total, result)

        results = self._converter.convert_batch(
            files, output_dir=out_dir, image_format=fmt, dpi=dpi, on_progress=on_progress
        )
        self._root.after(0, self._handle_complete, results)

    def _handle_progress(
        self, done: int, total: int, result: PDFToImageResult
    ) -> None:
        self._progress.set(done / total if total else 1)
        status = f"Exported {result.page_count} page(s)" if result.success else "Failed"
        self._status_label.configure(
            text=f"[{done}/{total}] {result.input_path.name}: {status}"
        )

    def _handle_complete(self, results: list[PDFToImageResult]) -> None:
        self._is_running = False
        self._set_controls(True)
        failed = [r for r in results if not r.success]
        total_pages = sum(r.page_count for r in results if r.success)

        if failed:
            lines = [f"- {r.input_path.name}: {r.error}" for r in failed]
            self._status_label.configure(text="Completed with errors")
            messagebox.showerror("Export Errors", "\n".join(lines))
            return

        self._status_label.configure(
            text=f"Done! Exported {total_pages} page(s) to images."
        )
        messagebox.showinfo(
            "Export Complete",
            f"Successfully exported {total_pages} page(s) into:\n{self._output_dir}",
        )


class _PDFCompressPanel(_PDFBatchPanel):
    """Tool workspace for compressing PDF files."""

    QUALITY_LABELS = {
        "Low (Smallest File)": "low",
        "Medium (Balanced)": "medium",
        "High (Best Quality)": "high",
    }

    def __init__(self, root: ctk.CTk, parent: ctk.CTkFrame) -> None:
        self._compressor = PDFCompressor()
        super().__init__(
            root=root,
            parent=parent,
            empty_text="No PDFs queued. Add PDF files to reduce file size.",
            action_text="Compress PDFs",
            accent_color="#9333EA",
        )

    def _build_options(self, parent: ctk.CTkFrame) -> None:
        ctk.CTkLabel(parent, text="Compression Level:", text_color=TEXT_DARK).pack(
            side="left", padx=(0, 8)
        )
        self._quality_var = ctk.StringVar(value="Medium (Balanced)")
        self._quality_menu = ctk.CTkOptionMenu(
            parent,
            values=list(self.QUALITY_LABELS.keys()),
            variable=self._quality_var,
            width=190,
        )
        self._quality_menu.pack(side="left")

    def _on_run(self) -> None:
        if self._is_running:
            return
        if not self._files:
            messagebox.showwarning("No Files", "Please add at least one PDF file.")
            return

        self._is_running = True
        self._set_controls(False)
        self._progress.set(0)
        self._status_label.configure(text="Compressing PDFs...")

        snapshot = list(self._files)
        quality = self.QUALITY_LABELS[self._quality_var.get()]
        out_dir = self._output_dir

        threading.Thread(
            target=self._run_worker,
            args=(snapshot, out_dir, quality),
            daemon=True,
        ).start()

    def _run_worker(self, files: list[Path], out_dir: Path, quality: str) -> None:
        def on_progress(done: int, total: int, result: CompressResult) -> None:
            self._root.after(0, self._handle_progress, done, total, result)

        results = self._compressor.compress_batch(
            files, output_dir=out_dir, quality=quality, on_progress=on_progress
        )
        self._root.after(0, self._handle_complete, results)

    def _handle_progress(self, done: int, total: int, result: CompressResult) -> None:
        self._progress.set(done / total if total else 1)
        status = "Compressed" if result.success else "Failed"
        self._status_label.configure(
            text=f"[{done}/{total}] {status}: {result.input_path.name}"
        )

    def _handle_complete(self, results: list[CompressResult]) -> None:
        self._is_running = False
        self._set_controls(True)
        failed = [r for r in results if not r.success]

        if failed:
            lines = [f"- {r.input_path.name}: {r.error}" for r in failed]
            self._status_label.configure(text="Completed with errors")
            messagebox.showerror("Compression Errors", "\n".join(lines))
            return

        orig_total = sum(r.original_size for r in results)
        comp_total = sum(r.compressed_size for r in results)
        saved_pct = (
            max(0.0, (orig_total - comp_total) / orig_total * 100.0)
            if orig_total > 0
            else 0.0
        )
        self._status_label.configure(
            text=f"Done! Compressed {len(results)} PDF(s) ({saved_pct:.1f}% smaller)."
        )
        messagebox.showinfo(
            "Compression Complete",
            f"Compressed {len(results)} PDF(s) into:\n{self._output_dir}\n\n"
            f"Original: {orig_total / 1024:.1f} KB → Compressed: {comp_total / 1024:.1f} KB ({saved_pct:.1f}% saved)",
        )


class MainWindow:
    """Main GUI window with modern card-grid dashboard and dedicated tool views."""

    def __init__(self) -> None:
        ctk.set_appearance_mode("Light")
        ctk.set_default_color_theme("blue")

        self.root = ctk.CTk(fg_color=BG_CANVAS)
        self.root.title(f"{APP_NAME} v{APP_VERSION}")
        self.root.geometry(WINDOW_SIZE)
        self.root.minsize(820, 560)

        icon_path = get_resource_path("assets/app.ico")
        if icon_path.is_file():
            try:
                self.root.iconbitmap(str(icon_path))
            except Exception:
                pass

        self._merger = PDFMerger()
        self._pdf_files: list[Path] = []
        self._pdf_page_counts: dict[Path, int] = {}
        self._pdf_output_file: Path = DEFAULT_OUTPUT_DIR / "merged.pdf"
        self._is_merging = False

        self._views: dict[str, ctk.CTkFrame] = {}
        self._filter_buttons: dict[str, ctk.CTkButton] = {}
        self._cards: list[tuple[str, ToolCard]] = []

        self._build_ui()
        self.show_view("home")

    def _build_ui(self) -> None:
        self._build_footer_credit()

        self._container = ctk.CTkFrame(self.root, fg_color=BG_CANVAS)
        self._container.pack(fill="both", expand=True)

        self._build_home_view()
        self._build_tool_view(
            key="ppt",
            title="PPT to PDF",
            subtitle="Convert PowerPoint presentations (.ppt, .pptx) into crisp PDF files.",
            badge_text="P",
            badge_color="#E85D3F",
            builder=lambda body: _OfficeConvertPanel(
                root=self.root,
                parent=body,
                converter=PPTConverter(),
                merger=self._merger,
                collector=collect_ppt_files,
                file_dialog_title="Select PowerPoint Files",
                file_types=[("PowerPoint Files", "*.ppt *.pptx")],
                empty_text="No PowerPoint files queued. Add .ppt or .pptx files to convert.",
                merged_filename="combined_presentations.pdf",
                accent_color="#E85D3F",
            ),
        )
        self._build_tool_view(
            key="word",
            title="Word to PDF",
            subtitle="Convert Word documents (.doc, .docx) into clean, ready-to-share PDFs.",
            badge_text="W",
            badge_color="#3B6FD8",
            builder=lambda body: _OfficeConvertPanel(
                root=self.root,
                parent=body,
                converter=WordConverter(),
                merger=self._merger,
                collector=collect_word_files,
                file_dialog_title="Select Word Documents",
                file_types=[("Word Documents", "*.doc *.docx")],
                empty_text="No Word documents queued. Add .doc or .docx files to convert.",
                merged_filename="combined_documents.pdf",
                accent_color="#3B6FD8",
            ),
        )
        self._build_tool_view(
            key="image",
            title="Image to PDF",
            subtitle="Convert PNG, JPG, WebP, BMP, and TIFF images into crisp PDF pages.",
            badge_text="I",
            badge_color="#65A30D",
            builder=lambda body: _OfficeConvertPanel(
                root=self.root,
                parent=body,
                converter=ImageConverter(),
                merger=self._merger,
                collector=collect_image_files,
                file_dialog_title="Select Image Files",
                file_types=[
                    ("Image Files", "*.png *.jpg *.jpeg *.bmp *.webp *.tif *.tiff")
                ],
                empty_text="No images queued. Add PNG, JPG, WebP, BMP, or TIFF files.",
                merged_filename="combined_images.pdf",
                accent_color="#65A30D",
            ),
        )
        self._build_tool_view(
            key="excel",
            title="Excel to PDF",
            subtitle="Convert Excel workbooks (.xls, .xlsx) into crisp, shareable PDFs.",
            badge_text="X",
            badge_color="#16A34A",
            builder=lambda body: _OfficeConvertPanel(
                root=self.root,
                parent=body,
                converter=ExcelConverter(),
                merger=self._merger,
                collector=collect_excel_files,
                file_dialog_title="Select Excel Workbooks",
                file_types=[("Excel Workbooks", "*.xls *.xlsx")],
                empty_text="No Excel workbooks queued. Add .xls or .xlsx files to convert.",
                merged_filename="combined_workbooks.pdf",
                accent_color="#16A34A",
            ),
        )
        self._build_tool_view(
            key="pdf_to_image",
            title="PDF to Images",
            subtitle="Export each PDF page as a high-quality PNG or JPG image.",
            badge_text="IMG",
            badge_color="#0EA5E9",
            builder=lambda body: _PDFToImagePanel(root=self.root, parent=body),
        )
        self._build_tool_view(
            key="compress_pdf",
            title="Compress PDF",
            subtitle="Shrink PDF file sizes by optimizing and downscaling embedded images.",
            badge_text="⇣",
            badge_color="#9333EA",
            builder=lambda body: _PDFCompressPanel(root=self.root, parent=body),
        )
        self._build_tool_view(
            key="merge",
            title="Merge PDF",
            subtitle="Combine PDFs in exact order (1st, then 2nd, etc.) without deleting any page.",
            badge_text="⇄",
            badge_color="#E85D3F",
            builder=self._build_merge_body,
        )

    def _build_footer_credit(self) -> None:
        """Render the bottom-left author credit and clickable GitHub link."""
        footer = ctk.CTkFrame(self.root, fg_color=BG_CANVAS, height=28)
        footer.pack(side="bottom", fill="x", padx=18, pady=(0, 8))

        credit_lbl = ctk.CTkLabel(
            footer,
            text=f"Built by {AUTHOR_NAME}  •",
            text_color=TEXT_MUTED,
            font=ctk.CTkFont(size=12),
        )
        credit_lbl.pack(side="left", padx=(0, 4))

        link_font = ctk.CTkFont(size=12, underline=True)
        github_lbl = ctk.CTkLabel(
            footer,
            text="GitHub",
            text_color="#2563EB",
            font=link_font,
            cursor="hand2",
        )
        github_lbl.pack(side="left")
        github_lbl.bind("<Button-1>", lambda _e: webbrowser.open(GITHUB_URL))

    def _build_home_view(self) -> None:
        home = ctk.CTkFrame(self._container, fg_color=BG_CANVAS)
        self._views["home"] = home

        inner = ctk.CTkFrame(home, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=32, pady=26)

        title = ctk.CTkLabel(
            inner,
            text=APP_NAME,
            text_color=TEXT_DARK,
            font=ctk.CTkFont(size=26, weight="bold"),
        )
        title.pack(anchor="center")

        subtitle = ctk.CTkLabel(
            inner,
            text="Every tool you need to convert and combine documents in one clean workspace",
            text_color=TEXT_MUTED,
            font=ctk.CTkFont(size=13),
        )
        subtitle.pack(anchor="center", pady=(4, 18))

        pills = ctk.CTkFrame(inner, fg_color="transparent")
        pills.pack(anchor="center", pady=(0, 22))

        for label in ("All Tools", "Convert to PDF", "Organize PDF"):
            btn = ctk.CTkButton(
                pills,
                text=label,
                height=32,
                corner_radius=16,
                border_width=1,
                border_color="#D1D5DB",
                fg_color="#FFFFFF",
                text_color=TEXT_DARK,
                hover_color="#F3F4F6",
                command=lambda cat=label: self._apply_filter(cat),
            )
            btn.pack(side="left", padx=6)
            self._filter_buttons[label] = btn

        self._grid_frame = ctk.CTkScrollableFrame(inner, fg_color="transparent")
        self._grid_frame.pack(fill="both", expand=True)
        for col in range(3):
            self._grid_frame.grid_columnconfigure(col, weight=1, uniform="cards")

        card_specs = [
            (
                "Convert to PDF",
                "PPT to PDF",
                "Turn your PowerPoint presentations (.ppt, .pptx) into crisp, shareable PDF documents.",
                "P",
                "#E85D3F",
                lambda: self.show_view("ppt"),
            ),
            (
                "Convert to PDF",
                "Word to PDF",
                "Easily convert DOC and DOCX documents into clean PDF files with accurate formatting.",
                "W",
                "#3B6FD8",
                lambda: self.show_view("word"),
            ),
            (
                "Convert to PDF",
                "Excel to PDF",
                "Convert Excel spreadsheets (.xls, .xlsx) into crisp, ready-to-share PDF documents.",
                "X",
                "#16A34A",
                lambda: self.show_view("excel"),
            ),
            (
                "Convert to PDF",
                "Image to PDF",
                "Convert PNG, JPG, WebP, and BMP images into PDF pages or one combined PDF.",
                "I",
                "#65A30D",
                lambda: self.show_view("image"),
            ),
            (
                "Organize PDF",
                "Merge PDF",
                "Combine PDFs in the exact order you want without deleting a single page.",
                "⇄",
                "#E85D3F",
                lambda: self.show_view("merge"),
            ),
            (
                "Organize PDF",
                "PDF to Images",
                "Export every page of your PDF documents into crisp PNG or JPG images.",
                "IMG",
                "#0EA5E9",
                lambda: self.show_view("pdf_to_image"),
            ),
            (
                "Organize PDF",
                "Compress PDF",
                "Reduce PDF file size by downscaling embedded images and optimizing streams.",
                "⇣",
                "#9333EA",
                lambda: self.show_view("compress_pdf"),
            ),
        ]

        for cat, card_title, desc, badge, color, handler in card_specs:
            card = ToolCard(
                self._grid_frame,
                title=card_title,
                description=desc,
                badge_text=badge,
                badge_color=color,
                on_click=handler,
            )
            self._cards.append((cat, card))

        self._apply_filter("All Tools")

    def _apply_filter(self, category: str) -> None:
        for name, btn in self._filter_buttons.items():
            if name == category:
                btn.configure(fg_color=TEXT_DARK, text_color="#FFFFFF", border_color=TEXT_DARK)
            else:
                btn.configure(fg_color="#FFFFFF", text_color=TEXT_DARK, border_color="#D1D5DB")

        for _, card in self._cards:
            card.grid_forget()

        visible = [
            card for cat, card in self._cards if category == "All Tools" or cat == category
        ]
        for idx, card in enumerate(visible):
            row, col = divmod(idx, 3)
            card.grid(row=row, column=col, padx=10, pady=10, sticky="nsew")

    def _build_tool_view(
        self,
        key: str,
        title: str,
        subtitle: str,
        badge_text: str,
        badge_color: str,
        builder: Callable[[ctk.CTkFrame], None],
    ) -> None:
        view = ctk.CTkFrame(self._container, fg_color=BG_CANVAS)
        self._views[key] = view

        outer = ctk.CTkFrame(view, fg_color="transparent")
        outer.pack(fill="both", expand=True, padx=28, pady=20)

        top_bar = ctk.CTkFrame(outer, fg_color="transparent")
        top_bar.pack(fill="x", pady=(0, 14))

        back_btn = ctk.CTkButton(
            top_bar,
            text="← All Tools",
            width=100,
            height=32,
            corner_radius=16,
            fg_color="#FFFFFF",
            text_color=TEXT_DARK,
            border_width=1,
            border_color="#D1D5DB",
            hover_color="#F3F4F6",
            command=lambda: self.show_view("home"),
        )
        back_btn.pack(side="left", padx=(0, 14))

        badge = ctk.CTkFrame(top_bar, width=34, height=34, corner_radius=8, fg_color=badge_color)
        badge.pack(side="left", padx=(0, 10))
        badge.pack_propagate(False)
        ctk.CTkLabel(
            badge,
            text=badge_text,
            text_color="#FFFFFF",
            font=ctk.CTkFont(size=15, weight="bold"),
        ).place(relx=0.5, rely=0.5, anchor="center")

        title_box = ctk.CTkFrame(top_bar, fg_color="transparent")
        title_box.pack(side="left", fill="x")
        ctk.CTkLabel(
            title_box,
            text=title,
            text_color=TEXT_DARK,
            font=ctk.CTkFont(size=20, weight="bold"),
        ).pack(anchor="w")
        ctk.CTkLabel(
            title_box,
            text=subtitle,
            text_color=TEXT_MUTED,
            font=ctk.CTkFont(size=12),
        ).pack(anchor="w")

        card = ctk.CTkFrame(
            outer,
            fg_color="#FFFFFF",
            corner_radius=14,
            border_width=1,
            border_color="#E2E8F0",
        )
        card.pack(fill="both", expand=True)

        body = ctk.CTkFrame(card, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=20, pady=18)
        builder(body)

    def show_view(self, key: str) -> None:
        """Switch the active view between 'home' and a specific tool."""
        for view in self._views.values():
            view.pack_forget()
        self._views[key].pack(fill="both", expand=True)

    def _build_merge_body(self, parent: ctk.CTkFrame) -> None:
        toolbar = ctk.CTkFrame(parent, fg_color="transparent")
        toolbar.pack(fill="x", pady=(4, 10))

        self._pdf_add_files_btn = ctk.CTkButton(
            toolbar,
            text="Add PDFs",
            width=115,
            height=34,
            corner_radius=8,
            fg_color=ACCENT_PRIMARY,
            hover_color=ACCENT_HOVER,
            command=self._on_add_pdf_files,
        )
        self._pdf_add_files_btn.pack(side="left", padx=(0, 8))

        self._pdf_add_folder_btn = ctk.CTkButton(
            toolbar,
            text="Add Folder",
            width=115,
            height=34,
            corner_radius=8,
            fg_color="#F3F4F6",
            text_color=TEXT_DARK,
            hover_color="#E5E7EB",
            command=self._on_add_pdf_folder,
        )
        self._pdf_add_folder_btn.pack(side="left", padx=(0, 8))

        self._pdf_clear_btn = ctk.CTkButton(
            toolbar,
            text="Clear List",
            width=100,
            height=34,
            corner_radius=8,
            fg_color="#F3F4F6",
            text_color=TEXT_MUTED,
            hover_color="#FEE2E2",
            command=self._on_clear_pdf,
        )
        self._pdf_clear_btn.pack(side="right")

        self._pdf_list = FileListFrame(
            parent,
            on_remove=self._on_remove_pdf,
            on_move_up=lambda idx: self._move_pdf(idx, -1),
            on_move_down=lambda idx: self._move_pdf(idx, 1),
            empty_text="Add 2 or more PDFs. Pages from #2 are appended after #1's last page, etc.",
            height=210,
        )
        self._pdf_list.pack(fill="both", expand=True, pady=(0, 12))

        output_row = ctk.CTkFrame(parent, fg_color="transparent")
        output_row.pack(fill="x", pady=(0, 10))

        ctk.CTkLabel(
            output_row, text="Merged PDF:", text_color=TEXT_DARK
        ).pack(side="left", padx=(0, 8))
        self._pdf_output_entry = ctk.CTkEntry(
            output_row,
            fg_color="#F8FAFC",
            border_color="#E2E8F0",
            text_color=TEXT_DARK,
        )
        self._pdf_output_entry.insert(0, str(self._pdf_output_file))
        self._pdf_output_entry.configure(state="readonly")
        self._pdf_output_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self._pdf_save_as_btn = ctk.CTkButton(
            output_row,
            text="Save As",
            width=90,
            fg_color="#F3F4F6",
            text_color=TEXT_DARK,
            hover_color="#E5E7EB",
            command=self._on_select_pdf_output,
        )
        self._pdf_save_as_btn.pack(side="left")

        self._pdf_progress = ctk.CTkProgressBar(parent, progress_color=ACCENT_PRIMARY)
        self._pdf_progress.set(0)
        self._pdf_progress.pack(fill="x", pady=(0, 8))

        footer = ctk.CTkFrame(parent, fg_color="transparent")
        footer.pack(fill="x")

        self._pdf_status_label = ctk.CTkLabel(
            footer,
            text="Ready — all pages are preserved in exact order",
            text_color=TEXT_MUTED,
        )
        self._pdf_status_label.pack(side="left")

        self._pdf_merge_btn = ctk.CTkButton(
            footer,
            text="Merge PDFs",
            width=165,
            height=40,
            corner_radius=10,
            fg_color=ACCENT_PRIMARY,
            hover_color=ACCENT_HOVER,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._on_merge_pdfs,
        )
        self._pdf_merge_btn.pack(side="right")

    def _move_pdf(self, index: int, delta: int) -> None:
        target = index + delta
        if 0 <= target < len(self._pdf_files):
            self._pdf_files[index], self._pdf_files[target] = (
                self._pdf_files[target],
                self._pdf_files[index],
            )
            self._refresh_pdf_list()

    def _on_add_pdf_files(self) -> None:
        selected = filedialog.askopenfilenames(
            title="Select PDF Files to Merge",
            filetypes=[("PDF Files", "*.pdf")],
        )
        if selected:
            self._add_pdfs([Path(p) for p in selected])

    def _on_add_pdf_folder(self) -> None:
        folder = filedialog.askdirectory(title="Select Folder Containing PDFs")
        if folder:
            self._add_pdfs([Path(folder)])

    def _add_pdfs(self, paths: list[Path]) -> None:
        self._pdf_files = collect_pdf_files(self._pdf_files + paths)
        for pdf in self._pdf_files:
            if pdf not in self._pdf_page_counts:
                try:
                    self._pdf_page_counts[pdf] = self._merger.get_page_count(pdf)
                except Exception:
                    self._pdf_page_counts[pdf] = 0
        self._refresh_pdf_list()

    def _on_remove_pdf(self, file_path: Path) -> None:
        if self._is_merging:
            return
        self._pdf_files = [f for f in self._pdf_files if f != file_path]
        self._refresh_pdf_list()

    def _on_clear_pdf(self) -> None:
        if self._is_merging:
            return
        self._pdf_files.clear()
        self._pdf_page_counts.clear()
        self._pdf_progress.set(0)
        self._refresh_pdf_list()

    def _refresh_pdf_list(self) -> None:
        self._pdf_list.set_files(
            self._pdf_files,
            detail_provider=lambda p: f"{self._pdf_page_counts.get(p, 0)} page(s)",
        )
        if self._pdf_files:
            total_pages = sum(self._pdf_page_counts.get(p, 0) for p in self._pdf_files)
            self._pdf_status_label.configure(
                text=f"{len(self._pdf_files)} PDF(s) queued • {total_pages} total pages"
            )
        else:
            self._pdf_status_label.configure(
                text="Ready — all pages are preserved in exact order"
            )

    def _on_select_pdf_output(self) -> None:
        chosen = filedialog.asksaveasfilename(
            title="Save Merged PDF As",
            defaultextension=".pdf",
            initialfile="merged.pdf",
            filetypes=[("PDF Files", "*.pdf")],
        )
        if not chosen:
            return
        self._pdf_output_file = Path(chosen)
        self._pdf_output_entry.configure(state="normal")
        self._pdf_output_entry.delete(0, "end")
        self._pdf_output_entry.insert(0, str(self._pdf_output_file))
        self._pdf_output_entry.configure(state="readonly")

    def _set_pdf_controls(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        for btn in (
            self._pdf_add_files_btn,
            self._pdf_add_folder_btn,
            self._pdf_clear_btn,
            self._pdf_save_as_btn,
            self._pdf_merge_btn,
        ):
            btn.configure(state=state)

    def _on_merge_pdfs(self) -> None:
        if self._is_merging:
            return
        if len(self._pdf_files) < 2:
            messagebox.showwarning(
                "Need More PDFs", "Please add at least 2 PDF files to merge."
            )
            return

        output_path = (
            self._pdf_output_file
            if self._pdf_output_file is not None
            else self._pdf_files[0].parent / "merged.pdf"
        )

        self._is_merging = True
        self._set_pdf_controls(False)
        self._pdf_progress.set(0)
        self._pdf_status_label.configure(text="Merging PDFs...")

        snapshot = list(self._pdf_files)
        threading.Thread(
            target=self._run_pdf_merge,
            args=(snapshot, output_path),
            daemon=True,
        ).start()

    def _run_pdf_merge(self, files: list[Path], output_path: Path) -> None:
        def on_progress(done: int, total: int, current_file: Path) -> None:
            self.root.after(0, self._handle_pdf_progress, done, total, current_file)

        try:
            result = self._merger.merge(files, output_path, on_progress=on_progress)
            self.root.after(0, self._handle_pdf_complete, result, None)
        except Exception as exc:
            self.root.after(0, self._handle_pdf_complete, None, str(exc))

    def _handle_pdf_progress(self, done: int, total: int, current_file: Path) -> None:
        self._pdf_progress.set(done / total if total else 1)
        self._pdf_status_label.configure(
            text=f"[{done}/{total}] Appending {current_file.name}..."
        )

    def _handle_pdf_complete(
        self, result: MergeResult | None, error: str | None
    ) -> None:
        self._is_merging = False
        self._set_pdf_controls(True)

        if error or result is None:
            self._pdf_status_label.configure(text="Merge failed")
            messagebox.showerror("Merge Failed", error or "Unknown error")
            return

        self._pdf_status_label.configure(
            text=f"Merged {result.file_count} PDFs ({result.total_pages} pages)!"
        )
        messagebox.showinfo(
            "Merge Complete",
            f"Successfully merged {result.file_count} PDFs with all {result.total_pages} pages into:\n{result.output_path}",
        )

    def run(self) -> None:
        """Start the UI event loop."""
        self.root.mainloop()
