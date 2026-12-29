"""Accessible local diagnostics with explicit, metadata-only online checks."""
from __future__ import annotations

from pathlib import Path
from PySide6.QtCore import Qt, QThread, QTimer, Slot
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QFileDialog, QHBoxLayout, QLabel,
    QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout,
)
import diagnostics as diag


class DiagnosticWorker(QThread):
    def __init__(self, job, parent=None):
        super().__init__(parent)
        self.job = job
        self.result = None
        self.failed = False

    def run(self):
        try:
            self.result = self.job()
        except Exception:
            # Raw failures may contain local paths or server data.
            self.failed = True


class DiagnosticsDialog(QDialog):
    def __init__(self, parent=None, *, app_result=None):
        super().__init__(parent)
        self.setWindowTitle("RP Text Studio · Status und Diagnose")
        self.resize(960, 660)
        self.scan = None
        self.app_status = diag.app_release_status(app_result)
        self.addon_status = {}
        self.ai_status = diag.NOT_CHECKED
        self.worker = None
        self._closing = False
        layout = QVBoxLayout(self)
        self._label(layout, "Lokale Momentaufnahme. Es werden keine WoW-Dateien verändert. "
                    "Onlineprüfungen erfolgen nur auf ausdrücklichen Klick; keine KI-Textgenerierung.")
        row = QHBoxLayout()
        row.addWidget(QLabel("WoW-Installation:"))
        self.clients = QComboBox()
        self.clients.setAccessibleName("WoW-Installation (Pfad nur lokal)")
        self.clients.currentIndexChanged.connect(self._select_client)
        row.addWidget(self.clients, 1)
        self.choose = QPushButton("Ordner wählen…")
        self.choose.clicked.connect(self._choose)
        row.addWidget(self.choose)
        self.refresh = QPushButton("Lokal aktualisieren")
        self.refresh.clicked.connect(self._refresh)
        row.addWidget(self.refresh)
        layout.addLayout(row)
        row = QHBoxLayout()
        self.app_check = QPushButton("App-Update prüfen…")
        self.app_check.clicked.connect(self._check_app)
        row.addWidget(self.app_check)
        self.addons = QComboBox()
        self.addons.setAccessibleName("AddOn für GitHub-Versionsprüfung")
        self.addons.currentIndexChanged.connect(self._update_controls)
        row.addWidget(self.addons, 1)
        self.addon_check = QPushButton("AddOn-Version prüfen…")
        self.addon_check.clicked.connect(self._check_addon)
        row.addWidget(self.addon_check)
        self.ai_check = QPushButton("KI-Modellzugriff prüfen…")
        self.ai_check.clicked.connect(self._check_ai)
        row.addWidget(self.ai_check)
        layout.addLayout(row)
        self._label(layout, "Bereinigter Bericht zum Kopieren: keine privaten Pfade, Namen, "
                    "Modellkennungen, RP-Texte, Prozess-IDs oder Zugangsdaten. "
                    "Bitte vor dem Teilen dennoch prüfen.")
        self.report = QPlainTextEdit()
        self.report.setReadOnly(True)
        self.report.setAccessibleName("Bereinigter Diagnosebericht")
        layout.addWidget(self.report, 1)
        self.status = self._label(layout, "Lokale Prüfung wird vorbereitet…")
        row = QHBoxLayout()
        self.copy = QPushButton("Diagnose kopieren")
        self.copy.clicked.connect(self._copy)
        row.addWidget(self.copy)
        row.addStretch()
        self.close_button = QPushButton("Schließen")
        self.close_button.clicked.connect(self.reject)
        row.addWidget(self.close_button)
        layout.addLayout(row)
        self._render()
        QTimer.singleShot(0, self._initial_scan)

    @staticmethod
    def _label(layout, text):
        label = QLabel(text)
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setWordWrap(True)
        layout.addWidget(label)
        return label

    def _initial_scan(self):
        if not self._closing and self.worker is None and self.scan is None:
            self._refresh()

    def _render(self):
        self.report.setPlainText(diag.report_text(self.scan, self.app_status,
                                                 self.addon_status, self.ai_status))
        self._update_controls()

    def _update_controls(self, *_):
        idle = self.worker is None and not self._closing
        for widget in (self.clients, self.choose, self.refresh, self.app_check, self.addons, self.copy):
            widget.setEnabled(idle)
        self.addon_check.setEnabled(idle and self.scan is not None
                                    and self.scan.selected is not None and self.addons.count() > 0)
        self.ai_check.setEnabled(idle and self.scan is not None
                                 and self.scan.status.provider in ("OpenAI", "Ollama"))

    def _start(self, job, receive, description, on_failure=None):
        if self.worker is not None or self._closing:
            return
        worker = DiagnosticWorker(job, self)
        self.worker = worker
        self._update_controls()
        self.status.setText(description)
        self._receive, self._on_failure = receive, on_failure
        worker.finished.connect(self._finished, Qt.ConnectionType.QueuedConnection)
        worker.start()

    @Slot()
    def _finished(self):
        worker = self.worker
        if worker is None:
            return
        receive, on_failure = self._receive, self._on_failure
        self._receive = self._on_failure = None
        self.worker = None
        if not self._closing:
            if worker.failed:
                if on_failure:
                    on_failure()
                self.status.setText("Prüfung nicht abgeschlossen. Bitte erneut versuchen.")
            else:
                receive(worker.result)
            self._render()
        worker.deleteLater()
        if self._closing:
            super().reject()

    def _refresh(self, *_):
        self._scan(self.scan.selected.client_root if self.scan and self.scan.selected else None)

    def _select_client(self, *_):
        root = self.clients.currentData()
        if root is not None:
            self._scan(Path(root))

    def _choose(self):
        folder = QFileDialog.getExistingDirectory(self, "WoW-Installation auswählen")
        if folder:
            self._scan(manual=Path(folder))

    def _scan(self, root=None, manual=None):
        if self.worker is not None or self._closing:
            return
        self.scan = None
        self.addon_status.clear()
        self.ai_status = diag.NOT_CHECKED
        self._render()
        self._start(lambda: diag.scan_local(root, manual), self._receive_scan,
                    "Lokale Installation und Prozessstatus werden geprüft…", self._clear_choices)

    def _clear_choices(self):
        for combo in (self.clients, self.addons):
            old = combo.blockSignals(True)
            combo.clear()
            combo.blockSignals(old)

    def _receive_scan(self, scan):
        self.scan = scan
        self._clear_choices()
        old = self.clients.blockSignals(True)
        if scan.selected is None:
            self.clients.addItem("Keine Installation ausgewählt", None)
        for installation in scan.installations:
            self.clients.addItem(str(installation.client_root), str(installation.client_root))
        self.clients.setCurrentIndex(
            self.clients.findData(str(scan.selected.client_root)) if scan.selected else 0)
        self.clients.blockSignals(old)
        for row in scan.status.addons:
            self.addons.addItem(row[0])
        self.status.setText("Gewählter Ordner nicht eindeutig erkannt. Bitte Installation auswählen."
                            if scan.selection_missing else "Lokale Momentaufnahme aktualisiert.")

    def _confirm(self, message):
        return QMessageBox.question(self, "Prüfung starten?", message,
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                    QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes

    def _check_app(self):
        if self.worker is None and self._confirm(
                "Öffentliches aktuelles Release von GitHub abfragen? "
                "Es wird kein Installer heruntergeladen oder gestartet."):
            self._start(diag.probe_app, self._receive_app, "App-Release wird geprüft…")

    def _receive_app(self, result):
        self.app_status = result
        self.status.setText("App-Releaseprüfung abgeschlossen.")

    def _check_addon(self):
        if self.worker is not None or not self.scan or not self.scan.selected or not self.addons.count():
            return
        root, name = self.scan.selected.client_root, self.addons.currentText()
        if self._confirm(f"Stabiles GitHub-Release für {name} über die vorhandene GitHub-Anbindung "
                         "abfragen? Keine RP-Texte oder lokalen Pfade werden übertragen."):
            self._start(lambda: diag.probe_addon(root, name),
                        lambda result: self._receive_addon(name, result),
                        "AddOn-Release wird geprüft…")

    def _receive_addon(self, name, result):
        self.addon_status[name] = result
        self.status.setText("AddOn-Releaseprüfung abgeschlossen.")

    def _check_ai(self):
        if self.worker is not None or not self.scan:
            return
        provider = self.scan.status.provider
        if provider == "OpenAI":
            message = ("OpenAI-Modellmetadaten für das aktuell konfigurierte Modell abfragen? "
                       "Der API-Key dient zur Authentifizierung; die Modellkennung wird übertragen. "
                       "Keine RP-Daten, keine Generierungsanfrage.")
        elif provider == "Ollama":
            message = ("Modellliste beim konfigurierten lokalen Ollama-Dienst (127.0.0.1) abfragen? "
                       "Nur einen vertrauenswürdigen lokalen Dienst verwenden. "
                       "Keine RP-Daten, keine Generierungsanfrage.")
        else:
            return
        if self._confirm(message):
            self._start(lambda: diag.probe_model(provider), self._receive_ai,
                        "KI-Modellmetadaten werden geprüft…")

    def _receive_ai(self, result):
        self.ai_status = result
        self.status.setText("Metadatenprüfung abgeschlossen. Keine Textgenerierung erfolgt.")

    def _copy(self):
        QApplication.clipboard().setText(self.report.toPlainText())
        self.status.setText("Bereinigte Diagnose in die Zwischenablage kopiert.")

    def reject(self):
        self._closing = True
        if self.worker is not None:
            self.status.setText("Prüfung läuft noch. Fenster schließt nach Abschluss.")
            self._update_controls()
            return
        super().reject()

    def closeEvent(self, event):
        if self.worker is not None:
            event.ignore()
            self.reject()
        else:
            self._closing = True
            super().closeEvent(event)
