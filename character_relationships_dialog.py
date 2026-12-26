"""Opt-in relationship selector shared by all three Character Workshop dialogs."""
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QGridLayout, QGroupBox,
    QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QVBoxLayout, QWidget,
)

from character_profiles import load_profile, read_profile_file
from character_relationships import (
    MAX_RELATED, MAX_RELATION, RELATED_FIELDS, make_related, related_payload,
)
from character_texts import discover_characters

FIELD_LABELS = {
    "race": "Volk", "character_class": "Klasse", "gender": "Anrede",
    "specialization": "Spezialisierung", "professions": "Berufe",
    "personality": "Persönlichkeit", "lore": "Lore", "speech": "Sprachstil",
    "companions": "Begleiter",
}


class RelationshipDialog(QDialog):
    def __init__(self, character, profile, selected=(), parent=None, *, profile_directory=None):
        super().__init__(parent)
        self.character = character
        self.subject_name = profile.name if profile is not None else character.name
        self.profile_directory = profile_directory
        self.items = list(selected)
        self.loaded = None
        self.setWindowTitle("Character Workshop · Bezugspersonen")
        self.resize(800, 700)
        layout = QVBoxLayout(self)
        label = QLabel("Wähle bis zu vier RP-Bezugspersonen für diesen Dialog. Nur ausdrücklich "
                       "hinzugefügte Personen und markierte Felder gelangen nach der Anfragefreigabe zur KI. "
                       "Keine Änderung an Profilen oder SavedVariables.")
        label.setWordWrap(True)
        layout.addWidget(label)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(("RP-Name", "Beziehung aus Sicht des Hauptcharakters", "Profilfelder"))
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setMaximumHeight(160)
        layout.addWidget(self.table)
        self.remove_button = QPushButton("Markierte Bezugsperson entfernen")
        self.remove_button.clicked.connect(self.remove_selected)
        layout.addWidget(self.remove_button)

        source_row = QHBoxLayout()
        self.source = QComboBox()
        self.source.setMinimumContentsLength(18)
        try:
            candidates = discover_characters(character.client_root)
            for candidate in candidates:
                if candidate != character:
                    self.source.addItem(f"{candidate.name} – {candidate.realm} ({candidate.account})", candidate)
        except (OSError, ValueError):
            # The explicit portable-profile path remains available.
            self.source.clear()
        source_row.addWidget(self.source, 1)
        self.load_button = QPushButton("Lokales Profil laden")
        self.load_button.setEnabled(self.source.count() > 0)
        self.load_button.clicked.connect(self.load_local)
        source_row.addWidget(self.load_button)
        file_button = QPushButton("Profildatei öffnen…")
        file_button.clicked.connect(self.load_file)
        source_row.addWidget(file_button)
        layout.addLayout(source_row)

        form = QFormLayout()
        self.loaded_name = QLabel("Kein Profil geladen")
        self.loaded_name.setTextFormat(Qt.PlainText)
        self.loaded_name.setWordWrap(True)
        form.addRow("RP-Name (wird übermittelt)", self.loaded_name)
        self.relation = QLineEdit()
        self.relation.setMaxLength(MAX_RELATION)
        self.relation.setPlaceholderText("z. B. ältere Schwester; necken sich, vertrauen einander")
        form.addRow("Beziehung", self.relation)
        layout.addLayout(form)

        self.fields_box = QGroupBox("Zusätzlich zu Name und Beziehung übermitteln (optional)")
        grid = QGridLayout(self.fields_box)
        self.fields = {}
        for i, field in enumerate(RELATED_FIELDS):
            box = QCheckBox(FIELD_LABELS[field])
            box.setEnabled(False)
            self.fields[field] = box
            grid.addWidget(box, i // 3, i % 3)
            box.toggled.connect(self.refresh_editor)
        layout.addWidget(self.fields_box)
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setPlaceholderText("Hier erscheint nur der ausgewählte Kontext.")
        layout.addWidget(self.preview, 1)
        self.add_button = QPushButton("Bezugsperson zur Auswahl hinzufügen")
        self.add_button.clicked.connect(self.add_current)
        layout.addWidget(self.add_button)
        self.status = QLabel()
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        row = QHBoxLayout()
        self.accept_button = QPushButton()
        self.accept_button.clicked.connect(self.accept_selection)
        self.accept_button.setAutoDefault(False)
        cancel = QPushButton("Abbrechen")
        cancel.clicked.connect(self.reject)
        cancel.setDefault(True)
        row.addWidget(self.accept_button)
        row.addWidget(cancel)
        layout.addLayout(row)
        self.relation.textChanged.connect(self.refresh_editor)
        self.table.currentCellChanged.connect(self.refresh_buttons)
        self.refresh_table()
        self.set_loaded(None)

    def _warn(self, message):
        box = QMessageBox(QMessageBox.Warning, "Bezugspersonen", message, QMessageBox.Ok, self)
        box.setTextFormat(Qt.PlainText)
        box.exec()

    def set_loaded(self, profile):
        self.loaded = profile
        self.loaded_name.setText(profile.name if profile is not None else "Kein Profil geladen")
        self.relation.clear()
        for field, box in self.fields.items():
            box.blockSignals(True)
            box.setChecked(False)
            box.setEnabled(profile is not None and bool(getattr(profile, field).strip()))
            box.blockSignals(False)
        self.refresh_editor()

    def load_local(self):
        candidate = self.source.currentData()
        if candidate is None or candidate == self.character:
            return
        try:
            profile = load_profile(candidate, self.profile_directory).profile
            if profile is None:
                raise ValueError("Für diesen Charakter ist noch kein RP-Profil gespeichert.")
        except (OSError, ValueError) as exc:
            self._warn(str(exc))
            return
        self.set_loaded(profile)

    def load_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Portables Charakterprofil öffnen",
                                             "", "Charakterprofil (*.json)")
        if not path:
            return
        try:
            profile = read_profile_file(Path(path))
        except (OSError, ValueError) as exc:
            self._warn(str(exc))
            return
        self.set_loaded(profile)

    def current_choice(self):
        if self.loaded is None:
            raise ValueError("Zuerst ein Charakterprofil laden.")
        choice = make_related(self.loaded, self.relation.text(),
                              (field for field, box in self.fields.items() if box.isChecked()))
        related_payload((*self.items, choice), subject_name=self.subject_name)
        return choice

    def refresh_editor(self, *_):
        self.relation.setEnabled(self.loaded is not None)
        if self.loaded is None:
            self.preview.clear()
            self.status.setText("Lokales oder portables Profil auswählen.")
            self.add_button.setEnabled(False)
            return
        # Show selected profile fields, even before a relationship is entered.
        data = {"name": self.loaded.name, "relationship_to_main_character": self.relation.text(),
                "profile": {field: getattr(self.loaded, field) for field, box in self.fields.items()
                            if box.isChecked()}}
        self.preview.setPlainText(json.dumps(data, ensure_ascii=False, indent=2))
        try:
            self.current_choice()
        except ValueError as exc:
            self.add_button.setEnabled(False)
            self.status.setText(str(exc))
        else:
            self.add_button.setEnabled(True)
            self.status.setText("Vorschau geprüft? Bezugsperson ausdrücklich hinzufügen.")

    def add_current(self):
        try:
            self.items.append(self.current_choice())
        except ValueError as exc:
            self._warn(str(exc))
            return
        self.refresh_table()
        self.set_loaded(None)

    def remove_selected(self):
        row = self.table.currentRow()
        if 0 <= row < len(self.items):
            self.items.pop(row)
            self.refresh_table()
            self.refresh_editor()

    def refresh_table(self):
        self.table.setRowCount(len(self.items))
        for row, item in enumerate(self.items):
            for col, value in enumerate((item.name, item.relationship,
                                         ", ".join(FIELD_LABELS[k] for k, _ in item.fields) or "Nur Name")):
                self.table.setItem(row, col, QTableWidgetItem(value))
        self.table.resizeRowsToContents()
        self.refresh_buttons()

    def refresh_buttons(self, *_):
        self.remove_button.setEnabled(0 <= self.table.currentRow() < len(self.items))
        self.accept_button.setText(f"Auswahl übernehmen ({len(self.items)}/{MAX_RELATED})")

    def accept_selection(self):
        try:
            related_payload(self.items, subject_name=self.subject_name)
        except ValueError as exc:
            self._warn(str(exc))
            return
        if self.loaded is not None and self.relation.text().strip():
            if QMessageBox.question(self, "Bezugspersonen",
                    "Die geladene Person wurde noch nicht hinzugefügt. Nur die Liste oben übernehmen?",
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                return
        self.accept()


class RelationshipControl(QWidget):
    """Empty by default; selections exist only in the enclosing workshop dialog."""
    def __init__(self, character, profile, parent=None, *, profile_directory=None):
        super().__init__(parent)
        self.character, self.profile = character, profile
        self.profile_directory = profile_directory
        self.selected = ()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.button = QPushButton()
        self.button.clicked.connect(self.choose)
        layout.addWidget(self.button)
        self.summary = QLabel()
        self.summary.setTextFormat(Qt.PlainText)
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary, 1)
        self.refresh()

    def refresh(self):
        self.button.setText(f"Bezugspersonen… ({len(self.selected)}/{MAX_RELATED})")
        self.summary.setText(", ".join(item.name for item in self.selected) or "Optional · keine weiteren Profile ausgewählt")

    def choose(self):
        dialog = RelationshipDialog(self.character, self.profile, self.selected, self,
                                    profile_directory=self.profile_directory)
        if dialog.exec() == QDialog.Accepted:
            self.selected = tuple(dialog.items)
            self.refresh()

    def clear(self):
        self.selected = ()
        self.refresh()
