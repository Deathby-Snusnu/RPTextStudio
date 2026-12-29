"""Compare installed literal sources with one character's personal text pools."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QMessageBox, QPlainTextEdit, QPushButton, QSplitter,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from character_comparison import compare_pools, prepare_append, verify_standard
from character_pool_kinds import KIND_LABELS, available_kinds, pool_kind
from character_text_edit import apply_edit
from character_text_edit_dialog import PoolReviewDialog
from character_texts import LOCALES, CharacterDataError, read_personal_bytes


class ComparisonDialog(QDialog):
    def __init__(self, character, addon, snapshot, *, locale="deDE", selected_pool=None, parent=None):
        super().__init__(parent)
        self.character, self.addon, self.snapshot = character, addon, snapshot
        self.comparison = None
        self.visible = []
        self.setWindowTitle("Standardtexte und persönliche RP-Texte vergleichen")
        self.resize(1060, 700)
        layout = QVBoxLayout(self)
        heading = QLabel(f"{character.name} – {character.realm} ({character.account}) · {addon}")
        heading.setTextFormat(Qt.PlainText)
        heading.setWordWrap(True)
        layout.addWidget(heading)
        note = QLabel("Standard = eindeutig zugeordnete literale Quellen der gewählten WoW-Installation. "
                      "Persönlich = lokalisierte SavedVariables. Keine Laufzeitsimulation; "
                      "Rassen-/Erweiterungspools, dynamische Quellen und sprachunabhängiger Altbestand "
                      "werden hier nicht aufgelöst. Die Quelldateien bleiben unverändert.")
        note.setWordWrap(True)
        layout.addWidget(note)
        filters = QHBoxLayout()
        filters.addWidget(QLabel("Sprache:"))
        self.locale = QComboBox()
        self.locale.addItems(LOCALES)
        self.locale.setCurrentText(locale if locale in LOCALES else "deDE")
        filters.addWidget(self.locale)
        filters.addWidget(QLabel("Bereich:"))
        self.kind = QComboBox()
        self.kind.addItem("Alle", "")
        for kind in available_kinds(addon):
            self.kind.addItem(KIND_LABELS[kind], kind)
        filters.addWidget(self.kind)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Schlüssel oder Text suchen")
        filters.addWidget(self.search, 1)
        self.reload_button = QPushButton("Neu einlesen")
        filters.addWidget(self.reload_button)
        layout.addLayout(filters)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(("Bereich", "Schlüssel", "Kontext", "Standard", "Persönlich"))
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table, 2)
        splitter = QSplitter(Qt.Horizontal)
        left = QWidget()
        left_layout = QVBoxLayout(left)
        self.standard_label = QLabel("Standardvarianten (lokale Quelle)")
        self.standard_label.setWordWrap(True)
        left_layout.addWidget(self.standard_label)
        self.standard = QListWidget()
        self.standard.setWordWrap(True)
        self.standard.setSelectionMode(QAbstractItemView.ExtendedSelection)
        left_layout.addWidget(self.standard, 1)
        splitter.addWidget(left)
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.addWidget(QLabel("Persönliche Varianten"))
        self.personal = QPlainTextEdit()
        self.personal.setReadOnly(True)
        right_layout.addWidget(self.personal, 1)
        splitter.addWidget(right)
        splitter.setSizes([500, 500])
        layout.addWidget(splitter, 2)
        actions = QHBoxLayout()
        self.append_button = QPushButton("Ausgewählte Standardvarianten ergänzen…")
        self.append_button.setEnabled(False)
        actions.addWidget(self.append_button)
        actions.addStretch(1)
        layout.addLayout(actions)
        self.status = QLabel()
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.locale.currentIndexChanged.connect(self.load)
        self.kind.currentIndexChanged.connect(self.refresh_table)
        self.search.textChanged.connect(self.refresh_table)
        self.table.itemSelectionChanged.connect(self.show_pool)
        self.standard.itemSelectionChanged.connect(self.update_actions)
        self.reload_button.clicked.connect(self.reload)
        self.append_button.clicked.connect(self.append_selected)
        self.load()
        if selected_pool and selected_pool.locale == self.locale.currentText():
            self.select_identity((selected_pool.key, selected_pool.context))

    def selection(self):
        index = self.table.currentRow()
        if self.table.selectedItems() and 0 <= index < len(self.visible):
            return self.visible[index]
        return None

    def select_identity(self, identity):
        for index, row in enumerate(self.visible):
            if (row.key, row.context) == identity:
                self.table.selectRow(index)
                return

    def reload(self):
        previous = self.selection()
        try:
            self.snapshot = read_personal_bytes(self.character, self.addon)
        except (OSError, CharacterDataError) as exc:
            self.comparison = None
            self.refresh_table()
            self.status.setText(str(exc))
            return
        self.load()
        if previous:
            self.select_identity((previous.key, previous.context))

    def load(self, *_):
        self.comparison = None
        try:
            self.comparison = compare_pools(self.character, self.addon,
                                            self.locale.currentText(), self.snapshot)
        except (OSError, CharacterDataError) as exc:
            self.refresh_table()
            self.status.setText(str(exc))
            return
        self.refresh_table()

    def refresh_table(self, *_):
        self.table.clearSelection()
        self.table.setRowCount(0)
        self.visible = []
        self.show_pool()
        if self.comparison is None:
            self.status.setText("Keine aktuelle Vergleichsansicht. Bitte neu einlesen.")
            return
        needle = self.search.text().strip().casefold()
        for row in self.comparison.rows:
            kind = pool_kind(self.addon, row.key)
            if self.kind.currentData() and kind != self.kind.currentData():
                continue
            if needle and needle not in row.key.casefold() and not any(
                    needle in line.casefold()
                    for pool in (row.standard, row.personal) if pool for line in pool.entries):
                continue
            self.visible.append(row)
        self.table.setRowCount(len(self.visible))
        for index, row in enumerate(self.visible):
            for col, value in enumerate((KIND_LABELS[pool_kind(self.addon, row.key)], row.key,
                                         row.context, str(len(row.standard.entries)) if row.standard else "–",
                                         str(len(row.personal.entries)) if row.personal else ("0" if self.comparison.personal_complete else "?"))):
                self.table.setItem(index, col, QTableWidgetItem(value))
        self.table.resizeColumnsToContents()
        status = f"{len(self.visible)} von {len(self.comparison.rows)} vergleichbaren oder persönlichen Pools."
        if self.snapshot is None:
            status += " Keine SavedVariables-Datei: Vergleich schreibgeschützt."
        if not self.comparison.personal_complete:
            status += " ? = persönlicher Bestand nicht vollständig auswertbar."
        if self.comparison.warnings:
            status += (f" {len(self.comparison.warnings)} Quellenhinweise: "
                       + "; ".join(self.comparison.warnings[:3]))
        self.status.setText(status)

    def show_pool(self):
        row = self.selection()
        self.standard.clear()
        self.standard_label.setText("Standardvarianten (lokale Quelle)")
        if row and row.standard:
            self.standard.addItems(row.standard.entries)
            if row.key == "AMBIENT_DEFAULT":
                self.standard_label.setText("Standardvarianten (zusammengefasste generische Ambient-Quellen)")
        elif row:
            self.standard_label.setText("Keine bestätigte Standardquelle")
        self.personal.setPlainText("\n".join(row.personal.entries)
                                   if row and row.personal else "")
        empty_personal = ("Keine eindeutig auswertbaren persönlichen Varianten"
                          if self.comparison and not self.comparison.personal_complete
                          else "Keine eigenen Varianten für diesen Pool")
        self.personal.setPlaceholderText(empty_personal if row else "Textpool auswählen")
        self.update_actions()

    def update_actions(self):
        row = self.selection()
        self.append_button.setEnabled(bool(self.comparison is not None and
            self.comparison.personal_complete and self.snapshot is not None and
            row and row.standard and self.standard.selectedItems()))

    def append_selected(self):
        row = self.selection()
        if self.comparison is None or row is None or not self.append_button.isEnabled():
            return
        try:
            plan = prepare_append(self.comparison, row,
                                  [index.row() for index in self.standard.selectedIndexes()])
            review = PoolReviewDialog(plan, self)
            if not review.exec():
                return
            verify_standard(self.comparison, row)
            backup = apply_edit(plan, confirmed_closed=review.closed.isChecked())
        except (OSError, CharacterDataError) as exc:
            QMessageBox.warning(self, "Übernahme nicht möglich", str(exc))
            return
        self.reload()
        QMessageBox.information(self, "Persönliche RP-Texte",
                                f"Varianten ergänzt. Sicherung: {backup}")
