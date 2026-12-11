"""Descripción y contacto del autor, sin envíos automáticos de información."""

import queue
import sys
import threading
import time

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from walksim import __version__
from walksim.updates import TIMEOUT, UpdateResult, check_updates

CONTACT_EMAIL = "prof.benitezgh@gmail.com"


def contact_url():
    return QUrl(
        "mailto:"
        + CONTACT_EMAIL
        + "?subject=Sugerencias%20o%20problemas%20con%20WalkSim%20Mobility"
    )


class ContactDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Contacto")
        layout = QVBoxLayout(self)
        text = QLabel("Héctor Alonso Benítez García\nSugerencias o problemas con WalkSim Mobility:")
        text.setWordWrap(True)
        layout.addWidget(text)
        email = QLabel(CONTACT_EMAIL)
        email.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(email)
        write = QPushButton("Escribir sugerencia…")
        write.clicked.connect(lambda: QDesktopServices.openUrl(contact_url()))
        layout.addWidget(write)
        copy = QPushButton("Copiar correo")
        copy.clicked.connect(lambda: QApplication.clipboard().setText(CONTACT_EMAIL))
        layout.addWidget(copy)
        note = QLabel("Se abrirá su aplicación de correo. Revise el mensaje antes de enviarlo.")
        note.setWordWrap(True)
        layout.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.button(QDialogButtonBox.StandardButton.Close).setText("Cerrar")
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class AboutDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Acerca de WalkSim Mobility")
        self.resize(520, 360)
        layout = QVBoxLayout(self)
        description = QLabel(
            f"WalkSim Mobility {__version__}\n\n"
            "Herramienta de análisis y microsimulación de movilidad peatonal y ciclista. "
            "Permite estudiar corredores, terminales, accesos, colas, plazas, senderos compartidos "
            "y cruces semaforizados, y comparar alternativas.\n\n"
            "Autor: Héctor Alonso Benítez García\n"
            "Software libre · GPL-3.0-only\nCopyright © 2026 Héctor Alonso Benítez García"
        )
        description.setWordWrap(True)
        layout.addWidget(description)
        contact = QPushButton("Contacto")
        contact.clicked.connect(self._contact)
        layout.addWidget(contact)
        if sys.platform == "win32":
            self.update_status = QLabel()
            self.update_status.setWordWrap(True)
            self.update_status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self.update_button = QPushButton("Buscar actualizaciones")
            self.update_button.clicked.connect(self._check)
            self.download_button = QPushButton("Ir a la descarga")
            self.download_button.hide()
            self.download_button.clicked.connect(self._open_release)
            layout.addWidget(self.update_button)
            layout.addWidget(self.update_status)
            layout.addWidget(self.download_button)
            self._update_timer = QTimer(self)
            self._update_timer.setInterval(100)
            self._update_timer.timeout.connect(self._poll)
            self._update_queue = queue.SimpleQueue()
            self._release = None
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.button(QDialogButtonBox.StandardButton.Close).setText("Cerrar")
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _contact(self):
        dialog = ContactDialog(self)
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def _check(self):
        self._release = None
        self.download_button.hide()
        self.update_button.setEnabled(False)
        self.update_status.setText("Consultando GitHub Releases…")
        self._update_queue = queue.SimpleQueue()
        self._deadline = time.monotonic() + TIMEOUT
        results = self._update_queue

        def work():
            try:
                results.put(check_updates())
            except Exception:
                results.put(UpdateResult("api"))

        threading.Thread(target=work, daemon=True, name="WalkSim-updates").start()
        self._update_timer.start()

    def _poll(self):
        try:
            result = self._update_queue.get_nowait()
        except queue.Empty:
            if time.monotonic() < self._deadline:
                return
            result = UpdateResult("network")
        self._update_timer.stop()
        self.update_button.setEnabled(True)
        messages = {
            "current": "Tienes instalada la última versión estable disponible de WalkSim "
                       "Mobility para Windows.",
            "ahead": "La versión instalada es posterior a la última versión estable publicada "
                     "para Windows. No se requiere instalar una versión anterior.",
            "network": "No fue posible verificar las actualizaciones. Comprueba tu conexión "
                       "a Internet e inténtalo nuevamente.",
            "api": "No fue posible consultar las versiones disponibles. Inténtalo más tarde.",
            "unavailable": "No fue posible determinar una actualización de Windows disponible "
                           "en este momento.",
        }
        if result.status == "available":
            self._release = result.release
            self.update_status.setText(
                f"Nueva actualización disponible.\nVersión instalada: {__version__}\n"
                f"Versión disponible: {result.release.version}\n"
                "Puede instalar la nueva versión sin desinstalar la anterior."
            )
            self.download_button.show()
        else:
            self.update_status.setText(messages[result.status])
        self.adjustSize()

    def _open_release(self):
        if self._release is not None:
            QDesktopServices.openUrl(QUrl(self._release.page))
