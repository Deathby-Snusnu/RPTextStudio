"""Quiet optional support dialog; opening it never contacts an external service."""
from __future__ import annotations

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout

from project_support import SUPPORT_LINKS


class ProjectSupportDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("RPTextStudio · Projekt unterstützen")
        self.resize(490, 250)
        layout = QVBoxLayout(self)
        intro = QLabel(
            "RPTextStudio entsteht mit Freude am Rollenspiel. Wenn dir das Projekt gefällt "
            "und du mir eine kleine Freude machen möchtest, kannst du es freiwillig unterstützen. "
            "Natürlich bleibt RPTextStudio unabhängig davon kostenlos.")
        intro.setWordWrap(True)
        intro.setTextFormat(Qt.PlainText)
        layout.addWidget(intro)
        self.buttons = []
        for link in SUPPORT_LINKS:
            button = QPushButton(f"{link.label} öffnen")
            button.setToolTip(link.url)
            button.setAutoDefault(False)
            button.clicked.connect(lambda checked=False, item=link: self.open_link(item))
            layout.addWidget(button)
            self.buttons.append(button)
        thanks = QLabel("Auch Fehlerberichte, Verbesserungsvorschläge und ein einfaches Dankeschön helfen dem Projekt.")
        thanks.setWordWrap(True)
        thanks.setTextFormat(Qt.PlainText)
        layout.addWidget(thanks)
        external = QLabel("Links öffnen sich erst auf deinen Klick im Standardbrowser. "
                          "Es gelten die Bedingungen und Datenschutzhinweise des jeweiligen Dienstes.")
        external.setWordWrap(True)
        external.setTextFormat(Qt.PlainText)
        layout.addWidget(external)
        self.status = QLabel()
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        layout.addStretch()
        close = QPushButton("Schließen")
        close.setDefault(True)
        close.clicked.connect(self.reject)
        layout.addWidget(close)

    def open_link(self, link):
        if link not in SUPPORT_LINKS:
            return
        if QDesktopServices.openUrl(QUrl(link.url)):
            self.status.setText("Browseröffnung angefordert.")
        else:
            self.status.setText("Browser konnte nicht geöffnet werden. Bitte später erneut versuchen.")
