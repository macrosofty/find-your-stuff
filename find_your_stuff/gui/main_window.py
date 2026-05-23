"""The single window: pick a source, watch it scan, see what turned up.

Three pages in a stack — Pick, Looking, Found. The scan runs on a worker
thread so the window never freezes, and can be cancelled. Copying is the next
build; the button's here but honestly disabled until then.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..engine import (
    Bookmark,
    CopyReport,
    ScanResult,
    bookmarks_summary_sentence,
    collect_bookmarks,
    export_html,
    human_bytes,
    list_sources,
    plan_copy,
    report_sentence,
    run_copy,
    scan,
    summary_sentence,
)
from ..engine import kio
from ..engine.copy import CopyPair
from ..engine.sources import Source, source_for_path


class _ScanWorker(QThread):
    """Runs one scan off the UI thread, reporting progress and the result."""

    progressed = Signal(int)
    done = Signal(object)  # (ScanResult, list[Bookmark])

    def __init__(self, source: Path) -> None:
        super().__init__()
        self._source = source
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        result = scan(
            self._source,
            progress=lambda n, _d: self.progressed.emit(n),
            should_cancel=lambda: self._cancelled,
        )
        # Bookmarks live under AppData (skipped by the scan), so probe separately.
        bookmarks = collect_bookmarks(self._source) if result.completed else []
        self.done.emit((result, bookmarks))


class _CopyWorker(QThread):
    """Runs one copy off the UI thread, reporting files copied and the result."""

    progressed = Signal(int)
    done = Signal(object)  # CopyReport

    def __init__(self, pairs: list[CopyPair]) -> None:
        super().__init__()
        self._pairs = pairs
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        report = run_copy(
            self._pairs,
            progress=lambda files, _bytes, _name: self.progressed.emit(files),
            should_cancel=lambda: self._cancelled,
        )
        self.done.emit(report)


def _title(text: str) -> QLabel:
    label = QLabel(text)
    font = label.font()
    font.setPointSize(font.pointSize() + 6)
    font.setBold(True)
    label.setFont(font)
    return label


def _body(text: str) -> QLabel:
    label = QLabel(text)
    label.setWordWrap(True)
    label.setTextFormat(Qt.PlainText)
    return label


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Find Your Stuff")
        self.resize(580, 500)

        self._worker: _ScanWorker | None = None
        self._copy_worker: _CopyWorker | None = None
        self._chosen: Source | None = None
        self._result: ScanResult | None = None
        self._bookmarks: list[Bookmark] = []

        self._stack = QStackedWidget()
        self.setCentralWidget(self._stack)
        self._stack.addWidget(self._build_pick_page())      # 0
        self._stack.addWidget(self._build_looking_page())   # 1
        self._stack.addWidget(self._build_found_page())     # 2
        self._stack.addWidget(self._build_copying_page())   # 3
        self._stack.addWidget(self._build_done_page())      # 4

        self._refresh_sources()

    # ---- page 0: pick a source --------------------------------------------
    def _build_pick_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 28, 28, 28)
        layout.setSpacing(14)

        layout.addWidget(_title("Find your stuff"))
        layout.addWidget(
            _body(
                "Plug in the drive from your old machine and I'll go looking for "
                "your documents, photos, music and downloads. I only read the "
                "drive — nothing gets changed over there."
            )
        )

        self._source_combo = QComboBox()
        self._source_combo.currentIndexChanged.connect(self._on_source_changed)
        layout.addWidget(self._source_combo)

        row = QHBoxLayout()
        refresh = QPushButton("Look again")
        refresh.clicked.connect(self._refresh_sources)
        browse = QPushButton("Browse a folder…")
        browse.clicked.connect(self._browse)
        row.addWidget(refresh)
        row.addWidget(browse)
        row.addStretch(1)
        layout.addLayout(row)

        self._empty_note = _body("")
        self._empty_note.setEnabled(False)
        layout.addWidget(self._empty_note)

        layout.addStretch(1)

        self._find_btn = QPushButton("Find my stuff")
        self._find_btn.setDefault(True)
        self._find_btn.clicked.connect(self._start_scan)
        layout.addWidget(self._find_btn)
        return page

    # ---- page 1: looking ---------------------------------------------------
    def _build_looking_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 28, 28, 28)
        layout.setSpacing(14)

        layout.addStretch(1)
        layout.addWidget(_title("Having a look…"))
        self._looking_count = _body("Just getting started.")
        layout.addWidget(self._looking_count)

        bar = QProgressBar()
        bar.setRange(0, 0)  # indeterminate — we don't know the total up front
        layout.addWidget(bar)
        layout.addStretch(1)

        stop = QPushButton("Stop")
        stop.clicked.connect(self._cancel_scan)
        layout.addWidget(stop, alignment=Qt.AlignLeft)
        return page

    # ---- page 2: found -----------------------------------------------------
    def _build_found_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 28, 28, 28)
        layout.setSpacing(12)

        self._summary = _title("")
        self._summary.setWordWrap(True)
        layout.addWidget(self._summary)

        self._breakdown = QVBoxLayout()
        self._breakdown.setSpacing(4)
        holder = QWidget()
        holder.setLayout(self._breakdown)
        layout.addWidget(holder)

        layout.addStretch(1)

        row = QHBoxLayout()
        back = QPushButton("Look somewhere else")
        back.clicked.connect(lambda: self._stack.setCurrentIndex(0))
        self._copy_btn = QPushButton("Copy these to my home folder")
        self._copy_btn.setEnabled(False)
        self._copy_btn.clicked.connect(self._start_copy)
        row.addWidget(back)
        row.addStretch(1)
        row.addWidget(self._copy_btn)
        layout.addLayout(row)
        return page

    # ---- page 3: copying ---------------------------------------------------
    def _build_copying_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 28, 28, 28)
        layout.setSpacing(14)

        layout.addStretch(1)
        layout.addWidget(_title("Copying it over…"))
        self._copying_count = _body("Getting going.")
        layout.addWidget(self._copying_count)

        bar = QProgressBar()
        bar.setRange(0, 0)
        layout.addWidget(bar)
        layout.addStretch(1)

        stop = QPushButton("Stop")
        stop.clicked.connect(self._cancel_copy)
        layout.addWidget(stop, alignment=Qt.AlignLeft)
        return page

    # ---- page 4: done ------------------------------------------------------
    def _build_done_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 28, 28, 28)
        layout.setSpacing(14)

        layout.addStretch(1)
        layout.addWidget(_title("All done."))
        self._done_report = _body("")
        layout.addWidget(self._done_report)
        layout.addStretch(1)

        row = QHBoxLayout()
        again = QPushButton("Find more stuff")
        again.clicked.connect(lambda: self._stack.setCurrentIndex(0))
        self._open_btn = QPushButton("Open my home folder")
        self._open_btn.clicked.connect(lambda: kio.open_folder(Path.home()))
        row.addWidget(again)
        row.addStretch(1)
        row.addWidget(self._open_btn)
        layout.addLayout(row)
        return page

    # ---- source list -------------------------------------------------------
    def _refresh_sources(self) -> None:
        self._source_combo.blockSignals(True)
        self._source_combo.clear()
        self._sources = list_sources()
        for s in self._sources:
            size = f" — {human_bytes(s.total_bytes)}" if s.total_bytes else ""
            self._source_combo.addItem(f"{s.display_name}  ({s.mount_point}){size}")
        self._source_combo.blockSignals(False)

        if self._sources:
            self._empty_note.setText("")
            self._source_combo.setCurrentIndex(0)
            self._on_source_changed(0)
        else:
            self._empty_note.setText(
                "Nothing plugged in that I can see. Plug a drive in and tap "
                "“Look again”, or browse to a folder."
            )
            self._chosen = None
            self._find_btn.setEnabled(False)

    def _on_source_changed(self, index: int) -> None:
        if 0 <= index < len(self._sources):
            self._chosen = self._sources[index]
            self._find_btn.setEnabled(True)

    def _browse(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Pick a folder to look in")
        if not chosen:
            return
        src = source_for_path(chosen)
        self._sources.insert(0, src)
        self._source_combo.blockSignals(True)
        self._source_combo.insertItem(0, f"{src.display_name}  ({src.mount_point})")
        self._source_combo.setCurrentIndex(0)
        self._source_combo.blockSignals(False)
        self._on_source_changed(0)

    # ---- scanning ----------------------------------------------------------
    def _start_scan(self) -> None:
        if self._chosen is None:
            return
        self._looking_count.setText("Just getting started.")
        self._stack.setCurrentIndex(1)
        self._worker = _ScanWorker(self._chosen.mount_point)
        self._worker.progressed.connect(self._on_progress)
        self._worker.done.connect(self._on_done)
        self._worker.start()

    def _on_progress(self, files_seen: int) -> None:
        self._looking_count.setText(f"…{files_seen:,} files so far")

    def _cancel_scan(self) -> None:
        if self._worker is not None:
            self._worker.cancel()

    def _on_done(self, payload: object) -> None:
        result, bookmarks = payload  # type: ignore[misc]
        if not result.completed:
            self._stack.setCurrentIndex(0)
            return
        self._bookmarks = bookmarks
        self._show_result(result)
        self._stack.setCurrentIndex(2)

    # ---- copying -----------------------------------------------------------
    def _start_copy(self) -> None:
        if self._result is None:
            return
        pairs = plan_copy(self._result.known_folders)
        if not pairs and not self._bookmarks:
            return
        self._copying_count.setText("Getting going.")
        self._stack.setCurrentIndex(3)
        self._copy_worker = _CopyWorker(pairs)
        self._copy_worker.progressed.connect(self._on_copy_progress)
        self._copy_worker.done.connect(self._on_copy_done)
        self._copy_worker.start()

    def _on_copy_progress(self, files_done: int) -> None:
        noun = "file" if files_done == 1 else "files"
        self._copying_count.setText(f"…{files_done:,} {noun} copied")

    def _cancel_copy(self) -> None:
        if self._copy_worker is not None:
            self._copy_worker.cancel()

    def _on_copy_done(self, report: CopyReport) -> None:
        text = report_sentence(report)
        if self._bookmarks:
            dest = Path.home() / "Bookmarks-from-old-drive.html"
            try:
                n = export_html(self._bookmarks, dest)
                word = "bookmark" if n == 1 else "bookmarks"
                text += f" Saved {n:,} {word} to {dest.name} in your home folder."
            except OSError:
                pass
        self._done_report.setText(text)
        self._stack.setCurrentIndex(4)

    # ---- results -----------------------------------------------------------
    def _show_result(self, result: ScanResult) -> None:
        self._result = result
        self._summary.setText(summary_sentence(result))
        self._copy_btn.setEnabled(bool(result.known_folders or self._bookmarks))

        while self._breakdown.count():
            item = self._breakdown.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for cat in result.categories.values():
            if not cat.count:
                continue
            line = QLabel(f"{cat.label}: {cat.count:,}  ({human_bytes(cat.total_bytes)})")
            self._breakdown.addWidget(line)

        if result.known_folders:
            self._breakdown.addWidget(self._rule())
            self._breakdown.addWidget(QLabel("Folders I'd copy over:"))
            for kf in result.known_folders:
                noun = "file" if kf.file_count == 1 else "files"
                self._breakdown.addWidget(QLabel(f"  {kf.kind} — {kf.file_count:,} {noun}"))

        if self._bookmarks:
            self._breakdown.addWidget(self._rule())
            self._breakdown.addWidget(QLabel(bookmarks_summary_sentence(self._bookmarks)))

    @staticmethod
    def _rule() -> QFrame:
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setFrameShadow(QFrame.Sunken)
        return sep
