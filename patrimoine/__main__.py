"""Lancement de Patrimoine sous Linux."""

import errno
import hashlib
import os
import socket
import sqlite3
import sys

from PyQt5.QtCore import QLibraryInfo, QLocale, QSocketNotifier, Qt, QTranslator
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


def claim_window(channel, path):
    """Un seul lancement par base. Linux libère cette adresse locale dès la fermeture."""
    digest = hashlib.sha256(os.fsencode(path.resolve())).hexdigest()
    address = f"\0patrimoine-{os.getuid()}-{digest}"
    channel.setblocking(False)
    try:
        channel.bind(address)
    except OSError as exc:
        if exc.errno != errno.EADDRINUSE:
            raise
        try:
            channel.sendto(b"show", address)
        except BlockingIOError:
            pass  # Une demande d’activation attend déjà dans la file.
        return False
    return True


def main():
    os.umask(0o077)
    app = application(sys.argv)
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as channel:
        try:
            path = data_path()
            if not claim_window(channel, path):
                return 0
            window = MainWindow(Ledger(path))
        except (OSError, sqlite3.Error, ValueError) as exc:
            QMessageBox.critical(
                None, "Patrimoine", f"Impossible d’ouvrir la base locale.\n{data_path()}\n{exc}"
            )
            return 1

        def activate():
            if channel.recv(16) != b"show":
                return
            window.setWindowState(window.windowState() & ~Qt.WindowMinimized)
            target = app.activeModalWidget() or window
            target.raise_()
            target.activateWindow()

        notifier = QSocketNotifier(channel.fileno(), QSocketNotifier.Read, window)
        notifier.activated.connect(activate)
        window.show()
        return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
