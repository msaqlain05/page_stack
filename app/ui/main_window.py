"""Main application window with PPT-to-PDF, Word-to-PDF, and PDF Merger tabs."""

from pathlib import Path
import threading
from tkinter import filedialog, messagebox
from typing import Callable
import customtkinter as ctk

from app.config import APP_NAME, APP_VERSION, WINDOW_SIZE
from app.core.converter import ConversionResult, PPTConverter, WordConverter
from app.core.pdf_merger import MergeResult, PDFMerger
from app.core.validator import (
    collect_pdf_files,
    collect_ppt_files,
    collect_word_files,
)
from app.ui.components import FileListFrame


class _OfficeConvertPanel:
    """Reusable tab panel for batch converting office files (PPT or Word) to PDF."""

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
    ) -> None:
        self._root = root
        self._converter = converter
        self._merger = merger
        self._collector = collector
        self._file_dialog_title = file_dialog_title
        self._file_types = file_types
        self._merged_filename = merged_filename

        self._files: list[Path] = []
        self._output_dir: Path | None = None
        self._is_converting = False

        self._build(parent, empty_text)

    def _build(self, parent: ctk.CTkFrame, empty_text: str) -> None:
        toolbar = ctk.CTkFrame(parent, fg_color="transparent")
        toolbar.pack(fill="x", pady=(4, 8))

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
            parent,
            on_remove=self._on_remove,
            on_move_up=lambda idx: self._move_item(idx, -1),
            on_move_down=lambda idx: self._move_item(idx, 1),
            empty_text=empty_text,
            height=180,
        )
        self._file_list.pack(fill="both", expand=True, pady=(0, 10))

        output_row = ctk.CTkFrame(parent, fg_color="transparent")
        output_row.pack(fill="x", pady=(0, 8))

        ctk.CTkLabel(output_row, text="Output Folder:").pack(side="left", padx=(0, 8))
        self._output_entry = ctk.CTkEntry(
            output_row, placeholder_text="Same folder as source file (default)"
        )
        self._output_entry.configure(state="readonly")
        self._output_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self._browse_btn = ctk.CTkButton(
            output_row, text="Browse", width=90, command=self._on_select_output_dir
        )
        self._browse_btn.pack(side="left")

        option_row = ctk.CTkFrame(parent, fg_color="transparent")
        option_row.pack(fill="x", pady=(0, 10))

        self._merge_var = ctk.BooleanVar(value=False)
        self._merge_chk = ctk.CTkCheckBox(
            option_row,
            text="Also merge all converted PDFs into one PDF (in order)",
            variable=self._merge_var,
        )
        self._merge_chk.pack(side="left")

        self._progress = ctk.CTkProgressBar(parent)
        self._progress.set(0)
        self._progress.pack(fill="x", pady=(0, 6))

        footer = ctk.CTkFrame(parent, fg_color="transparent")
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


class MainWindow:
    """Main GUI window for PPT, Word & PDF Studio."""

    def __init__(self) -> None:
        ctk.set_appearance_mode("System")
        ctk.set_default_color_theme("blue")

        self.root = ctk.CTk()
        self.root.title(f"{APP_NAME} v{APP_VERSION}")
        self.root.geometry(WINDOW_SIZE)
        self.root.minsize(720, 540)

        self._merger = PDFMerger()
        self._pdf_files: list[Path] = []
        self._pdf_page_counts: dict[Path, int] = {}
        self._pdf_output_file: Path | None = None
        self._is_merging = False

        self._build_ui()

    def _build_ui(self) -> None:
        """Construct the tabbed UI layout."""
        container = ctk.CTkFrame(self.root, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=18, pady=14)

        header = ctk.CTkLabel(
            container,
            text=APP_NAME,
            font=ctk.CTkFont(size=22, weight="bold"),
        )
        header.pack(anchor="w")

        subtitle = ctk.CTkLabel(
            container,
            text="Convert PowerPoint & Word documents to PDF, or merge multiple PDFs without losing a single page.",
            text_color=("gray45", "gray65"),
        )
        subtitle.pack(anchor="w", pady=(2, 10))

        self._tabs = ctk.CTkTabview(container)
        self._tabs.pack(fill="both", expand=True)

        ppt_tab = self._tabs.add("PPT to PDF")
        word_tab = self._tabs.add("Word to PDF")
        merge_tab = self._tabs.add("Merge PDFs")

        self._ppt_panel = _OfficeConvertPanel(
            root=self.root,
            parent=ppt_tab,
            converter=PPTConverter(),
            merger=self._merger,
            collector=collect_ppt_files,
            file_dialog_title="Select PowerPoint Files",
            file_types=[("PowerPoint Files", "*.ppt *.pptx")],
            empty_text="No PowerPoint files queued. Add .ppt or .pptx files to convert.",
            merged_filename="combined_presentations.pdf",
        )

        self._word_panel = _OfficeConvertPanel(
            root=self.root,
            parent=word_tab,
            converter=WordConverter(),
            merger=self._merger,
            collector=collect_word_files,
            file_dialog_title="Select Word Documents",
            file_types=[("Word Documents", "*.doc *.docx")],
            empty_text="No Word documents queued. Add .doc or .docx files to convert.",
            merged_filename="combined_documents.pdf",
        )

        self._build_merge_tab(merge_tab)

    def _build_merge_tab(self, parent: ctk.CTkFrame) -> None:
        toolbar = ctk.CTkFrame(parent, fg_color="transparent")
        toolbar.pack(fill="x", pady=(4, 8))

        self._pdf_add_files_btn = ctk.CTkButton(
            toolbar, text="Add PDFs", width=110, command=self._on_add_pdf_files
        )
        self._pdf_add_files_btn.pack(side="left", padx=(0, 8))

        self._pdf_add_folder_btn = ctk.CTkButton(
            toolbar, text="Add Folder", width=110, command=self._on_add_pdf_folder
        )
        self._pdf_add_folder_btn.pack(side="left", padx=(0, 8))

        self._pdf_clear_btn = ctk.CTkButton(
            toolbar,
            text="Clear List",
            width=100,
            fg_color=("gray75", "gray30"),
            command=self._on_clear_pdf,
        )
        self._pdf_clear_btn.pack(side="right")

        self._pdf_list = FileListFrame(
            parent,
            on_remove=self._on_remove_pdf,
            on_move_up=lambda idx: self._move_pdf(idx, -1),
            on_move_down=lambda idx: self._move_pdf(idx, 1),
            empty_text="Add 2 or more PDFs. Pages from #2 are appended after #1's last page, etc.",
            height=180,
        )
        self._pdf_list.pack(fill="both", expand=True, pady=(0, 10))

        output_row = ctk.CTkFrame(parent, fg_color="transparent")
        output_row.pack(fill="x", pady=(0, 8))

        ctk.CTkLabel(output_row, text="Merged PDF:").pack(side="left", padx=(0, 8))
        self._pdf_output_entry = ctk.CTkEntry(
            output_row,
            placeholder_text="merged.pdf in first PDF's folder (default)",
        )
        self._pdf_output_entry.configure(state="readonly")
        self._pdf_output_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self._pdf_save_as_btn = ctk.CTkButton(
            output_row, text="Save As", width=90, command=self._on_select_pdf_output
        )
        self._pdf_save_as_btn.pack(side="left")

        self._pdf_progress = ctk.CTkProgressBar(parent)
        self._pdf_progress.set(0)
        self._pdf_progress.pack(fill="x", pady=(0, 6))

        footer = ctk.CTkFrame(parent, fg_color="transparent")
        footer.pack(fill="x")

        self._pdf_status_label = ctk.CTkLabel(
            footer,
            text="Ready — all pages are preserved in exact order",
            text_color=("gray45", "gray65"),
        )
        self._pdf_status_label.pack(side="left")

        self._pdf_merge_btn = ctk.CTkButton(
            footer,
            text="Merge PDFs",
            width=150,
            height=36,
            font=ctk.CTkFont(weight="bold"),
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
            self._root.after(0, self._handle_pdf_progress, done, total, current_file)

        try:
            result = self._merger.merge(files, output_path, on_progress=on_progress)
            self._root.after(0, self._handle_pdf_complete, result, None)
        except Exception as exc:
            self._root.after(0, self._handle_pdf_complete, None, str(exc))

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
