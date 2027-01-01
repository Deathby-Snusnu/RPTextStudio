"""U07: task-oriented access to existing, reviewed offline transfer workflows."""
from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QGroupBox, QHBoxLayout, QPushButton,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from character_backup_overview import inspect_backups
from workspace_layout import WorkspaceTable, fit_workspace_columns
from character_overview import plain_label
from character_texts import ADDONS, CharacterDataError, discover_characters


class BackupPage(QWidget):
    def __init__(self, panel):
        super().__init__(panel)
        self.panel = panel
        self.character = None
        self.addon = ""
        self.entries = ()
        self.target_ready = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.setAccessibleName("Sichern und übertragen")
        heading = plain_label("Sichern und übertragen")
        font = heading.font()
        font.setBold(True)
        font.setPointSizeF(max(13, font.pointSizeF() * 1.35))
        heading.setFont(font)
        layout.addWidget(heading)
        self.identity = plain_label()
        layout.addWidget(self.identity)

        package = QGroupBox("Charakterpaket · alle unterstützten AddOns")
        package_layout = QVBoxLayout(package)
        package_layout.addWidget(plain_label(
            "Profil, Bezugspersonen, persönliche Sprachpools, belegte Priorität und Ausgabesprache "
            "als auswählbare JSON-Bestandteile sichern oder auf den gewählten Zielcharakter übertragen. "
            "Kein vollständiges WoW-Backup; keine Zugangsdaten, Konto-/Pfadbindungen oder Altbestand. "
            "RP-Namen, Lore und Beziehungen können persönliche Informationen enthalten."))
        buttons = QHBoxLayout()
        self.package_export = QPushButton("Charakterpaket exportieren…")
        self.package_import = QPushButton("Charakterpaket importieren…")
        buttons.addWidget(self.package_export)
        buttons.addWidget(self.package_import)
        buttons.addStretch(1)
        package_layout.addLayout(buttons)
        layout.addWidget(package)

        collection = QGroupBox("Textsammlung · ausgewähltes AddOn")
        collection_layout = QVBoxLayout(collection)
        self.collection_status = plain_label()
        collection_layout.addWidget(self.collection_status)
        collection_layout.addWidget(plain_label(
            "Nur lokalisierte persönliche Textpools aller drei Sprachen. Beim Import werden "
            "standardmäßig nur fehlende Pools ergänzt; passende vorhandene Pools können ausdrücklich ersetzt werden. "
            "Profil, Priorität und sonstige Einstellungen bleiben unverändert."))
        buttons = QHBoxLayout()
        self.collection_export = QPushButton("Textsammlung exportieren…")
        self.collection_import = QPushButton("Textsammlung importieren…")
        buttons.addWidget(self.collection_export)
        buttons.addWidget(self.collection_import)
        buttons.addStretch(1)
        collection_layout.addLayout(buttons)
        layout.addWidget(collection)

        backups = QGroupBox("Lokale Sicherungen · ausgewähltes AddOn")
        backup_layout = QVBoxLayout(backups)
        self.backup_status = plain_label()
        backup_layout.addWidget(self.backup_status)
        self.table = WorkspaceTable(0, 3)
        self.table.setAccessibleName("Lokale RPTextStudio-Sicherungen")
        self.table.setHorizontalHeaderLabels(("Geändert (lokal)", "Größe (Bytes)", "Sicherungsdatei"))
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.horizontalHeader().setStretchLastSection(True)
        backup_layout.addWidget(self.table, 1)
        backup_layout.addWidget(plain_label(
            "Wiederherstellung ersetzt nur den lokalisierten persönlichen Textbestand anhand "
            "der ausgewählten Sicherung. Neuere Pools können dabei entfernt werden. Andere "
            "SavedVariables bleiben unverändert. Jede Änderung erfordert eine Vorschau, "
            "Bestätigung, geschlossene WoW-Clients und eine neue Sicherung."))
        self.restore = QPushButton("Ausgewählte Sicherung prüfen und wiederherstellen…")
        backup_layout.addWidget(self.restore, alignment=Qt.AlignLeft)
        layout.addWidget(backups, 1)
        self.notice = plain_label()
        layout.addWidget(self.notice)
        self.package_export.clicked.connect(lambda: self.open_package("export"))
        self.package_import.clicked.connect(lambda: self.open_package("import"))
        self.collection_export.clicked.connect(lambda: self.open_collection("export"))
        self.collection_import.clicked.connect(lambda: self.open_collection("import"))
        self.restore.clicked.connect(self.restore_selected)
        self.table.itemSelectionChanged.connect(self.update_actions)
        self.update_actions()

    def refresh(self):
        index = self.panel.character.currentIndex()
        self.character = self.panel.characters[index] if 0 <= index < len(self.panel.characters) else None
        self.addon = self.panel.addon.currentText()
        self.target_ready = bool(self.character is not None and self.addon in ADDONS
                                 and self.panel.inventory is not None and self.panel.snapshot is not None)
        self.notice.clear()
        if self.character is None:
            self.identity.setText("Wähle zuerst einen Charakter (Account und Realm beachten).")
        else:
            c = self.character
            self.identity.setText(f"Quelle/Ziel: {c.name} – {c.realm} ({c.account})")
        if self.character is None or self.addon not in ADDONS:
            self.collection_status.setText("Charakter und AddOn auswählen.")
        elif not self.target_ready:
            self.collection_status.setText(f"{self.addon}: Keine sicher eingelesene Zieldatei. "
                                           "Sammlung und Wiederherstellung sind gesperrt; "
                                           "RPTextStudio legt keine neue SavedVariables-Datei an.")
        else:
            self.collection_status.setText(f"{self.addon}: Lokale Datei eingelesen. "
                                           "Inhalt wird vor Export oder Übernahme erneut geprüft.")
        self.entries = ()
        note = "Charakter und AddOn auswählen."
        if self.character is not None and self.addon in ADDONS:
            try:
                self.entries = inspect_backups(self.character, self.addon)
                note = (f"{len(self.entries)} lokale RPTextStudio-Sicherung(en). "
                        "Dateiinhalte wurden noch nicht geprüft." if self.entries else
                        "Keine RPTextStudio-Sicherungen im ausgewählten Charakterordner gefunden.")
            except (OSError, ValueError, OverflowError) as exc:
                note = f"Sicherungen nicht sicher auflistbar: {exc}"
        self.table.blockSignals(True)
        try:
            self.table.clearSelection()
            self.table.setRowCount(0)
            self.table.setRowCount(len(self.entries))
            for i, entry in enumerate(self.entries):
                try:
                    date = datetime.fromtimestamp(entry.modified_ns / 1e9).strftime("%Y-%m-%d %H:%M:%S")
                except (OSError, ValueError, OverflowError):
                    date = "Unbekannt"
                for col, value in enumerate((date, str(entry.size), entry.name)):
                    item = QTableWidgetItem(value)
                    item.setToolTip(value)
                    self.table.setItem(i, col, item)
            fit_workspace_columns(self.table)
            self.table.updateGeometry()
        finally:
            self.table.blockSignals(False)
        self.backup_status.setText(note)
        self.update_actions()

    def selected_entry(self):
        i = self.table.currentRow()
        return self.entries[i] if self.table.selectedItems() and 0 <= i < len(self.entries) else None

    def update_actions(self, *_):
        self.package_export.setEnabled(self.character is not None)
        self.package_import.setEnabled(self.character is not None)
        self.collection_export.setEnabled(self.target_ready)
        self.collection_import.setEnabled(self.target_ready)
        self.restore.setEnabled(self.target_ready and self.selected_entry() is not None)

    def verify_character(self):
        index = self.panel.character.currentIndex()
        if (self.character is None or not 0 <= index < len(self.panel.characters)
                or self.panel.characters[index] != self.character):
            return False
        try:
            if self.character in discover_characters(self.panel.client_root):
                return True
        except (OSError, CharacterDataError):
            pass
        self.panel.reload()
        self.notice.setText("Der ausgewählte Charakter ist nicht mehr sicher verfügbar. Bitte erneut auswählen.")
        return False

    def open_package(self, mode):
        if self.verify_character():
            self.panel.open_package(initial=mode)

    def open_collection(self, mode):
        if not self.target_ready or not self.verify_character() or self.panel.addon.currentText() != self.addon:
            return
        (self.panel.export_collection if mode == "export" else self.panel.import_collection)()

    def restore_selected(self):
        entry = self.selected_entry()
        if (entry is None or not self.target_ready or not self.verify_character()
                or self.panel.addon.currentText() != self.addon):
            return
        try:
            fresh = inspect_backups(self.character, self.addon)
            if fresh != self.entries:
                raise CharacterDataError("Sicherungsbestand wurde geändert.")
        except (OSError, ValueError):
            self.panel.load_inventory()
            self.notice.setText("Sicherungen wurden geändert oder sind nicht sicher lesbar. Bitte erneut auswählen.")
            return
        self.panel.restore_collection(backup_name=entry.name)
