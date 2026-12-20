"""Character-specific personal RP inventory and reviewed localized edits."""
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout,
    QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout,
)

from character_texts import (
    ADDONS, LOCALES, LEGACY, CharacterDataError, discover_characters,
    read_personal_bytes, inventory_from_bytes,
)
from character_text_edit import prepare_edit, apply_edit, suggest_keys
from character_text_edit_dialog import PoolEditDialog, PoolReviewDialog


class CharacterTextsDialog(QDialog):
    def __init__(self, client_root: Path, parent=None):
        super().__init__(parent)
        self.client_root = Path(client_root)
        self.characters = ()
        self.inventory = None
        self.snapshot = None
        self.visible_pools = []
        self.setWindowTitle("Persönliche RP-Texte · Charaktere")
        self.resize(930, 650)
        layout = QVBoxLayout(self)
        intro = QLabel("Persönliche RP-Texte für den ausgewählten Charakter. "
                       "Vor dem Speichern alle WoW-Clients vollständig beenden. "
                       "Sprachunabhängiger Altbestand bleibt schreibgeschützt.")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        location = QLabel(str(self.client_root))
        location.setTextFormat(Qt.PlainText)
        location.setWordWrap(True)
        layout.addWidget(location)
        controls = QHBoxLayout()
        controls.addWidget(QLabel("Charakter:"))
        self.character = QComboBox()
        controls.addWidget(self.character, 2)
        controls.addWidget(QLabel("AddOn:"))
        self.addon = QComboBox()
        self.addon.addItems(ADDONS)
        controls.addWidget(self.addon, 1)
        self.reload_button = QPushButton("Neu einlesen")
        controls.addWidget(self.reload_button)
        layout.addLayout(controls)
        filters = QHBoxLayout()
        filters.addWidget(QLabel("Sprache:"))
        self.locale = QComboBox()
        self.locale.addItem("Alle", "")
        for locale in (*LOCALES, LEGACY):
            self.locale.addItem(locale, locale)
        filters.addWidget(self.locale)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Textschlüssel oder RP-Text suchen")
        filters.addWidget(self.search, 1)
        layout.addLayout(filters)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(("Sprache", "Schlüssel", "Kontext", "Texte"))
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table, 2)
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setPlaceholderText("Textpool auswählen")
        layout.addWidget(self.preview, 2)
        actions = QHBoxLayout()
        self.add_button = QPushButton("Textpool anlegen…")
        self.edit_button = QPushButton("Textpool bearbeiten…")
        self.delete_button = QPushButton("Textpool löschen…")
        for button in (self.add_button, self.edit_button, self.delete_button):
            button.setEnabled(False)
            actions.addWidget(button)
        actions.addStretch(1)
        self.add_button.clicked.connect(self.create_pool)
        self.edit_button.clicked.connect(self.edit_pool)
        self.delete_button.clicked.connect(self.delete_pool)
        layout.addLayout(actions)
        self.status = QLabel()
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.character.currentIndexChanged.connect(self.load_inventory)
        self.addon.currentIndexChanged.connect(self.load_inventory)
        self.locale.currentIndexChanged.connect(self.refresh_table)
        self.search.textChanged.connect(self.refresh_table)
        self.table.itemSelectionChanged.connect(self.show_pool)
        self.reload_button.clicked.connect(self.reload)
        self.reload()

    def reload(self):
        index = self.character.currentIndex()
        previous = self.characters[index] if 0 <= index < len(self.characters) else None
        self.character.blockSignals(True)
        self.character.clear()
        try:
            self.characters = discover_characters(self.client_root)
            for character in self.characters:
                self.character.addItem(f"{character.name} – {character.realm} ({character.account})")
            if previous in self.characters:
                self.character.setCurrentIndex(self.characters.index(previous))
        except (OSError, CharacterDataError) as exc:
            self.characters = ()
            self.inventory = None
            self.snapshot = None
            self.refresh_table()
            self.status.setText(f"Charaktersuche fehlgeschlagen: {exc}")
            return
        finally:
            self.character.blockSignals(False)
        self.load_inventory()

    def load_inventory(self, *_):
        self.inventory = None
        self.snapshot = None
        index = self.character.currentIndex()
        if not 0 <= index < len(self.characters):
            self.refresh_table()
            self.status.setText("Keine Charakterordner mit SavedVariables in diesem Client gefunden.")
            return
        try:
            raw = read_personal_bytes(self.characters[index], self.addon.currentText())
            self.inventory = inventory_from_bytes(raw, self.addon.currentText())
            self.snapshot = raw
        except (OSError, CharacterDataError) as exc:
            self.refresh_table()
            self.status.setText(f"Datei nicht ausgewertet: {exc}")
            return
        self.refresh_table()

    def refresh_table(self, *_):
        self.preview.clear()
        self.table.clearSelection()
        self.table.setRowCount(0)
        self.visible_pools = []
        self.add_button.setEnabled(self.snapshot is not None and self.inventory is not None)
        self.edit_button.setEnabled(False)
        self.delete_button.setEnabled(False)
        if self.inventory is None:
            return
        if not self.inventory.present:
            self.status.setText("Keine persönliche SavedVariables-Datei dieses AddOns vorhanden.")
            return
        locale = self.locale.currentData()
        search = self.search.text().casefold().strip()
        self.visible_pools = [
            p for p in self.inventory.pools
            if (not locale or p.locale == locale) and
            (not search or search in p.key.casefold() or
             any(search in line.casefold() for line in p.entries))
        ]
        self.table.setRowCount(len(self.visible_pools))
        for row, pool in enumerate(self.visible_pools):
            for col, value in enumerate((pool.locale, pool.key, pool.context, str(len(pool.entries)))):
                self.table.setItem(row, col, QTableWidgetItem(value))
        self.table.resizeColumnsToContents()
        total = len(self.inventory.pools)
        summary = f"{len(self.visible_pools)} von {total} persönlichen Textpools."
        if not total and not self.inventory.warnings:
            summary += " Keine persönlichen Texte in dieser Datei gespeichert."
        elif not total:
            summary += " Keine unterstützten persönlichen Textpools auswertbar."
        if self.inventory.warnings:
            summary += f" {len(self.inventory.warnings)} Hinweise: " + "; ".join(self.inventory.warnings[:3])
        self.status.setText(summary)

    def selected_pool(self):
        row = self.table.currentRow()
        if not self.table.selectedItems() or not 0 <= row < len(self.visible_pools):
            return None
        return self.visible_pools[row]

    def show_pool(self):
        pool = self.selected_pool()
        editable = pool is not None and pool.locale in LOCALES and self.snapshot is not None
        self.edit_button.setEnabled(editable)
        self.delete_button.setEnabled(editable)
        self.preview.setPlainText("\n".join(pool.entries) if pool else "")

    def create_pool(self):
        self.open_editor(None)

    def edit_pool(self):
        pool = self.selected_pool()
        if pool is not None and pool.locale in LOCALES:
            self.open_editor(pool)

    def open_editor(self, pool):
        index = self.character.currentIndex()
        if self.snapshot is None or not 0 <= index < len(self.characters):
            return
        character = self.characters[index]
        addon = self.addon.currentText()
        keys = suggest_keys(character, addon, (p.key for p in self.inventory.pools))
        locale = self.locale.currentData()
        dialog = PoolEditDialog(pool=pool, keys=keys, default_locale=locale if locale in LOCALES else "deDE",
                                parent=self)
        if not dialog.exec():
            return
        entries = tuple(dialog.entries.toPlainText().splitlines())
        if not entries:
            QMessageBox.warning(self, "Persönliche RP-Texte",
                                "Bitte mindestens einen Text eingeben oder den separaten Löschvorgang nutzen.")
            return
        self.review_edit(character, addon, dialog.locale.currentText(), dialog.key.currentText().strip(),
                         dialog.context.currentText(), entries, create_only=pool is None)

    def delete_pool(self):
        pool = self.selected_pool()
        index = self.character.currentIndex()
        if pool is not None and pool.locale in LOCALES and 0 <= index < len(self.characters):
            self.review_edit(self.characters[index], self.addon.currentText(), pool.locale,
                             pool.key, pool.context, ())

    def review_edit(self, character, addon, locale, key, context, entries, *, create_only=False):
        try:
            plan = prepare_edit(character, addon, locale, key, context, self.snapshot,
                                entries, create_only=create_only)
            if not plan.changed:
                QMessageBox.information(self, "Persönliche RP-Texte", "Keine Änderung.")
                return
            review = PoolReviewDialog(plan, self)
            if not review.exec():
                return
            backup = apply_edit(plan, confirmed_closed=review.closed.isChecked())
        except (OSError, CharacterDataError) as exc:
            QMessageBox.warning(self, "Persönliche RP-Texte", str(exc))
            return
        self.load_inventory()
        QMessageBox.information(self, "Persönliche RP-Texte", f"Textpool gespeichert. Sicherung: {backup}")
