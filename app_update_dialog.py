"""Non-blocking app update notifications, with a read-only release dialog."""
from __future__ import annotations

from PySide6.QtCore import QObject, QSettings, QThread, QTimer, Qt, QUrl, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QCheckBox, QDialog, QHBoxLayout, QLabel,
                               QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout)

from app_build_info import APP_VERSION
from app_updates import (RELEASES_URL, ReleaseCheck, UpdateCheckError,
                         check_for_update, startup_check_supported, version_tuple)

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
            # Do not expose server responses, tokens, local paths or tracebacks.
            self.error = "Updateprüfung fehlgeschlagen. Bitte später erneut versuchen."


class AppUpdateDialog(QDialog):
    def __init__(self, controller):
        super().__init__(controller.window)
        self.controller = controller
        self.setWindowTitle("RPTextStudio · App-Updates")
        self.resize(620, 420)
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
        info = QLabel("Die Prüfung nutzt den GitHub-Cache (bis zu 30 Minuten). "
                      "Diese Version startet noch keinen Installer; Releases lassen sich im Browser ansehen.")
        info.setWordWrap(True)
        layout.addWidget(info)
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

    def refresh(self):
        result = self.controller.result
        busy = self.controller.busy
        self.retry.setEnabled(not busy and not self.controller.closing)
        self.browser.setText("Release im Browser öffnen" if result else "Releases im Browser öffnen")
        self.latest.setText(f"Letzter stabiler Release: {result.latest_version}" if result
                            else "Letzter stabiler Release: –")
        self.size_label.setText(f"Windows-Installer: {result.installer_size / 1024**2:.1f} MiB"
                          if result and result.installer_size is not None
                          else "Windows-Installer: Größe nicht verfügbar" if result
                          else "Windows-Installer: –")
        self.notes.setPlainText((result.notes or "Keine Versionshinweise vorhanden.") if result else "")
        if busy:
            status = "Prüfe stabile GitHub-Releases…"
        elif self.controller.error:
            status = self.controller.error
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
    """One shared worker for startup and manual checks; no automatic dialog."""
    def __init__(self, window, action, settings=None):
        super().__init__(window)
        self.window = window
        self.action = action
        self.settings = settings if settings is not None else QSettings("RPTextStudio", "RPTextStudio")
        self.result: ReleaseCheck | None = None
        self.error = ""
        self.worker: UpdateCheckWorker | None = None
        self.dialog: AppUpdateDialog | None = None
        self.attempted = False
        self.closing = False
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

    def startup_enabled(self):
        return startup_check_supported() and self.settings.value(STARTUP_KEY, True, type=bool)

    def set_startup_enabled(self, enabled):
        if startup_check_supported():
            self.settings.setValue(STARTUP_KEY, bool(enabled))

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

    def start_check(self):
        if self.busy or self.closing:
            return
        self.attempted = True
        self.result = None
        self.error = ""
        self._refresh_notice()
        self.worker = UpdateCheckWorker(self)
        self.worker.finished.connect(self._finished)
        if self.dialog:
            self.dialog.refresh()
        self.worker.start()

    @Slot()
    def _finished(self):
        worker = self.worker
        if worker is None:
            return
        self.result, self.error = worker.result, worker.error
        self.worker = None
        worker.deleteLater()
        closing, self.closing = self.closing, False
        self._refresh_notice()
        if self.dialog:
            self.dialog.refresh()
        if closing:
            QTimer.singleShot(0, self.window.close)

    def _refresh_notice(self):
        newer = self.result is not None and self.result.newer
        self.action.setText(f"{CHECK_LABEL} ({self.result.latest_version} verfügbar)" if newer else CHECK_LABEL)
        self.notice.setVisible(newer)
        if newer:
            self.notice.setText(f"App-Update {self.result.latest_version}")
        elif self.error:
            self.window.statusBar().showMessage("App-Updateprüfung nicht möglich. Details unter Hilfe → Nach Updates suchen.", 12000)

    def defer_close(self):
        """Keep Qt worker alive until the read-only request returns; then retry normal close."""
        if not self.busy:
            return False
        self.closing = True
        self.window.statusBar().showMessage("Updateprüfung wird beendet; RPTextStudio schließt anschließend.")
        if self.dialog:
            self.dialog.refresh()
        return True
