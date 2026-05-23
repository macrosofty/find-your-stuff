"""QApplication bootstrap. Kept separate from the window so the import in
`cli.py` can fail gracefully when PySide6 isn't installed."""

from __future__ import annotations

import signal
import sys


def run(argv: list[str] | None = None) -> int:
    from PySide6.QtWidgets import QApplication

    from .main_window import MainWindow

    # Ctrl-C from a terminal should close the window, not be swallowed by Qt.
    signal.signal(signal.SIGINT, signal.SIG_DFL)

    app = QApplication.instance() or QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName("find-your-stuff")
    app.setApplicationDisplayName("Find Your Stuff")

    window = MainWindow()
    window.show()
    return app.exec()
