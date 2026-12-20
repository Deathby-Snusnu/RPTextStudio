"""Read-only character and personal RP pool browser for the selected WoW client."""
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout,
    QLabel, QLineEdit, QPlainTextEdit, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout,
)

from character_texts import (
    ADDONS, LOCALES, LEGACY, CharacterDataError, discover_characters,
    read_personal_texts,
)


class CharacterTextsDialog(QDialog):
    def __init__(self, client_root: Path, parent=None):
        super().__init__(parent)
        self.client_root = Path(client_root)
        self.characters = ()
        self.inventory = None
        self.visible_pools = []
        self.setWindowTitle("Persönliche RP-Texte · Charaktere")
        self.resize(930, 650)
        layout = QVBoxLayout(self)
        intro = QLabel("Schreibgeschützte Ansicht der zuletzt auf Festplatte gespeicherten "
                       "Texte. Nach Logout /reload oder Spielende erneut einlesen.")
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
            self.refresh_table()
            self.status.setText(f"Charaktersuche fehlgeschlagen: {exc}")
            return
        finally:
            self.character.blockSignals(False)
        self.load_inventory()

    def load_inventory(self, *_):
        self.inventory = None
        index = self.character.currentIndex()
        if not 0 <= index < len(self.characters):
            self.refresh_table()
            self.status.setText("Keine Charakterordner mit SavedVariables in diesem Client gefunden.")
            return
        try:
            self.inventory = read_personal_texts(self.characters[index], self.addon.currentText())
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

    def show_pool(self):
        row = self.table.currentRow()
        if not self.table.selectedItems() or not 0 <= row < len(self.visible_pools):
            self.preview.clear()
            return
        self.preview.setPlainText("\n".join(self.visible_pools[row].entries))
