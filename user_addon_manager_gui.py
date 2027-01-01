"""User-mode addon discovery, version checks, staging, installation, and updates."""
from __future__ import annotations
from github_request_manager import status as github_api_status
from pathlib import Path
import tempfile
from uuid import uuid4
from PySide6.QtCore import QObject, QThread, Signal, Slot, Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QPushButton,
    QTableWidget, QTableWidgetItem, QMessageBox, QFileDialog, QInputDialog,
    QDialogButtonBox, QListWidget, QListWidgetItem, QAbstractItemView, QWidget, QGridLayout,
)
from addon_catalog import load_catalog
from wow_installations import load_paths
from wow_detection import discover_wow_installations, inspect_client
from user_addon_manager import inspect_installed, check_installed
from github_staging import stage
from safe_github_install import preview_safe_install, install_safe
from addon_manager import rollback
from batch_addon_update import prepare_updates, install_updates, discard_updates
from batch_addon_install import prepare_missing, install_missing, discard_missing, missing_names
from wow_client_profiles import get_profile, save_profile, compatibility, interface_line, preview_toc


class UserScanWorker(QObject):
    done = Signal(object)
    failed = Signal(str)
    progress = Signal(str)

    def __init__(self, operation: str, target: Path | None = None, channel: str = "stable",
                 name: str | None = None, staging_target: Path | None = None, selected_names=None):
        super().__init__()
        self.operation = operation
        self.target = target
        self.channel = channel
        self.name = name
        self.staging_target = staging_target
        self.selected_names = selected_names

    @Slot()
    def run(self):
        try:
            if self.operation == "discover":
                result = discover_wow_installations(saved_paths=load_paths())
            elif self.operation == "local":
                result = inspect_installed(self.target)
            elif self.operation == "github":
                result = check_installed(self.target, channel=self.channel)
            elif self.operation == "stage":
                result = stage(self.name, self.channel, self.staging_target)
            elif self.operation == "install":
                plan, profile = self.staging_target
                result = install_safe(plan, profile)
            elif self.operation == "prepare_missing":
                result = prepare_missing(self.target, self.staging_target, self.channel, names=self.selected_names)
            elif self.operation == "install_missing":
                result = install_missing(self.staging_target)
            elif self.operation == "prepare_updates":
                result = prepare_updates(self.target, self.staging_target, self.channel,
                                         self.selected_names, self.progress.emit)
            elif self.operation == "install_updates":
                result = install_updates(self.staging_target, self.progress.emit)
            else:
                raise ValueError("Unbekannte Operation.")
            self.done.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))


class UserAddonManagerPanel(QWidget):
    """One authoritative manager for the embedded and traditional modal entry points."""
    busy_changed = Signal(bool)
    character_client_requested = Signal(object)

    def __init__(self, parent=None, *, embedded=False, auto_discover=True, preferred_client=None):
        super().__init__(parent)
        self.embedded = embedded
        self._preferred_client = preferred_client
        self._activated = False
        self.thread = None
        self.worker = None
        self.candidates = []
        self.installed = {}
        self.catalog = {entry.id: entry for entry in load_catalog()}
        self.staged_packages = {}
        self._guided_update_name = None
        self._guided_update_target = None
        self._update_queue = []
        self._batch_update_target = None
        self._batch_waiting_install = False
        self.missing_batch = None
        self.update_batch = None
        self._batch_result = None
        self._batch_error = None
        self.version_checks = {}
        self._scan_after_cleanup = False
        self._operation = None
        self._reviewing = False
        self._cleanup_pending = False
        self._local_read = False
        if embedded:
            from workspace_layout import scroll_body
            self.scroll, _body, layout = scroll_body(self)
        else:
            layout = QVBoxLayout(self)
        layout.setSpacing(8)
        heading = QLabel("Meine AddOns")
        font = heading.font(); font.setBold(True); font.setPointSizeF(max(13, font.pointSizeF() * 1.35))
        heading.setFont(font)
        layout.addWidget(heading)
        intro = QLabel("Lokalen Bestand ansehen, GitHub-Versionen prüfen und Änderungen ausdrücklich bestätigen.")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        top = QHBoxLayout()
        self.installations = QComboBox()
        self.installations.setPlaceholderText("WoW-Installation wählen")
        self.installations.setAccessibleName("WoW-Installation für AddOns")
        self.installations.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.installations.setMinimumContentsLength(22)
        self.installations.currentIndexChanged.connect(self.select_installation)
        self.find_button = QPushButton("WoW suchen")
        self.find_button.clicked.connect(lambda: self._start("discover"))
        top.addWidget(QLabel("WoW:"))
        top.addWidget(self.installations, 1)
        top.addWidget(self.find_button)
        self.choose_button = QPushButton("Pfad wählen…")
        self.choose_button.clicked.connect(self.choose_client)
        top.addWidget(self.choose_button)
        layout.addLayout(top)
        top = QHBoxLayout()
        self.refresh_button = QPushButton("Lokal neu einlesen")
        self.refresh_button.clicked.connect(self.select_installation)
        top.addWidget(self.refresh_button)
        self.profile_button = QPushButton("Interface-Profil…")
        self.profile_button.clicked.connect(self.edit_client_profile)
        top.addWidget(self.profile_button)
        self.toc_button = QPushButton("TOC-Vorschau…")
        self.toc_button.clicked.connect(self.preview_selected_toc)
        top.addWidget(self.toc_button)
        if embedded:
            top.addStretch(1)
            layout.addLayout(top)
            top = QHBoxLayout()
        self.character_texts_button = QPushButton("Zu meinen Charakteren" if embedded else "Persönliche RP-Texte…")
        self.character_texts_button.setEnabled(False)
        self.character_texts_button.clicked.connect(self.open_character_texts)
        top.addWidget(self.character_texts_button)
        top.addStretch(1)
        layout.addLayout(top)

        overview = QHBoxLayout()
        self.summary = QLabel("Noch kein lokaler Bestand eingelesen.")
        self.summary.setTextFormat(Qt.PlainText)
        self.summary.setWordWrap(True)
        overview.addWidget(self.summary, 1)
        self.filter = QComboBox()
        self.filter.setAccessibleName("AddOns nach Status filtern")
        for title, value in (("Alle AddOns", "all"), ("Installiert", "installed"),
                             ("Fehlen", "missing"), ("Updates verfügbar", "updates")):
            self.filter.addItem(title, value)
        overview.addWidget(self.filter)
        layout.addLayout(overview)

        self.table = QTableWidget(0, 5)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.ExtendedSelection)
        self.table.setHorizontalHeaderLabels(("AddOn", "Version lokal", "Interface", "Version GitHub", "Status"))
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table)

        actions = QHBoxLayout()
        self.channel = QComboBox()
        self.channel.addItem("Stabile Releases", "stable")
        self.channel.addItem("Entwicklungsstand", "development")
        self.channel.setCurrentIndex(1)  # Addon repos currently publish main, not releases.
        self.check_button = QPushButton("GitHub-Versionen prüfen")
        self.check_button.clicked.connect(lambda: self._start("github"))
        self.check_button.setEnabled(False)
        self.stage_button = QPushButton("AddOn herunterladen und prüfen…")
        self.stage_button.clicked.connect(self.stage_selected)
        self.stage_button.setEnabled(False)
        self.table.itemSelectionChanged.connect(lambda: self._set_busy(self.thread is not None))
        self.table.currentCellChanged.connect(lambda *_: self._set_busy(self.thread is not None))
        actions.addWidget(self.channel)
        actions.addWidget(self.check_button)
        if embedded:
            actions.addStretch(1)
            layout.addLayout(actions)
            actions = QHBoxLayout()
        actions.addWidget(self.stage_button)
        actions.addStretch(1)
        layout.addLayout(actions)
        actions = QGridLayout()
        self.select_updates_button = QPushButton("Verfügbare Updates markieren")
        self.select_updates_button.clicked.connect(self._select_available_updates)
        actions.addWidget(self.select_updates_button, 0, 0)
        self.batch_update_button = QPushButton("Gemeinsam aktualisieren…")
        self.batch_update_button.clicked.connect(self.prepare_batch_update)
        actions.addWidget(self.batch_update_button, 0, 1)
        self.update_button = QPushButton("Einzeln aktualisieren…")
        self.update_button.setToolTip("Ausgewählte AddOns mit individueller Dateifreigabe aktualisieren")
        self.update_button.clicked.connect(self.update_selected)
        actions.addWidget(self.update_button, 1 if embedded else 0, 0 if embedded else 2)
        self.install_button = QPushButton("Geprüftes Paket installieren…")
        self.install_button.clicked.connect(self.install_selected)
        self.install_button.setEnabled(False)
        actions.addWidget(self.install_button, 1, 1 if embedded else 0)
        self.missing_button = QPushButton('AddOns auswählen und installieren…')
        self.missing_button.clicked.connect(self.handle_missing)
        if embedded:
            actions.addWidget(self.missing_button, 2, 0, 1, 2)
        else:
            actions.addWidget(self.missing_button, 1, 1, 1, 2)
        layout.addLayout(actions)
        self.status = QLabel("WoW-Installation suchen oder auswählen.")
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        self.github_budget = QLabel("GitHub: Cache bereit")
        self.github_budget.setWordWrap(True)
        layout.addWidget(self.github_budget)
        layout.addWidget(self.status)
        self.channel.currentIndexChanged.connect(self._clear_version_checks)
        self.filter.currentIndexChanged.connect(self._filter_rows)
        self._set_busy(False)
        if auto_discover:
            self.activate()

    def activate(self):
        """Only the first explicit visit starts local discovery; never query GitHub automatically."""
        if not self._activated:
            self._activated = True
            self._start("discover")

    def navigation_blocked(self):
        # A queued or reviewed update is still active between worker threads.
        return bool(self.thread is not None or self._batch_update_target is not None
                    or self.update_batch is not None or self._reviewing
                    or self._scan_after_cleanup or self._batch_result is not None
                    or self._batch_error is not None)

    def can_leave(self):
        if self.navigation_blocked():
            self.status.setText("Bitte den laufenden AddOn-Vorgang abschließen. Danach kannst du die Ansicht wechseln.")
            return False
        return True

    def discard_prepared(self):
        """Called only on actual, guarded window close, never a page change."""
        if self.missing_batch is not None:
            discard_missing(self.missing_batch)
            self.missing_batch = None
        if self.update_batch is not None:
            discard_updates(self.update_batch)
            self.update_batch = None

    def choose_client(self):
        if self.navigation_blocked():
            return
        from wow_detection_dialog import WoWDetectionDialog
        dialog = WoWDetectionDialog(self)
        try:
            if dialog.exec() == QDialog.Accepted and dialog.selected_path is not None:
                self._preferred_client = Path(dialog.selected_path).parent.parent
                self._start("discover")
        finally:
            dialog.deleteLater()

    def _reset_filter(self):
        self.filter.blockSignals(True)
        self.filter.setCurrentIndex(self.filter.findData("all"))
        self.filter.blockSignals(False)
        self._filter_rows()

    def _filter_rows(self, *_):
        self.table.clearSelection()
        self.table.setCurrentCell(-1, -1)
        mode = self.filter.currentData()
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            name = (item.data(Qt.UserRole) or item.text()) if item else None
            entry = self.installed.get(name)
            check = self.version_checks.get(name)
            visible = (mode == "all" or
                       (mode == "installed" and entry is not None and entry.state == "Installiert") or
                       (mode == "missing" and entry is not None and entry.state == "Nicht installiert") or
                       (mode == "updates" and check is not None and check.status == "Update verfügbar"))
            self.table.setRowHidden(row, not visible)
        self._refresh_summary()
        self._set_busy(self.thread is not None)

    def _refresh_summary(self):
        if not self._local_read:
            self.summary.setText("Noch kein lokaler Bestand eingelesen.")
            return
        installed = sum(row.state == "Installiert" for row in self.installed.values())
        missing = sum(row.state == "Nicht installiert" for row in self.installed.values())
        unknown = len(self.installed) - installed - missing
        counts = f"{installed} installiert · {missing} fehlen · {unknown} ungeklärt"
        if self.version_checks:
            updates = sum(row.status == "Update verfügbar" for row in self.version_checks.values())
            counts += f" · {updates} Updates erkannt"
        else:
            counts += " · Online-Versionen noch nicht geprüft"
        self.summary.setText(counts + " (letzte Prüfung)")

    def _set_busy(self, busy):
        busy = bool(busy or self.navigation_blocked())
        state = github_api_status()
        quota = ("%s/%s" % (state["remaining"], state["limit"])) if state["limit"] is not None else "unbekannt"
        self.github_budget.setText("GitHub API: %s verbleibend | Cache: %d | Pause: %ds" % (quota, state["cached"], state["blocked_seconds"]))
        self.find_button.setEnabled(not busy)
        self.choose_button.setEnabled(not busy)
        self.refresh_button.setEnabled(not busy and self.current_target() is not None)
        self.filter.setEnabled(not busy)
        self.table.setEnabled(not busy)
        self.profile_button.setEnabled(not busy and self.current_target() is not None)
        self.character_texts_button.setEnabled(not busy and self.current_target() is not None)
        self.toc_button.setEnabled(not busy and self.current_target() is not None and
                                   self._selected_addon_id() is not None)
        self.installations.setEnabled(not busy)
        self.channel.setEnabled(not busy)
        self.check_button.setEnabled(not busy and self.current_target() is not None)
        self.stage_button.setEnabled(not busy and self.current_target() is not None and
                                     self._selected_addon_id() is not None)
        selected_names = self._selected_addon_ids()
        selected_installed = any(
            name in self.installed and self.installed[name].state == "Installiert"
            for name in selected_names)
        self.update_button.setEnabled(not busy and selected_installed)
        self.batch_update_button.setEnabled(not busy and selected_installed)
        self.select_updates_button.setEnabled(not busy and any(
            row.status == "Update verfügbar" for row in self.version_checks.values()))
        self.install_button.setEnabled(not busy and self.current_target() is not None and
                                        self.selected_staged() is not None)
        self.missing_button.setEnabled(not busy and self.current_target() is not None)
        self.busy_changed.emit(busy)

    def _clear_version_checks(self, *_):
        self.version_checks.clear()
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item is None:
                continue
            entry = self.installed.get(item.data(Qt.UserRole) or item.text())
            self.table.setItem(row, 3, QTableWidgetItem("Noch nicht geprüft"))
            if entry:
                self.table.setItem(row, 4, QTableWidgetItem(
                    entry.state + (": " + entry.integrity if entry.integrity else "")))
        self._reset_filter()

    def _select_available_updates(self):
        from PySide6.QtCore import QItemSelectionModel
        self.filter.setCurrentIndex(self.filter.findData("updates"))
        self.table.clearSelection()
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            check = self.version_checks.get(item.data(Qt.UserRole) or item.text()) if item else None
            if check and check.status == "Update verfügbar":
                self.table.selectionModel().select(
                    self.table.model().index(row, 0),
                    QItemSelectionModel.Select | QItemSelectionModel.Rows)

    def prepare_batch_update(self):
        target = self.current_target()
        if self.thread is not None or target is None:
            return
        names = tuple(name for name in self._selected_addon_ids()
                      if name in self.installed and self.installed[name].state == "Installiert")
        if not names:
            return
        profile = get_profile(self.candidates[self.installations.currentIndex()].client_root)
        if profile is None:
            QMessageBox.warning(self, "Interface-Profil fehlt",
                                "Bitte zuerst das Interface-Profil bestätigen.")
            return
        self._start("prepare_updates", staging_target=profile, selected_names=names)

    def _review_batch_update(self):
        batch = self.update_batch
        if batch is None:
            return
        # The review is opened only after the staging thread has finished.
        try:
            if (self.current_target() != batch.target
                    or self.channel.currentData() != batch.channel
                    or get_profile(batch.profile.client_root) != batch.profile):
                QMessageBox.warning(self, "Vorschau veraltet", "Ziel, Kanal oder Profil geändert. Bitte neu prüfen.")
                return
            dialog = QDialog(self)
            dialog.setWindowTitle("Gemeinsame Update-Vorschau")
            dialog.resize(875, 440)
            layout = QVBoxLayout(dialog)
            summary = QLabel(
                f"{len(batch.ready)} von {len(batch.entries)} AddOns konfliktfrei aktualisierbar.\n"
                f"Ziel: {batch.target}\n"
                f"Kanal: {self.channel.currentText()} · Interface: {batch.profile.interface}\n\n"
                "Nur konfliktfreie Einträge werden installiert. Geschützte Änderungen und neuere lokale "
                "Versionen bleiben unverändert. Geprüfte TOCs werden an das Profil angepasst. "
                "Vor jedem Austausch wird eine Sicherung erstellt. Bitte WoW vollständig schließen. "
                "Das Interface-Profil garantiert keine API-Kompatibilität."
            )
            summary.setTextFormat(Qt.PlainText)
            summary.setWordWrap(True)
            layout.addWidget(summary)
            table = QTableWidget(len(batch.entries), 6, dialog)
            table.setEditTriggers(QAbstractItemView.NoEditTriggers)
            table.setHorizontalHeaderLabels(("AddOn", "Lokal", "GitHub", "Neu", "Originale", "Ergebnis"))
            table.horizontalHeader().setStretchLastSection(True)
            for row, entry in enumerate(batch.entries):
                plan, package = entry.plan, entry.package
                values = (package.name, entry.installed_version, package.version, str(len(plan.new_files)),
                          str(len(plan.original_overwrites)), entry.reason or "Wird aktualisiert")
                for col, value in enumerate(values):
                    item = QTableWidgetItem(value)
                    item.setToolTip(
                        f"{package.name} · Commit {package.commit}\n"
                        f"TOC geändert: {'Ja' if plan.toc_changed else 'Nein'}\n"
                        + ("Geschützte Dateien:\n" + "\n".join(plan.protected) if plan.protected else ""))
                    table.setItem(row, col, item)
            table.resizeColumnsToContents()
            table.resizeRowsToContents()
            layout.addWidget(table)
            buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel, parent=dialog)
            buttons.button(QDialogButtonBox.Ok).setText(f"{len(batch.ready)} AddOns aktualisieren")
            buttons.button(QDialogButtonBox.Ok).setEnabled(bool(batch.ready))
            buttons.button(QDialogButtonBox.Cancel).setText("Schließen ohne Änderungen")
            buttons.button(QDialogButtonBox.Cancel).setDefault(True)
            buttons.accepted.connect(dialog.accept)
            buttons.rejected.connect(dialog.reject)
            layout.addWidget(buttons)
            if dialog.exec() == QDialog.Accepted and batch.ready:
                self._start("install_updates", staging_target=batch)
                if self.thread is not None:
                    return
            self.status.setText("Gemeinsame Vorschau geschlossen. Keine Dateien geändert.")
        finally:
            if self._operation != "install_updates":
                discard_updates(batch)
                self.update_batch = None

    def _selected_addon_ids(self):
        names = []
        for index in self.table.selectionModel().selectedRows():
            item = self.table.item(index.row(), 0)
            if item and not self.table.isRowHidden(index.row()):
                names.append(item.data(Qt.UserRole) or item.text())
        return names

    def _selected_addon_id(self):
        row = self.table.currentRow()
        if not 0 <= row < self.table.rowCount() or self.table.isRowHidden(row):
            return None
        item = self.table.item(row, 0)
        return (item.data(Qt.UserRole) or item.text()) if item else None

    def current_target(self):
        index = self.installations.currentIndex()
        return self.candidates[index].addons_path if 0 <= index < len(self.candidates) else None

    def open_character_texts(self):
        index = self.installations.currentIndex()
        if self.thread is not None or not 0 <= index < len(self.candidates):
            return
        client_root = self.candidates[index].client_root
        if self.embedded:
            self.character_client_requested.emit(client_root)
        else:
            from character_texts_dialog import CharacterTextsDialog
            CharacterTextsDialog(client_root, self).exec()

    def edit_client_profile(self):
        target = self.current_target()
        if target is None or self.thread is not None:
            return
        installation = self.candidates[self.installations.currentIndex()]
        current = get_profile(installation.client_root)
        value, accepted = QInputDialog.getText(self, 'WoW-Interface-Profil',
            'Interface-Nummer aus dem Spiel (/dump select(4, GetBuildInfo())):',
            text=current.interface if current else '')
        if not accepted:
            return
        try:
            profile = save_profile(installation.client_root, value)
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, 'Profil nicht gespeichert', str(exc))
            return
        info = 'Kompatibilität für jedes AddOn separat prüfen'
        self.status.setText(f'Interface-Profil gespeichert: {profile.interface} ({profile.client_type}). {info}. Keine TOC verändert.')

    def preview_selected_toc(self):
        root = self.current_target()
        row = self.table.currentRow()
        if root is None or self.thread is not None or row < 0:
            return
        name = self._selected_addon_id()
        if name is None:
            return
        profile = get_profile(self.candidates[self.installations.currentIndex()].client_root)
        if profile is None:
            QMessageBox.information(self, 'TOC-Vorschau', 'Bitte zuerst das Interface-Profil speichern.')
            return
        toc_path = root / name / (name + '.toc')
        try:
            from wow_detection import _linked
            if _linked(toc_path) or _linked(toc_path.parent):
                raise ValueError('Verknüpfte AddOn-Dateien werden nicht gelesen.')
            original = toc_path.read_text(encoding='utf-8-sig')
            # Explicit approval here produces a string for display only, never a file write.
            updated = preview_toc(original, profile.interface, compatible=True)
        except (OSError, UnicodeError, ValueError) as exc:
            QMessageBox.warning(self, 'TOC-Vorschau', str(exc))
            return
        old_line = interface_line(original) or '?'
        new_line = interface_line(updated) or '?'
        QMessageBox.information(self, 'TOC-Vorschau, keine Installation',
            f'{name}\nAktuell: {old_line}\nVorgeschlagen: {new_line}\n\n'
            f'Kompatibilität: {compatibility(name, profile)}\n\n'
            'Dies ist nur eine Zeichenfolgen-Vorschau. Keine Datei wurde verändert. '
            'Ohne bestätigte Kompatibilität darf kein automatisches Update erfolgen.')

    def handle_missing(self):
        if self.thread is not None or self.current_target() is None:
            return
        if self.missing_batch is not None:
            batch = self.missing_batch
            if batch.target != self.current_target():
                discard_missing(batch)
                self.missing_batch = None
                self.missing_button.setText("AddOns auswählen und installieren…")
                QMessageBox.warning(self, "WoW-Installation gewechselt",
                    "Die vorbereiteten Pakete gehörten zu einer anderen Installation. Bitte neu vorbereiten.")
                return
            names = ", ".join(plan.name for plan in batch.plans)
            summary = (
                f"WoW-Installation: {batch.target.parent.parent}\n"
                f"Interface-Nummer: {batch.profile.interface}\n"
                f"Kanal: {batch.channel}\n"
                f"Neue AddOns: {len(batch.plans)}\n\n"
                f"{names}\n\n"
                "Nur fehlende RP-AddOns werden installiert. Bereits vorhandene "
                "AddOn-Ordner und Benutzertexte bleiben unverändert. "
                "Die Installation erstellt Wiederherstellungsinformationen.\n\n"
                "Achtung: Eine angepasste Interface-Nummer garantiert keine "
                "funktionale WoW-API-Kompatibilität. Fortfahren nur für "
                "einen ausdrücklich gewünschten Test."
            )
            dialog = QMessageBox(self)
            dialog.setWindowTitle("Gemeinsame Erstinstallation bestätigen")
            dialog.setIcon(QMessageBox.Warning)
            dialog.setText("Alle vorbereiteten RP-AddOns installieren?")
            dialog.setInformativeText(summary)
            dialog.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
            dialog.setDefaultButton(QMessageBox.No)
            dialog.button(QMessageBox.Yes).setText("Installieren")
            dialog.button(QMessageBox.No).setText("Abbrechen")
            if dialog.exec() == QMessageBox.Yes:
                self._start("install_missing", staging_target=batch)
            return

        installation = self.candidates[self.installations.currentIndex()]
        profile = get_profile(installation.client_root)
        if profile is None:
            QMessageBox.information(self, "Interface-Profil fehlt",
                "Bitte zuerst unter 'Interface-Profil…' die Nummer des WoW-Clients speichern.")
            return
        try:
            names = missing_names(self.current_target())
        except Exception as exc:
            QMessageBox.warning(self, "Erstinstallation nicht möglich", str(exc))
            return
        if not names:
            QMessageBox.information(self, "Keine fehlenden AddOns",
                "Alle im Katalog bekannten RP-AddOns sind bereits vorhanden.")
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("RP-AddOns auswählen")
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel(
            "Wähle die AddOns für diese WoW-Installation aus. "
            "Bestehende AddOns werden nicht verändert."))
        choices = QListWidget()
        for name in names:
            entry = self.catalog.get(name)
            item = QListWidgetItem(entry.title if entry else name)
            item.setData(Qt.UserRole, name)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Unchecked)
            choices.addItem(item)
        layout.addWidget(choices)
        controls = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        controls.button(QDialogButtonBox.Ok).setText("Auswahl vorbereiten")
        controls.accepted.connect(dialog.accept)
        controls.rejected.connect(dialog.reject)
        layout.addWidget(controls)
        if dialog.exec() != QDialog.Accepted:
            return
        selected = tuple(choices.item(i).data(Qt.UserRole)
                         for i in range(choices.count())
                         if choices.item(i).checkState() == Qt.Checked)
        if not selected:
            QMessageBox.information(self, "Keine Auswahl",
                "Bitte mindestens ein AddOn auswählen.")
            return
        if QMessageBox.question(self, "Downloads vorbereiten",
            f"{len(selected)} ausgewählte AddOns aus {self.channel.currentText()} "
            "herunterladen und sicher prüfen?\n\n"
            "WoW wird erst nach einer zweiten Bestätigung verändert.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        self._start("prepare_missing", staging_target=profile, selected_names=selected)

    def selected_staged(self):
        name = self._selected_addon_id()
        return self.staged_packages.get(name) if name else None

    def _choose_overwrites(self, plan):
        """Require affirmative per-file selection; unchecked means preserve."""
        dialog = QDialog(self)
        dialog.setWindowTitle("Update prüfen: lokale Änderungen und unbekannte Originale")
        dialog.resize(690, 430)
        layout = QVBoxLayout(dialog)
        explanation = QLabel(
            f"Unveränderte Originaldateien zur Aktualisierung: {len(plan.original_overwrites)}.\n"
            f"GitHub unterscheidet sich bei {len(plan.protected)} weiteren vorhandenen Dateien.\n\n"
            "Diese Dateien bleiben standardmäßig geschützt. Erforderliche Dateien müssen für ein vollständiges Update freigegeben oder vorab zusammengeführt werden. Markiere nur Dateien, "
            "deren lokale Fassung du bewusst durch die geprüfte GitHub-Fassung "
            "ersetzen möchtest. Eventuelle eigene Änderungen in diesen Dateien "
            "sind anschließend nur noch im automatischen Backup vorhanden.\n\n"
            "Ein vollständiges Backup wird vor der Änderung angelegt. "
            "Unmarkierte Dateien bleiben unverändert."
        )
        explanation.setWordWrap(True)
        layout.addWidget(explanation)
        choices = QListWidget(dialog)
        required = set(plan.pending_runtime_updates)
        for name in plan.protected:
            item = QListWidgetItem(name, choices)
            if name in required:
                item.setToolTip("Für den neuen Programmstand erforderlich")
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Unchecked)
        layout.addWidget(choices)
        select_required = QPushButton("Alle erforderlichen Dateien markieren")
        select_required.clicked.connect(lambda: [
            choices.item(i).setCheckState(Qt.Checked)
            for i in range(choices.count()) if choices.item(i).text() in required])
        layout.addWidget(select_required)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel, parent=dialog)
        buttons.button(QDialogButtonBox.Ok).setText("Auswahl übernehmen")
        buttons.button(QDialogButtonBox.Cancel).setText("Abbrechen")
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() != QDialog.Accepted:
            return None
        return tuple(
            sorted(choices.item(i).text() for i in range(choices.count())
                   if choices.item(i).checkState() == Qt.Checked)
        )

    def install_selected(self):
        package = self.selected_staged()
        target = self.current_target()
        if self.thread is not None or package is None or target is None:
            return
        profile = get_profile(self.candidates[self.installations.currentIndex()].client_root)
        if profile is None:
            QMessageBox.warning(self, "Interface-Profil fehlt",
                "Bitte zuerst das Interface-Profil der WoW-Installation speichern.")
            return
        warning = compatibility(package.name, profile)
        try:
            plan = preview_safe_install(
                package.name, package.directory, target, profile,
                upstream_hashes=package.file_hashes,
            )
        except Exception as exc:
            QMessageBox.warning(self, "Installation nicht möglich", str(exc))
            return
        if plan.protected:
            replacements = self._choose_overwrites(plan)
            if replacements is None:
                return
            if replacements:
                try:
                    approved_plan = preview_safe_install(
                        package.name, package.directory, target, profile,
                        approved_overwrites=replacements,
                        upstream_hashes=package.file_hashes,
                    )
                except Exception as exc:
                    QMessageBox.warning(self, "Aktualisierung nicht möglich", str(exc))
                    return
                if (approved_plan.source_hashes != plan.source_hashes
                        or approved_plan.target_hashes != plan.target_hashes):
                    QMessageBox.warning(
                        self, "Vorschau veraltet",
                        "Dateien wurden während der Auswahl geändert. "
                        "Bitte die Vorschau neu starten.",
                    )
                    return
                plan = approved_plan
        if plan.pending_runtime_updates:
            QMessageBox.warning(self, "Update nicht vollständig freigegeben",
                "Das AddOn bleibt unverändert. Folgende erforderliche Dateien sind noch geschützt:\n"
                + "\n".join(plan.pending_runtime_updates)
                + "\n\nEigene Änderungen zuerst sichern/zusammenführen oder bewusst zur Ersetzung freigeben.")
            return
        if not plan.new_files and not plan.toc_changed and not plan.approved_overwrites and not plan.original_overwrites:
            details = (
                f"Für {package.name} gibt es derzeit keine gefahrlos anwendbaren Änderungen.\n\n"
                f"Neue Dateien: 0\n"
                f"TOC nach Profilanpassung bereits identisch: {profile.interface}\n"
                f"Abweichende vorhandene Dateien (geschützt): {len(plan.protected)}\n\n"
                "Bereits vorhandene Programm- und Textdateien werden aus Sicherheitsgründen "
                "nicht automatisch überschrieben. Eine neue GitHub-Version kann deshalb "
                "vorliegen, obwohl hier kein sicheres Update möglich ist."
            )
            QMessageBox.information(self, "Keine Aktualisierung freigegeben", details)
            self.status.setText(f"{package.name}: keine sicheren Änderungen; vorhandene Dateien geschützt.")
            return
        summary = (
            f"AddOn: {package.name}\n"
            f"Ziel: {target / package.name}\n"
            f"Interface-Profil: {profile.interface}\n\n"
            "Geplante Änderungen\n"
            f"  • Neue Dateien: {len(plan.new_files)}\n"
            f"  • Geschützte abweichende Dateien: {len(plan.protected) - len(plan.approved_overwrites)}\n"
            f"  • Nachweislich unveränderte Originaldateien: {len(plan.original_overwrites)}\n"
            f"  • Ausdrücklich freigegebene Ersetzungen: {len(plan.approved_overwrites)}\n"
            f"  • TOC (Version/Dateiliste/Interface) aktualisieren: {'Ja' if plan.toc_changed else 'Nein'}\n\n"
            "Bestandsschutz\n"
            "  • Nicht ausgewählte, nicht erforderliche Dateien bleiben erhalten.\n"
            "  • Unveränderte Originale und freigegebene Dateien werden aktualisiert;\n"
            "    lokale Anpassungen dieser Dateien bleiben nur im Backup.\n"
            "  • Die geprüfte GitHub-TOC ersetzt die bisherige TOC vollständig;\n"
            "    nur die Interface-Nummer wird an dieses WoW-Profil angepasst.\n"
            "  • Eigene TOC-Anpassungen bleiben im Backup erhalten.\n"
            "  • Der bisherige AddOn-Ordner wird vorab gesichert.\n\n"
            f"Kompatibilität: {warning}\n"
            "Eine passende Interface-Nummer garantiert keine WoW-API-Kompatibilität.\n"
            "Bitte nur fortfahren, wenn du die Installation mit diesem Client testen möchtest."
        )
        dialog = QMessageBox(self)
        dialog.setWindowTitle("AddOn-Installation prüfen")
        dialog.setIcon(QMessageBox.Warning)
        dialog.setText(f"Installation von {package.name} bestätigen?")
        dialog.setInformativeText(summary)
        dialog.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        dialog.setDefaultButton(QMessageBox.No)
        dialog.button(QMessageBox.Yes).setText("Installieren")
        dialog.button(QMessageBox.No).setText("Abbrechen")
        dialog.setMinimumWidth(630)
        if dialog.exec() != QMessageBox.Yes:
            return
        self._start("install", staging_target=(plan, profile))

    def update_selected(self):
        """Sequentially review and update all selected installed addons."""
        target = self.current_target()
        if self.thread is not None or target is None:
            return
        names = [name for name in self._selected_addon_ids()
                 if name in self.installed and self.installed[name].state == "Installiert"]
        if not names:
            return
        # No user files are modified until the standard install confirmation.
        dialog = QMessageBox(self)
        dialog.setWindowTitle("Updates herunterladen")
        dialog.setIcon(QMessageBox.Question)
        dialog.setText(
            f"{len(names)} ausgewählte AddOn(s) aus {self.channel.currentText()} "
            "nacheinander herunterladen und prüfen?\n\n"
            "Jedes AddOn erhält eine eigene Änderungsvorschau. "
            "Lokal geänderte oder nicht verifizierte Dateien bleiben geschützt; jede Ersetzung ohne Referenz "
            "muss ausdrücklich bestätigt werden. WoW-Dateien werden erst "
            "nach der jeweiligen Installationsbestätigung geändert."
        )
        dialog.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        dialog.setDefaultButton(QMessageBox.No)
        dialog.button(QMessageBox.Yes).setText("Updates prüfen")
        dialog.button(QMessageBox.No).setText("Abbrechen")
        if dialog.exec() != QMessageBox.Yes:
            return
        self._update_queue = list(names)
        self._batch_update_target = target
        self._advance_update_queue()

    def _advance_update_queue(self):
        """Stage the next queued addon only when no worker is running."""
        if self.thread is not None:
            return
        if not self._update_queue or self.current_target() != self._batch_update_target:
            finished_target = self._batch_update_target
            self._update_queue = []
            self._batch_update_target = None
            if finished_target is not None and self.current_target() == finished_target:
                self.select_installation()
            else:
                self._set_busy(False)
            return
        name = self._update_queue.pop(0)
        self._guided_update_name = name
        self._guided_update_target = self._batch_update_target
        destination = Path(tempfile.gettempdir()) / (
            "rptextstudio-" + name + "-" + uuid4().hex)
        self.status.setText(f"Update vorbereiten: {name}")
        self._start("stage", name=name, staging_target=destination)

    def stage_selected(self):
        if self.thread is not None:
            return
        row = self.table.currentRow()
        if not 0 <= row < self.table.rowCount():
            return
        name = self._selected_addon_id()
        if name is None:
            return
        channel = self.channel.currentData()
        # Use a private temporary staging location, never a WoW directory.
        destination = Path(tempfile.gettempdir()) / ("rptextstudio-" + name + "-" + uuid4().hex)
        if QMessageBox.question(self, "AddOn sicher vorbereiten",
            f"{name} aus dem GitHub-Kanal {channel} herunterladen und prüfen?\n\n"
            "Das Paket wird in einem temporären Ordner vorbereitet. "
            "Deine WoW-AddOns bleiben bis zur ausdrücklichen Installationsbestätigung unverändert.") != QMessageBox.Yes:
            return
        self._start("stage", name=name, staging_target=destination)

    def _start(self, operation, *, name=None, staging_target=None, selected_names=None):
        if self.thread is not None:
            return
        target = self.current_target()
        if operation != "discover" and target is None:
            return
        self._set_busy(True)
        self.status.setText("Prüfung läuft …")
        self._operation = operation
        self.thread = QThread(self)
        self.worker = UserScanWorker(operation, target, self.channel.currentData(), name,
                                     staging_target, selected_names)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.done.connect(self._on_done)
        self.worker.failed.connect(self._failed)
        self.worker.progress.connect(self.status.setText)
        self.worker.done.connect(self.thread.quit)
        self.worker.failed.connect(self.thread.quit)
        self.thread.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self._cleanup)
        self.thread.start()

    @Slot(object)
    def _on_done(self, results):
        self._reviewing = True
        try:
            self._done(self._operation, results)
        finally:
            self._reviewing = False
            if self._cleanup_pending:
                self._cleanup_pending = False
                self._cleanup()

    def _done(self, operation, results):
        if operation == "discover":
            if self.missing_batch is not None:
                discard_missing(self.missing_batch)
                self.missing_batch = None
                self.missing_button.setText("AddOns auswählen und installieren…")
            self.staged_packages.clear()
            index = self.installations.currentIndex()
            previous = self.candidates[index].client_root if 0 <= index < len(self.candidates) else None
            preferred = self._preferred_client or previous
            self._preferred_client = None
            self.candidates = [x for x in results if x.verified]
            self.installed.clear()
            self.version_checks.clear()
            self._local_read = False
            self.table.setRowCount(0)
            self.installations.blockSignals(True)
            self.installations.clear()
            for found in self.candidates:
                self.installations.addItem(f"{found.display_name} · {found.client_root}")
            chosen = next((i for i, item in enumerate(self.candidates) if item.client_root == preferred), -1)
            if chosen < 0 and not self.embedded and self.candidates and preferred is None:
                chosen = 0  # legacy modal behaviour
            self.installations.setCurrentIndex(chosen)
            self.installations.blockSignals(False)
            self._reset_filter()
            if self.candidates:
                self.status.setText(f"{len(self.candidates)} WoW-Installation(en) erkannt. Bitte gewünschtes Ziel auswählen.")
            else:
                self.status.setText("Keine verifizierte Installation gefunden. Über 'Pfad wählen…' einen lokalen Client suchen; für AddOn-Änderungen muss er eindeutig erkannt werden.")
        elif operation == "local":
            self.version_checks.clear()
            self.installed = {x.name: x for x in results}
            self._local_read = True
            self.table.setRowCount(len(results))
            for i, entry in enumerate(results):
                catalog_entry = self.catalog.get(entry.name)
                display_name = catalog_entry.title if catalog_entry else entry.name
                for j, value in enumerate((display_name, entry.version or "—", entry.interface or "—",
                                          "Noch nicht geprüft", entry.state + (": " + entry.integrity if entry.integrity else ""))):
                    item = QTableWidgetItem(value)
                    if j == 0:
                        item.setData(Qt.UserRole, entry.name)
                        if catalog_entry:
                            item.setToolTip(catalog_entry.description or catalog_entry.repository)
                    self.table.setItem(i, j, item)
            self.table.resizeRowsToContents()
            self._filter_rows()
            self.status.setText("Lokale RP-AddOns eingelesen. Keine Änderungen vorgenommen.")
        elif operation == "prepare_missing":
            self.missing_batch = results
            self.missing_button.setText("Ausgewählte AddOns jetzt installieren…")
            self.status.setText(f"{len(results.plans)} RP-AddOns geprüft und bereitgestellt. Installation noch nicht gestartet.")
            QMessageBox.information(self, "Pakete bereit",
                f"{len(results.plans)} fehlende RP-AddOns wurden außerhalb von WoW heruntergeladen "
                "und geprüft. Mit 'Ausgewählte AddOns jetzt installieren…' kann die "
                "gemeinsame Installationsvorschau geöffnet werden.")
        elif operation == "install_missing":
            count = len(results)
            if self.missing_batch is not None:
                discard_missing(self.missing_batch)
                self.missing_batch = None
            self.missing_button.setText("AddOns auswählen und installieren…")
            self.status.setText(f"{count} RP-AddOns installiert.")
            QMessageBox.information(self, "Erstinstallation abgeschlossen",
                f"{count} RP-AddOns wurden installiert. Vorhandene AddOns blieben unverändert. "
                "Wiederherstellungsdaten liegen im AddOns-Backup-Verzeichnis.")
            self._scan_after_cleanup = True
        elif operation == "prepare_updates":
            self.update_batch = results
            self.status.setText(f"{len(results.ready)} konfliktfreie Updates vorbereitet.")
        elif operation == "install_updates":
            batch = self.update_batch
            skipped = len(batch.entries) - len(results) if batch else 0
            if batch:
                discard_updates(batch)
                self.update_batch = None
            self.status.setText(f"{len(results)} aktualisiert, {skipped} unverändert.")
            self._batch_result = (results, skipped)
            self._scan_after_cleanup = True
        elif operation == "stage":
            self.staged_packages[results.name] = results
            guided = self._guided_update_name == results.name
            guided_target = self._guided_update_target if guided else None
            self._guided_update_name = None
            self._guided_update_target = None
            self.status.setText(f"Paket vorbereitet: {results.directory}")
            if guided:
                # Reuse the existing protected-file selection and explicit approval.
                # The worker still exists until _cleanup; schedule a UI continuation.
                from PySide6.QtCore import QTimer
                QTimer.singleShot(0, lambda: self._review_guided_update(results.name, guided_target))
            else:
                QMessageBox.information(self, "Paket geprüft und bereitgestellt",
                    f"{results.name} {results.version} wurde ohne Installation vorbereitet.\n"
                    f"Commit: {results.commit}\nSHA-256 (Archiv): {results.archive_sha256}\n"
                    f"Dateien: {results.files}\nZiel: {results.directory}")
        elif operation == "install":
            backup_path = Path(results)
            self.status.setText("AddOn installiert. Sicherung erstellt.")
            dialog = QMessageBox(self)
            dialog.setWindowTitle("Installation erfolgreich")
            dialog.setIcon(QMessageBox.Information)
            dialog.setText("Das AddOn wurde erfolgreich installiert.")
            dialog.setInformativeText(
                "Der vorherige AddOn-Stand wurde gesichert.\n"
                "Du kannst ihn bei Bedarf über die Backup-Wiederherstellung zurückholen.\n\n"
                f"Sicherung: {backup_path.name}"
            )
            dialog.setDetailedText(str(backup_path))
            open_button = dialog.addButton("Backup-Ordner öffnen", QMessageBox.ActionRole)
            dialog.addButton("Schließen", QMessageBox.RejectRole)
            dialog.exec()
            self._scan_after_cleanup = True
            if dialog.clickedButton() is open_button:
                from PySide6.QtCore import QUrl
                from PySide6.QtGui import QDesktopServices
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(backup_path)))
        elif operation == "github":
            self.version_checks = {row.name: row for row in results}
            for i in range(self.table.rowCount()):
                item = self.table.item(i, 0)
                row = self.version_checks.get(item.data(Qt.UserRole) or item.text()) if item else None
                if row is not None:
                    self.table.setItem(i, 3, QTableWidgetItem(row.available or "—"))
                    entry = self.installed.get(row.name)
                    integrity = entry.integrity if entry else ""
                    detail = row.status + ": " + row.detail
                    if integrity:
                        detail += "\nLokale Integrität: " + integrity
                    status_item = QTableWidgetItem(detail)
                    status_item.setToolTip(detail)
                    self.table.setItem(i, 4, status_item)
            self.table.resizeRowsToContents()
            available = sum(row.status == "Update verfügbar" for row in results)
            self._filter_rows()
            self.status.setText(f"Versionsvergleich abgeschlossen: {available} Updates verfügbar. "
                                "Für gemeinsame Prüfung verfügbare Updates markieren.")
        if operation == "discover" and self.current_target() is not None:
            self._scan_after_cleanup = True

    def _review_guided_update(self, name, target):
        if not self.isVisible() or self.current_target() != target:
            # Abort a stale review, never carry its queue into a different client.
            self._update_queue.clear()
            self._advance_update_queue()
            return
        if self.thread is not None:
            from PySide6.QtCore import QTimer
            QTimer.singleShot(100, lambda: self._review_guided_update(name, target))
            return
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item and (item.data(Qt.UserRole) or item.text()) == name:
                if self.table.isRowHidden(row):
                    self._reset_filter()
                self.table.setCurrentCell(row, 0)
                self.table.selectRow(row)
                self._batch_waiting_install = True
                self.install_selected()
                if self.thread is None:
                    self._batch_waiting_install = False
                    from PySide6.QtCore import QTimer
                    QTimer.singleShot(0, self._advance_update_queue)
                return
        self._advance_update_queue()

    @Slot(str)
    def _failed(self, message):
        self._reviewing = True
        try:
            self._handle_failed(message)
        finally:
            self._reviewing = False
            if self._cleanup_pending:
                self._cleanup_pending = False
                self._cleanup()

    def _handle_failed(self, message):
        if self._operation in ("prepare_updates", "install_updates"):
            if self.update_batch is not None:
                discard_updates(self.update_batch)
                self.update_batch = None
            self.status.setText("Gemeinsames Update fehlgeschlagen: " + message)
            self._batch_error = message
            self._scan_after_cleanup = self._operation == "install_updates"
            return
        self._guided_update_name = None
        self._guided_update_target = None
        refresh_batch = (self._batch_update_target is not None
                         and self.current_target() == self._batch_update_target)
        if refresh_batch:
            self._scan_after_cleanup = True
        self._update_queue = []
        self._batch_update_target = None
        self._batch_waiting_install = False
        self.status.setText("Prüfung fehlgeschlagen: " + message)
        if refresh_batch:
            QMessageBox.warning(self, "Prüfung fehlgeschlagen", message)

    @Slot()
    def _cleanup(self):
        if self._reviewing:
            self._cleanup_pending = True
            return
        review_batch = self._operation == "prepare_updates" and self.update_batch is not None
        completed_install = self._operation == "install" and self._batch_waiting_install
        if self.thread:
            # finished can arrive before worker-thread deferred deletion completes.
            self.thread.wait()
            self.thread.deleteLater()
        self.thread = None
        self.worker = None
        self._operation = None
        self._set_busy(False)
        if review_batch:
            self._review_batch_update()
            self._set_busy(self.thread is not None)
            return
        # Show completion/error only once the worker has finished. Opening a
        # modal dialog inside _done/_failed would create a nested event loop.
        if self._batch_result is not None:
            self._reviewing = True
            results, skipped = self._batch_result
            self._batch_result = None
            dialog = QMessageBox(self)
            dialog.setWindowTitle("Gemeinsames Update abgeschlossen")
            dialog.setIcon(QMessageBox.Information)
            dialog.setText(f"{len(results)} aktualisiert, {skipped} unverändert.")
            dialog.setInformativeText("Die vorherigen AddOn-Stände wurden gesichert. "
                                      "Übersprungene AddOns und SavedVariables blieben unverändert.")
            dialog.setDetailedText("\n".join(str(path) for path in results))
            dialog.addButton("Schließen", QMessageBox.AcceptRole)
            try:
                dialog.exec()
            finally:
                self._reviewing = False
        if self._batch_error is not None:
            message, self._batch_error = self._batch_error, None
            self._reviewing = True
            try:
                QMessageBox.warning(self, "Gemeinsames Update fehlgeschlagen", message)
            finally:
                self._reviewing = False
        if completed_install:
            self._scan_after_cleanup = False  # Batch scan once after last addon.
            self._batch_waiting_install = False
            from PySide6.QtCore import QTimer
            QTimer.singleShot(0, self._advance_update_queue)
        if self._scan_after_cleanup:
            self._scan_after_cleanup = False
            self.select_installation()
        self._set_busy(self.thread is not None)

    def select_installation(self, *_):
        if self.thread is not None:
            return
        if self.missing_batch is not None and self.missing_batch.target != self.current_target():
            discard_missing(self.missing_batch)
            self.missing_batch = None
            self.missing_button.setText("AddOns auswählen und installieren…")
        self.version_checks.clear()
        self.installed.clear()
        self._local_read = False
        self.table.setRowCount(0)
        self._reset_filter()
        if self.current_target() is not None:
            self._start("local")
        else:
            self.status.setText("Bitte eine WoW-Installation auswählen.")


class UserAddonManagerDialog(QDialog):
    """Traditional modal entry; embeds the same panel and protection paths."""
    def __init__(self, parent=None, *, auto_discover=True):
        super().__init__(parent)
        self.setWindowTitle("RP Text Studio · AddOn-Verwaltung (Anwender)")
        self.resize(1080, 660)
        layout = QVBoxLayout(self)
        self.panel = UserAddonManagerPanel(self, auto_discover=False)
        layout.addWidget(self.panel, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.panel.busy_changed.connect(lambda busy: buttons.setEnabled(not busy))
        if auto_discover:
            self.panel.activate()

    def reject(self):
        if not self.panel.can_leave():
            return
        self.panel.discard_prepared()
        super().reject()

    def closeEvent(self, event):
        if not self.panel.can_leave():
            event.ignore()
            return
        super().closeEvent(event)
