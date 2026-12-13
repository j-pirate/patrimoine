"""Lancement de Patrimoine sous Linux."""

import os
import sqlite3
import sys

from PyQt5.QtCore import QLibraryInfo, QLocale, Qt, QTranslator
from PyQt5.QtGui import QFont, QFontDatabase
from PyQt5.QtWidgets import QApplication, QMessageBox

from . import __version__
from .ledger import Ledger, data_path
from .widgets import STYLE
from .window import MainWindow


def application(args):
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps)
    QLocale.setDefault(QLocale(QLocale.French, QLocale.France))
    app = QApplication(args)
    app.setApplicationName("Patrimoine")
    app.setApplicationVersion(__version__)
    app.setDesktopFileName("patrimoine")
    app.setStyle("Fusion")
    app.fr = QTranslator(app)
    if app.fr.load("qtbase_fr", QLibraryInfo.location(QLibraryInfo.TranslationsPath)):
        app.installTranslator(app.fr)
    available = QFontDatabase().families()
    for family in ("Open Sans", "Noto Sans", "Ubuntu", "DejaVu Sans"):
        if family in available:
            app.setFont(QFont(family))
            break
    app.setStyleSheet(STYLE)
    return app


def main():
    os.umask(0o077)
    app = application(sys.argv)
    try:
        window = MainWindow(Ledger(data_path()))
    except (OSError, sqlite3.Error, ValueError) as exc:
        QMessageBox.critical(
            None, "Patrimoine", f"Impossible d’ouvrir la base locale.\n{data_path()}\n{exc}"
        )
        return 1
    window.show()
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
