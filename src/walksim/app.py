"""Punto de entrada de WalkSim Mobility."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QLocale
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from walksim import __version__
from walksim.ui.main_window import MainWindow


def main() -> int:
    bundled = sys.platform == "win32" and getattr(sys, "frozen", False)
    if bundled:
        from ctypes import windll

        windll.shell32.SetCurrentProcessExplicitAppUserModelID("VanLinux.WalkSimMobility")
    app = QApplication(sys.argv)
    app.setApplicationName("WalkSim Mobility")
    app.setApplicationDisplayName("WalkSim Mobility")
    app.setApplicationVersion(__version__)
    app.setOrganizationName("VanLinux")
    app.setStyle("Fusion")
    if bundled:
        app.setWindowIcon(QIcon(str(Path(sys.executable).with_suffix(".ico"))))
    QLocale.setDefault(QLocale(QLocale.Language.Spanish, QLocale.Country.Mexico))

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
