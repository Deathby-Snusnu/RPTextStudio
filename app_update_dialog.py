"""Non-blocking app update notices, explicit signed download and shutdown consent."""
from __future__ import annotations

import threading

from PySide6.QtCore import QObject, QSettings, QThread, QTimer, Qt, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QHBoxLayout, QLabel,
                               QMainWindow, QMessageBox, QPlainTextEdit, QProgressBar,
                               QPushButton, QVBoxLayout)

from app_build_info import APP_VERSION
from app_updates import (RELEASES_URL, ReleaseCheck, UpdateCheckError,
                         check_for_update, startup_check_supported, version_tuple)
from app_update_download import StagedUpdate, stage_update
from app_update_launch import discard_staged
from update_trust import MANIFEST_NAME, SIGNATURE_NAME, UpdateCancelled, UpdateTrustError, trust_configured

STARTUP_KEY = "updates/check_on_start"
CHECK_LABEL = "Nach Updates suchen…"


class UpdateCheckWorker(QThread):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.result: ReleaseCheck | None = None
        self.error = ""

    def run(self):
        try:
            self.result = check_for_update()
        except UpdateCheckError as exc:
            self.error = str(exc)
        except Exception:
            self.error = "Updateprüfung fehlgeschlagen. Bitte später erneut versuchen."


class UpdateDownloadWorker(QThread):
    progress = Signal(str, int)

    def __init__(self, version, parent=None):
        super().__init__(parent)
        self.version = version
        self.result: StagedUpdate | None = None
        self.error = ""
        self._stop = threading.Event()
        self._last_progress = None

    @property
    def cancelled(self):
        return self._stop.is_set()

    def cancel(self):
        self._stop.set()

    def _progress(self, name, done, total):
        if name in (MANIFEST_NAME, SIGNATURE_NAME):
            item = ("Prüfe signiertes Update-Manifest…", -1)
        elif done == total:
            item = ("Prüfe Installer und Signatur…", -1)
        else:
            item = ("Installer wird heruntergeladen…", min(99, int(done * 100 / total)))
        if item != self._last_progress:
            self._last_progress = item
            self.progress.emit(*item)

    def run(self):
        try:
            self.result = stage_update(self.version, cancel=self._stop.is_set, progress=self._progress)
        except UpdateCancelled:
            self.error = "Update-Download abgebrochen."
        except UpdateTrustError as exc:
            self.error = str(exc)
        except Exception:
            self.error = "Update-Download fehlgeschlagen. Bitte später erneut versuchen."


class AppUpdateDialog(QDialog):
    def __init__(self, controller):
        super().__init__(controller.window)
        self.controller = controller
        self.setWindowTitle("RPTextStudio · App-Updates")
        self.resize(680, 520)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"Installierte Version: {APP_VERSION}"))
        self.latest = QLabel("Letzter stabiler Release: noch nicht geprüft")
        self.latest.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.latest)
        self.size_label = QLabel("Windows-Installer: –")
        layout.addWidget(self.size_label)
        self.status = QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        label = QLabel("Versionshinweise")
        self.notes = QPlainTextEdit()
        self.notes.setReadOnly(True)
        label.setBuddy(self.notes)
        layout.addWidget(label)
        layout.addWidget(self.notes, 1)
        self.startup = QCheckBox("Beim Programmstart nach App-Updates suchen")
        self.startup.setChecked(controller.startup_enabled())
        self.startup.setEnabled(startup_check_supported())
        if not startup_check_supported():
            self.startup.setToolTip("Automatische Prüfung nur in der gebauten Windows-App.")
        self.startup.toggled.connect(controller.set_startup_enabled)
        layout.addWidget(self.startup)
        self.info = QLabel()
        self.info.setWordWrap(True)
        self.info.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.info)
        self.progress = QProgressBar()
        self.progress.setAccessibleName("Fortschritt des Update-Downloads")
        self.progress.hide()
        layout.addWidget(self.progress)
        primary = QHBoxLayout()
        self.download = QPushButton("Installer herunterladen und prüfen…")
        self.download.clicked.connect(controller.start_download)
        self.install = QPushButton("Installer starten…")
        self.install.clicked.connect(controller.request_install)
        self.cancel_download = QPushButton("Download abbrechen")
        self.cancel_download.clicked.connect(controller.cancel_download)
        self.discard = QPushButton("Download verwerfen")
        self.discard.clicked.connect(controller.discard_download)
        primary.addWidget(self.download)
        primary.addWidget(self.install)
        primary.addWidget(self.cancel_download)
        primary.addWidget(self.discard)
        primary.addStretch(1)
        layout.addLayout(primary)
        buttons = QHBoxLayout()
        self.retry = QPushButton("Erneut prüfen")
        self.retry.clicked.connect(controller.start_check)
        self.browser = QPushButton("Releases im Browser öffnen")
        self.browser.clicked.connect(self.open_release)
        close = QPushButton("Schließen")
        close.clicked.connect(self.close)
        buttons.addWidget(self.retry)
        buttons.addWidget(self.browser)
        buttons.addStretch(1)
        buttons.addWidget(close)
        layout.addLayout(buttons)

    def open_release(self):
        result = self.controller.result
        url = result.release_url if result else RELEASES_URL
        if not QDesktopServices.openUrl(QUrl(url)):
            QMessageBox.warning(self, "App-Updates", "Der Standardbrowser konnte nicht geöffnet werden.")

    def show_progress(self, label, percent):
        self.status.setText(label)
        self.progress.setRange(0, 0 if percent < 0 else 100)
        if percent >= 0:
            self.progress.setValue(percent)

    def refresh(self):
        controller = self.controller
        result = controller.result
        busy = controller.busy
        staged = controller.staged
        downloading = controller.downloading
        self.retry.setEnabled(not busy and not controller.closing and staged is None)
        self.browser.setText("Release im Browser öffnen" if result else "Releases im Browser öffnen")
        self.latest.setText(f"Letzter stabiler Release: {result.latest_version}" if result
                            else "Letzter stabiler Release: –")
        self.size_label.setText(f"Windows-Installer: {result.installer_size / 1024**2:.1f} MiB"
                          if result and result.installer_size is not None
                          else "Windows-Installer: Größe nicht verfügbar" if result
                          else "Windows-Installer: –")
        notes = (result.notes or "Keine Versionshinweise vorhanden.") if result else ""
        if self.notes.toPlainText() != notes:
            self.notes.setPlainText(notes)
        self.download.setVisible(staged is None and not downloading)
        self.download.setEnabled(controller.can_download())
        self.install.setVisible(staged is not None and not downloading)
        self.install.setEnabled(controller.can_install())
        self.discard.setVisible(staged is not None and not downloading)
        self.discard.setEnabled(not busy and not controller.install_requested)
        self.cancel_download.setVisible(downloading)
        self.cancel_download.setEnabled(downloading and not controller.closing
                                        and not controller.download_cancelled)
        self.progress.setVisible(downloading)
        self.info.setText(controller.download_hint())
        if downloading:
            self.show_progress(*controller.download_progress)
            return
        if busy:
            status = "Prüfe stabile GitHub-Releases…"
        elif controller.error:
            status = controller.error
        elif staged:
            status = f"Signatur und SHA-256 für {staged.version} erfolgreich geprüft. Installation noch nicht gestartet."
        elif result and result.newer:
            status = f"App-Update auf {result.latest_version} verfügbar."
        elif result and version_tuple(result.latest_version) < version_tuple(result.installed_version):
            status = "Die installierte Version ist neuer als der veröffentlichte Release. Kein Downgrade."
        elif result:
            status = "RPTextStudio ist auf dem aktuellen veröffentlichten Stand."
        else:
            status = "Noch keine Updateprüfung durchgeführt."
        self.status.setText(status)


class AppUpdateController(QObject):
    """One worker, one staged package and a one-shot, explicitly approved handoff."""
    state_changed = Signal()
    def __init__(self, window, action, settings=None):
        super().__init__(window)
        self.window = window
        self.action = action
        self.settings = settings if settings is not None else QSettings("RPTextStudio", "RPTextStudio")
        self.result: ReleaseCheck | None = None
        self.error = ""
        self.worker: UpdateCheckWorker | UpdateDownloadWorker | None = None
        self.worker_kind = ""
        self.dialog: AppUpdateDialog | None = None
        self.staged: StagedUpdate | None = None
        self.attempted = False
        self.closing = False
        self.install_requested = False
        self.shutdown_approved = False
        self.download_progress = ("Bereite Update-Download vor…", -1)
        self.download_cancelled = False
        self.notice = QPushButton(window)
        self.notice.setToolTip("Informationen zum verfügbaren RPTextStudio-Update")
        self.notice.clicked.connect(lambda: self.open_dialog(check=False))
        window.statusBar().addPermanentWidget(self.notice)
        self.notice.hide()
        if self.startup_enabled():
            QTimer.singleShot(1500, self.check_on_start)

    @property
    def busy(self):
        return self.worker is not None

    @property
    def downloading(self):
        return self.busy and self.worker_kind == "download"

    def startup_enabled(self):
        return startup_check_supported() and self.settings.value(STARTUP_KEY, True, type=bool)

    def set_startup_enabled(self, enabled):
        if startup_check_supported():
            self.settings.setValue(STARTUP_KEY, bool(enabled))
            self.state_changed.emit()

    def check_on_start(self):
        if not self.attempted and self.startup_enabled() and not self.closing:
            self.start_check()

    def open_dialog(self, *, check=True):
        if not self.dialog:
            self.dialog = AppUpdateDialog(self)
        self.dialog.refresh()
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()
        if check or not self.attempted:
            self.start_check()

    def _refresh_dialog(self):
        if self.dialog:
            self.dialog.refresh()
        self.state_changed.emit()

    def start_check(self):
        if self.busy or self.closing or self.staged or self.install_requested:
            return
        self.attempted = True
        self.result = None
        self.error = ""
        self._refresh_notice()
        self.worker = UpdateCheckWorker(self)
        self.worker_kind = "check"
        self.worker.finished.connect(self._finished)
        self._refresh_dialog()
        self.worker.start()

    @Slot()
    def _finished(self):
        worker = self.worker
        if worker is None:
            return
        self.result, self.error = worker.result, worker.error
        self.worker = None
        self.worker_kind = ""
        worker.deleteLater()
        closing, self.closing = self.closing, False
        self._refresh_notice()
        self._refresh_dialog()
        if closing:
            QTimer.singleShot(0, self.window.close)

    def _download_unavailable(self):
        if not startup_check_supported():
            return "Installer-Downloads sind nur in der gebauten Windows-App verfügbar."
        if not trust_configured():
            return "Der öffentliche Update-Prüfschlüssel ist noch nicht eingerichtet."
        if not self.result or not self.result.newer:
            return "Es wurde kein neuerer stabiler Release gefunden."
        if not self.result.signed_assets_present or self.result.installer_size is None:
            return "Für diesen Release sind die erforderlichen Signaturdateien nicht verfügbar."
        return ""

    def download_hint(self):
        if self.staged:
            return "Das geprüfte Paket ist bereit. Vor dem Start werden seine Signatur und Prüfsumme erneut geprüft."
        reason = self._download_unavailable()
        if reason:
            return reason + " Die offizielle Release-Seite bleibt im Browser verfügbar."
        return "Der Download erfolgt nur auf deinen Klick. Der Installer startet erst nach einer weiteren Bestätigung."

    def can_download(self):
        return (not self.busy and not self.closing and not self.staged
                and not self.install_requested and not self._download_unavailable())

    def start_download(self):
        if not self.can_download():
            return
        self.error = ""
        self.download_progress = ("Bereite Update-Download vor…", -1)
        self.download_cancelled = False
        worker = UpdateDownloadWorker(self.result.latest_version, self)
        self.worker = worker
        self.worker_kind = "download"
        worker.progress.connect(self._on_progress)
        worker.finished.connect(self._download_finished)
        self._refresh_dialog()
        worker.start()

    @Slot(str, int)
    def _on_progress(self, label, percent):
        if not self.downloading or self.download_cancelled:
            return
        self.download_progress = (label, percent)
        if self.dialog:
            self.dialog.show_progress(label, percent)

    def cancel_download(self):
        if self.downloading and not self.download_cancelled:
            self.download_cancelled = True
            self.worker.cancel()
            self.download_progress = ("Download wird abgebrochen…", -1)
            self._refresh_dialog()

    @Slot()
    def _download_finished(self):
        worker = self.worker
        if worker is None or self.worker_kind != "download":
            return
        staged, error = worker.result, worker.error
        cancelled = self.download_cancelled or worker.cancelled or self.closing
        self.worker = None
        self.worker_kind = ""
        self.download_cancelled = False
        worker.deleteLater()
        if cancelled:
            self.error = "Update-Download abgebrochen."
            if not discard_staged(staged):
                self.error += " Temporäre Dateien konnten nicht vollständig entfernt werden."
        elif error or staged is None or self.result is None or staged.version != self.result.latest_version:
            self.error = error or "Der geprüfte Download passt nicht zur ausgewählten Version."
            if not discard_staged(staged):
                self.error += " Temporäre Dateien konnten nicht vollständig entfernt werden."
        else:
            self.staged = staged
            self.error = ""
        closing, self.closing = self.closing, False
        self._refresh_notice()
        self._refresh_dialog()
        if closing:
            QTimer.singleShot(0, self.window.close)

    def discard_download(self):
        if self.busy or self.install_requested or not self.staged:
            return
        staged, self.staged = self.staged, None
        self.error = "" if discard_staged(staged) else "Temporärer Download konnte nicht vollständig entfernt werden."
        self._refresh_dialog()

    def can_install(self):
        return (self.staged is not None and not self.busy and not self.closing
                and not self.install_requested and startup_check_supported()
                and trust_configured() and self.result is not None
                and self.result.newer and self.result.signed_assets_present
                and self.staged.version == self.result.latest_version)

    def _work_blocker(self):
        if getattr(self.window, "changes", None) or getattr(self.window, "links_dirty", False):
            return "Bitte speichere zuerst alle Änderungen im Hauptfenster."
        for widget in QApplication.topLevelWidgets():
            if (widget is not self.window and widget is not self.dialog
                    and isinstance(widget, (QDialog, QMainWindow)) and widget.isVisible()):
                return "Bitte schließe zuerst andere Bearbeitungs- und KI-Dialoge. Entwürfe vorher sichern."
        modal = QApplication.activeModalWidget()
        if modal is not None and modal is not self.dialog:
            return "Bitte beende zuerst den geöffneten Dialog."
        return ""

    def request_install(self):
        if not self.can_install():
            return
        blocker = self._work_blocker()
        if blocker:
            self.error = blocker
            self._refresh_dialog()
            return
        answer = QMessageBox.question(self.dialog or self.window, "Update installieren?",
            f"RPTextStudio jetzt beenden und das geprüfte Windows-Setup für Version {self.staged.version} starten?\n\n"
            "Einstellungen und WoW-Dateien werden vom Setup nicht geändert. "
            "Es erfolgt keine stille Installation oder erzwungene Schließung anderer Programme.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        if not self.can_install() or self._work_blocker():
            self.error = "Arbeitsstand hat sich geändert. Bitte speichern, Dialoge schließen und erneut bestätigen."
            self._refresh_dialog()
            return
        self.install_requested = True
        self.shutdown_approved = False
        if not self.window.close():
            self.install_requested = False
            self.shutdown_approved = False
            self._refresh_dialog()

    def approve_close_for_install(self):
        """Called only by the actual Studio closeEvent, not by download completion."""
        blocker = self._work_blocker()
        if (not self.install_requested or self.staged is None or self.busy or blocker
                or not startup_check_supported() or not trust_configured()
                or self.result is None or not self.result.newer or not self.result.signed_assets_present
                or self.staged.version != self.result.latest_version):
            self.install_requested = False
            self.shutdown_approved = False
            self.error = blocker or "Installer-Start wurde nicht freigegeben."
            self._refresh_dialog()
            return False
        self.shutdown_approved = True
        if self.dialog:
            self.dialog.hide()
        return True

    def close_without_install(self):
        # Normally closeEvent has already waited via defer_close. If Qt was
        # quit externally, do not destroy a still-running QThread.
        if self.busy:
            worker = self.worker
            if self.downloading:
                worker.cancel()
            worker.wait()
            if self.downloading:
                discard_staged(worker.result)
            self.worker = None
            self.worker_kind = ""
            worker.deleteLater()
        self.install_requested = False
        self.shutdown_approved = False
        self.discard_download()
        if self.dialog:
            self.dialog.hide()

    def take_approved_update(self):
        """One-shot handoff consumed only after QApplication.exec() has returned."""
        if not self.install_requested or not self.shutdown_approved:
            return None
        staged, self.staged = self.staged, None
        self.install_requested = False
        self.shutdown_approved = False
        return staged

    def launch_failed(self, staged, message):
        self.error = message
        if not discard_staged(staged):
            self.error += " Temporäre Dateien konnten nicht vollständig entfernt werden."
        self._refresh_dialog()

    def _refresh_notice(self):
        newer = self.result is not None and self.result.newer
        self.action.setText(f"{CHECK_LABEL} ({self.result.latest_version} verfügbar)" if newer else CHECK_LABEL)
        self.notice.setVisible(newer)
        if newer:
            self.notice.setText(f"App-Update {self.result.latest_version}")
        elif self.error:
            self.window.statusBar().showMessage("App-Updateprüfung nicht möglich. Details unter Hilfe → Nach Updates suchen.", 12000)

    def defer_close(self):
        """Cancel downloads cooperatively; do not destroy a running Qt worker."""
        if not self.busy:
            return False
        self.closing = True
        if self.downloading:
            self.cancel_download()
        self.window.statusBar().showMessage("Updateprüfung oder Download wird beendet; RPTextStudio schließt anschließend.")
        self._refresh_dialog()
        return True
