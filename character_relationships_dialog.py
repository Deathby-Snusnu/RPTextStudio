"""Private relationship address book and explicit, per-dialog AI selection."""
from __future__ import annotations

from dataclasses import replace
import json
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QGridLayout, QGroupBox,
    QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QTabWidget,
    QTableWidget, QTableWidgetItem, QHeaderView, QVBoxLayout, QWidget,
)

from character_contacts import (
    ContactBook, MAX_CONTACTS, book_path, load_book, new_contact, profile_ref,
    save_book, selected_contacts, validate_contacts,
)
from character_profiles import CharacterProfile, load_profile, read_profile_file
from character_relationships import (
    MAX_RELATED, MAX_RELATION, RELATED_FIELDS, _name_key, make_related, related_payload,
)
from character_texts import discover_characters

FIELD_LABELS = {
    "race": "Volk", "character_class": "Klasse", "gender": "Anrede",
    "specialization": "Spezialisierung", "professions": "Berufe",
    "personality": "Persönlichkeit", "lore": "Lore", "speech": "Sprachstil",
    "companions": "Begleiter",
}


class RelationshipEdit(QPlainTextEdit):
    """Plain multiline relationship description; keep the small dialog API."""
    def text(self):
        return self.toPlainText()

    def setText(self, text):
        self.setPlainText(text)


class RelationshipDialog(QDialog):
    def __init__(self, character, profile, selected=(), parent=None, *, profile_directory=None,
                 management_only=False):
        super().__init__(parent)
        self.character = character
        self.management_only = management_only
        self.main_profile = profile
        self.subject_name = profile.name if profile is not None else character.name
        self.profile_directory = profile_directory
        self.scope = profile_ref(character)
        self.items = [] if management_only else list(selected)
        self.active_changed = False
        self.loaded = None
        self.loaded_ref = None
        self.editing_id = None
        self.candidates = {}
        self.book_error = ""
        try:
            self.snapshot = load_book(character, profile_directory, subject_name=self.subject_name)
            self.records = list(self.snapshot.book.contacts)
            self.last_active = self.snapshot.book.last_active
        except (OSError, ValueError):
            # Leave damaged/linked/stale files untouched; keep temporary
            # per-dialog selection usable only with explicit confirmation.
            self.snapshot = None
            self.records = []
            self.last_active = ()
            self.book_error = ("Gespeicherter Bestand nicht sicher lesbar. Keine lokale Änderung möglich. "
                               "Datei prüfen oder Dialog neu öffnen." if management_only else
                               "Gespeicherter Bestand nicht sicher lesbar. Keine lokale Änderung möglich; "
                               "nur temporäre Auswahl. Datei prüfen oder Dialog neu öffnen.")
        self.setWindowTitle("Gespeicherte Bezugspersonen" if management_only else "Character Workshop · Bezugspersonen")
        self.resize(880, 760)
        layout = QVBoxLayout(self)
        label = QLabel("Bezugspersonen dieses Charakters lokal pflegen. Hier wird keine KI-Auswahl "
                       "aktiviert und nichts übermittelt." if management_only else
                       "Bezugspersonen dauerhaft pro Charakter speichern. Nur ausdrücklich aktivierte "
                       "Personen (maximal vier) und ihre ausgewählten Felder werden nach der "
                       "separaten Anfragefreigabe übermittelt.")
        label.setWordWrap(True)
        layout.addWidget(label)
        active = QGroupBox("Aktive Auswahl für diesen Werkstattdialog")
        active_layout = QVBoxLayout(active)
        self.table = self._table(("RP-Name", "Beziehung aus Sicht des Hauptcharakters", "Profilfelder"))
        self.table.setMaximumHeight(145)
        active_layout.addWidget(self.table)
        self.remove_button = QPushButton("Aus aktiver Auswahl entfernen")
        self.remove_button.clicked.connect(self.remove_selected)
        active_layout.addWidget(self.remove_button)
        layout.addWidget(active)
        active.setHidden(management_only)

        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)
        self.book_page = QWidget()
        book_layout = QVBoxLayout(self.book_page)
        self.tabs.addTab(self.book_page, "Gespeicherte Bezugspersonen")
        self.book_status = QLabel()
        self.book_status.setTextFormat(Qt.PlainText)
        self.book_status.setWordWrap(True)
        self.book_status.setToolTip(str(book_path(character, profile_directory)))
        book_layout.addWidget(self.book_status)
        self.search = QLineEdit()
        self.search.setPlaceholderText("RP-Name oder Beziehung suchen…")
        self.search.textChanged.connect(self.refresh_book)
        book_layout.addWidget(self.search)
        self.book_table = self._table(("RP-Name", "Beziehung", "Profilfelder", "Quelle"))
        book_layout.addWidget(self.book_table, 1)
        row = QHBoxLayout()
        self.activate_button = QPushButton("Zur aktiven Auswahl hinzufügen")
        self.activate_button.clicked.connect(self.activate_saved)
        self.edit_button = QPushButton("Bearbeiten…")
        self.edit_button.clicked.connect(self.edit_saved)
        self.delete_button = QPushButton("Löschen…")
        self.delete_button.clicked.connect(self.delete_saved)
        for button in (self.activate_button, self.edit_button, self.delete_button):
            row.addWidget(button)
        book_layout.addLayout(row)
        self.activate_button.setHidden(management_only)
        row = QHBoxLayout()
        self.last_button = QPushButton("Letzte Auswahl laden")
        self.last_button.clicked.connect(self.load_last)
        row.addWidget(self.last_button)
        self.last_button.setHidden(management_only)
        new_button = QPushButton("Neue Bezugsperson…")
        new_button.clicked.connect(self.new_editor)
        row.addWidget(new_button)
        book_layout.addLayout(row)
        self.book_preview = QPlainTextEdit()
        self.book_preview.setReadOnly(True)
        self.book_preview.setMaximumHeight(120)
        self.book_preview.setPlaceholderText("Gespeicherte Feldwerte der markierten Bezugsperson")
        book_layout.addWidget(self.book_preview)

        self.editor_page = QWidget()
        editor = QVBoxLayout(self.editor_page)
        self.tabs.addTab(self.editor_page, "Kontakt anlegen / bearbeiten")
        source_row = QHBoxLayout()
        self.source = QComboBox()
        self.source.setMinimumContentsLength(18)
        try:
            for candidate in discover_characters(character.client_root):
                if candidate != character:
                    self.candidates[profile_ref(candidate)] = candidate
                    self.source.addItem(f"{candidate.name} – {candidate.realm} ({candidate.account})", candidate)
        except (OSError, ValueError):
            self.candidates.clear()
            self.source.clear()
        source_row.addWidget(self.source, 1)
        self.load_button = QPushButton("Lokales Profil laden (neu)")
        self.load_button.setEnabled(self.source.count() > 0)
        self.load_button.clicked.connect(self.load_local)
        source_row.addWidget(self.load_button)
        file_button = QPushButton("Profildatei öffnen (neu)…")
        file_button.clicked.connect(self.load_file)
        source_row.addWidget(file_button)
        editor.addLayout(source_row)

        form = QFormLayout()
        self.loaded_name = QLabel("Kein Profil geladen")
        self.loaded_name.setTextFormat(Qt.PlainText)
        self.loaded_name.setWordWrap(True)
        form.addRow("RP-Name" if management_only else "RP-Name (wird übermittelt)", self.loaded_name)
        self.relation = RelationshipEdit()
        self.relation.setMaximumHeight(90)
        self.relation.setTabChangesFocus(True)
        self.relation.setToolTip(f"Maximal {MAX_RELATION} Zeichen")
        self.relation.setPlaceholderText("z. B. ältere Schwester; necken sich, vertrauen einander")
        form.addRow("Beziehung", self.relation)
        editor.addLayout(form)
        self.suggest_button = QPushButton("KI-Beziehungsvorschlag…")
        self.suggest_button.setToolTip("Eigene Anfragefreigabe. Vorschlag nur in den Editor übernehmen; "
                                       "gespeicherte Beziehungen bleiben bis zum Vormerken unverändert.")
        self.suggest_button.clicked.connect(self.suggest_relationship)
        self.suggest_button.setHidden(management_only)
        editor.addWidget(self.suggest_button)

        self.fields_box = QGroupBox("Zusätzliche Profilfelder lokal speichern (optional)" if management_only else
                                    "Zusätzlich zu Name und Beziehung speichern / übermitteln (optional)")
        grid = QGridLayout(self.fields_box)
        self.fields = {}
        for i, field in enumerate(RELATED_FIELDS):
            box = QCheckBox(FIELD_LABELS[field])
            box.setEnabled(False)
            self.fields[field] = box
            grid.addWidget(box, i // 3, i % 3)
            box.toggled.connect(self.refresh_editor)
        editor.addWidget(self.fields_box)
        self.refresh_source_button = QPushButton("Gespeicherten Kontakt aus Profil aktualisieren…")
        self.refresh_source_button.clicked.connect(self.refresh_source)
        editor.addWidget(self.refresh_source_button)
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setPlaceholderText("Hier erscheint nur der ausgewählte Kontext.")
        editor.addWidget(self.preview, 1)
        row = QHBoxLayout()
        self.save_button = QPushButton("Lokal vormerken" if management_only else "Lokal vormerken (ohne aktivieren)")
        self.save_button.clicked.connect(self.save_current)
        self.add_button = QPushButton("Vormerken und aktivieren")
        if self.snapshot is None:
            self.add_button.setText("Nur für diesen Dialog aktivieren")
        self.add_button.clicked.connect(self.add_current)
        row.addWidget(self.save_button)
        row.addWidget(self.add_button)
        self.add_button.setHidden(management_only)
        editor.addLayout(row)
        self.status = QLabel()
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        editor.addWidget(self.status)
        self.relation.textChanged.connect(self.refresh_editor)

        explanation = QLabel("„Bezugspersonen speichern“ übernimmt vorgemerkte Änderungen lokal. "
                              "„Abbrechen“ verwirft Änderungen. Die letzte KI-Auswahl bleibt erhalten, "
                              "soweit sie nach den Änderungen noch gültig ist." if management_only else
                              "„Auswahl übernehmen“ speichert auch die vorgemerkten Kontakte und die letzte "
                              "aktive Auswahl lokal. „Abbrechen“ verwirft alle Änderungen. "
                              "Eine neu geöffnete KI-Werkstatt startet ohne aktive Auswahl.")
        explanation.setWordWrap(True)
        layout.addWidget(explanation)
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
        self.table.currentCellChanged.connect(self.refresh_buttons)
        self.book_table.currentCellChanged.connect(self.refresh_buttons)
        self.refresh_table()
        self.refresh_book()
        self.set_loaded(None)
        self.tabs.setCurrentWidget(self.book_page if self.records or self.book_error else self.editor_page)

    @staticmethod
    def _table(labels):
        table = QTableWidget(0, len(labels))
        table.setHorizontalHeaderLabels(labels)
        header = table.horizontalHeader()
        for col in range(len(labels)):
            header.setSectionResizeMode(col, QHeaderView.Stretch if col == 1 else QHeaderView.ResizeToContents)
        table.setSelectionBehavior(QTableWidget.SelectRows)
        table.setSelectionMode(QTableWidget.SingleSelection)
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        return table

    def _warn(self, message):
        box = QMessageBox(QMessageBox.Warning, "Bezugspersonen", message, QMessageBox.Ok, self)
        box.setTextFormat(Qt.PlainText)
        box.exec()

    def _confirm(self, message):
        box = QMessageBox(QMessageBox.Question, "Bezugspersonen", message,
                          QMessageBox.Yes | QMessageBox.No, self)
        box.setTextFormat(Qt.PlainText)
        box.setDefaultButton(QMessageBox.No)
        return box.exec() == QMessageBox.Yes

    def _record(self, contact_id):
        return next((r for r in self.records if r.id == contact_id), None)

    def set_loaded(self, profile, *, local_ref=None, editing_id=None, relationship="", selected_fields=()):
        self.loaded, self.loaded_ref, self.editing_id = profile, local_ref, editing_id
        self.loaded_name.setText(profile.name if profile is not None else "Kein Profil geladen")
        self.relation.blockSignals(True)
        self.relation.setText(relationship)
        self.relation.blockSignals(False)
        for field, box in self.fields.items():
            box.blockSignals(True)
            available = profile is not None and bool(getattr(profile, field).strip())
            box.setChecked(available and field in selected_fields)
            box.setEnabled(available)
            box.blockSignals(False)
        self.refresh_source_button.setEnabled(editing_id is not None)
        self.refresh_editor()

    def _may_replace_editor(self):
        return (self.loaded is None or not self.relation.text().strip()
                or self._confirm("Nicht vorgemerkte Kontaktbearbeitung verwerfen?"))

    def new_editor(self):
        if not self._may_replace_editor():
            return
        self.set_loaded(None)
        self.tabs.setCurrentWidget(self.editor_page)

    def load_local(self):
        candidate = self.source.currentData()
        if candidate is None or candidate == self.character or not self._may_replace_editor():
            return
        try:
            profile = load_profile(candidate, self.profile_directory).profile
            if profile is None:
                raise ValueError("Für diesen Charakter ist noch kein RP-Profil gespeichert.")
        except (OSError, ValueError) as exc:
            self._warn(str(exc))
            return
        self.set_loaded(profile, local_ref=profile_ref(candidate))

    def _choose_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Portables Charakterprofil öffnen",
                                             "", "Charakterprofil (*.json)")
        return read_profile_file(Path(path)) if path else None

    def load_file(self):
        if not self._may_replace_editor():
            return
        try:
            profile = self._choose_file()
        except (OSError, ValueError) as exc:
            self._warn(str(exc))
            return
        if profile is not None:
            self.set_loaded(profile)

    def current_choice(self):
        choice, _, _ = self._plan_current(activate=True)
        return choice

    def _plan_current(self, *, activate):
        if self.management_only and activate:
            raise ValueError("In der Charakterverwaltung ist keine KI-Auswahl aktiv.")
        if self.loaded is None:
            raise ValueError("Zuerst ein Charakterprofil laden.")
        choice = make_related(self.loaded, self.relation.text(),
                              (field for field, box in self.fields.items() if box.isChecked()))
        related_payload((choice,), subject_name=self.subject_name)
        if self.snapshot is None:
            if not activate:
                raise ValueError("Lokaler Bestand nicht lesbar.")
            items = [*self.items, choice]
            related_payload(items, subject_name=self.subject_name)
            return choice, self.records, items
        old = self._record(self.editing_id)
        if self.editing_id is not None and old is None:
            raise ValueError("Gespeicherter Kontakt wurde entfernt.")
        record = replace(old, related=choice, local_ref=self.loaded_ref) if old else new_contact(choice, self.loaded_ref)
        # Existing records were validated when loaded/staged; avoid scanning
        # all of their (possibly long) RP text on every editor keystroke.
        validate_contacts((record,), self.scope, subject_name=self.subject_name)
        others = [r for r in self.records if old is None or r.id != old.id]
        if len(others) >= MAX_CONTACTS:
            raise ValueError(f"Maximal {MAX_CONTACTS} gespeicherte Bezugspersonen pro Charakter.")
        if any(_name_key(r.related.name) == _name_key(choice.name) for r in others):
            raise ValueError("RP-Name bereits gespeichert. Vorhandene Bezugsperson bearbeiten.")
        if record.local_ref is not None and any(r.local_ref == record.local_ref for r in others):
            raise ValueError("Lokales Profil bereits gespeichert. Vorhandene Bezugsperson bearbeiten.")
        records = [record if r.id == record.id else r for r in self.records] if old else [*self.records, record]
        # A changed contact removes its previous active copy. The user may
        # expressly reactivate new values in the same step. An unchanged
        # save-only operation need not deselect an already active contact.
        items = list(self.items)
        if old is not None and (activate or old.related != choice):
            items = [i for i in items if _name_key(i.name) != _name_key(old.related.name)]
        if activate:
            items.append(choice)
        related_payload(items, subject_name=self.subject_name)
        return choice, records, items

    def suggest_relationship(self):
        if (self.management_only or self.main_profile is None or self.loaded is None
                or _name_key(self.loaded.name) == _name_key(self.subject_name)
                or self.loaded_ref == self.scope):
            return
        # Lazy import avoids the shared workshop dialog's import cycle.
        from character_relationship_suggestion_dialog import RelationshipSuggestionDialog
        dialog = RelationshipSuggestionDialog(self.main_profile, self.loaded, self.relation.text(), self)
        try:
            if dialog.exec() == QDialog.Accepted and dialog.accepted_text is not None:
                self.relation.setText(dialog.accepted_text)
                self.status.setText("KI-Entwurf in den Editor übernommen. Bitte prüfen und ausdrücklich vormerken.")
        finally:
            dialog.deleteLater()

    def refresh_editor(self, *_):
        self.suggest_button.setEnabled(
            not self.management_only and self.main_profile is not None and self.loaded is not None
            and _name_key(self.loaded.name) != _name_key(self.subject_name)
            and self.loaded_ref != self.scope)
        self.relation.setEnabled(self.loaded is not None)
        self.save_button.setEnabled(False)
        self.add_button.setEnabled(False)
        if self.loaded is None:
            self.preview.clear()
            self.status.setText("Lokales oder portables Profil auswählen.")
            return
        data = {"name": self.loaded.name, "relationship_to_main_character": self.relation.text(),
                "profile": {field: getattr(self.loaded, field) for field, box in self.fields.items()
                            if box.isChecked()}}
        self.preview.setPlainText(json.dumps(data, ensure_ascii=False, indent=2))
        save_error = ""
        try:
            self._plan_current(activate=False)
            self.save_button.setEnabled(True)
        except ValueError as exc:
            save_error = str(exc)
        if self.management_only:
            self.status.setText(save_error or "Vorschau geprüft? Kontakt lokal vormerken.")
            return
        try:
            self.current_choice()
        except ValueError as exc:
            self.status.setText(("Lokal vormerken möglich; Aktivierung: " if self.save_button.isEnabled() else "")
                                + str(exc))
        else:
            self.add_button.setEnabled(True)
            self.status.setText("Vorschau geprüft? Lokal vormerken oder ausdrücklich aktivieren."
                                if not save_error else "Nur temporäre aktive Auswahl möglich.")

    def _store_current(self, *, activate):
        try:
            choice, records, items = self._plan_current(activate=activate)
        except ValueError as exc:
            self._warn(str(exc))
            return
        if items != self.items:
            self.active_changed = True
        self.records, self.items = records, items
        self.refresh_table()
        self.refresh_book()
        self.set_loaded(None)
        if self.snapshot is not None:
            self.tabs.setCurrentWidget(self.book_page)
            record = next(r for r in self.records if r.related == choice)
            self._select_book(record.id)

    def add_current(self):
        self._store_current(activate=True)

    def save_current(self):
        self._store_current(activate=False)

    def remove_selected(self):
        row = self.table.currentRow()
        if 0 <= row < len(self.items):
            self.items.pop(row)
            self.active_changed = True
            self.refresh_table()
            self.refresh_editor()

    def _source_text(self, record):
        if record.local_ref is None:
            return "Portables Profil · Kopie"
        if record.local_ref not in self.candidates:
            return "Lokales Profil fehlt · Kopie"
        return "Lokales Profil · Kopie"

    def _selected_record(self):
        row = self.book_table.currentRow()
        cell = self.book_table.item(row, 0) if row >= 0 else None
        return self._record(cell.data(Qt.UserRole)) if cell is not None else None

    def _select_book(self, contact_id):
        for row in range(self.book_table.rowCount()):
            if self.book_table.item(row, 0).data(Qt.UserRole) == contact_id:
                self.book_table.selectRow(row)
                return

    def refresh_book(self, *_):
        selected = self._selected_record()
        query = self.search.text().casefold().strip()
        records = [r for r in self.records if not query or query in
                   (r.related.name + " " + r.related.relationship).casefold()]
        self.book_table.blockSignals(True)
        self.book_table.clearContents()
        self.book_table.setRowCount(len(records))
        for row, record in enumerate(records):
            item = record.related
            for col, value in enumerate((item.name, item.relationship,
                                         ", ".join(FIELD_LABELS[k] for k, _ in item.fields) or "Nur Name",
                                         self._source_text(record))):
                cell = QTableWidgetItem(value)
                if col == 0:
                    cell.setData(Qt.UserRole, record.id)
                self.book_table.setItem(row, col, cell)
        self.book_table.clearSelection()
        self.book_table.setCurrentCell(-1, -1)
        self.book_table.blockSignals(False)
        if selected is not None:
            self._select_book(selected.id)
        self.book_status.setText(self.book_error or
                                 f"{len(records)} von {len(self.records)} Kontakten · maximal {MAX_CONTACTS}. "
                                 "Gespeicherte Kopien werden nicht automatisch aus Profilen erneuert.")
        self.book_table.resizeRowsToContents()
        self.refresh_buttons()

    def refresh_table(self):
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.items))
        for row, item in enumerate(self.items):
            for col, value in enumerate((item.name, item.relationship,
                                         ", ".join(FIELD_LABELS[k] for k, _ in item.fields) or "Nur Name")):
                self.table.setItem(row, col, QTableWidgetItem(value))
        self.table.blockSignals(False)
        self.table.resizeRowsToContents()
        self.refresh_buttons()

    def refresh_buttons(self, *_):
        self.remove_button.setEnabled(0 <= self.table.currentRow() < len(self.items))
        record = self._selected_record()
        self.edit_button.setEnabled(record is not None)
        self.delete_button.setEnabled(record is not None)
        self.activate_button.setEnabled(record is not None and len(self.items) < MAX_RELATED
                                        and all(_name_key(i.name) != _name_key(record.related.name) for i in self.items))
        self.last_button.setEnabled(any(self._record(i) is not None for i in self.last_active))
        if self.management_only:
            self.accept_button.setText("Bezugspersonen speichern")
            self.accept_button.setEnabled(self.snapshot is not None)
            self.activate_button.setEnabled(False)
            self.last_button.setEnabled(False)
        else:
            self.accept_button.setText(f"Auswahl übernehmen ({len(self.items)}/{MAX_RELATED})")
        self.book_preview.setPlainText(json.dumps(related_payload((record.related,))[0],
                                                   ensure_ascii=False, indent=2) if record is not None else "")

    def _snapshot_issue(self, record):
        if record.local_ref is None:
            return ""
        candidate = self.candidates.get(record.local_ref)
        if candidate is None:
            return f"{record.related.name}: Lokaler Charakter nicht mehr gefunden."
        try:
            profile = load_profile(candidate, self.profile_directory).profile
            if profile is None:
                return f"{record.related.name}: Lokales Profil fehlt."
            current = make_related(profile, record.related.relationship, (k for k, _ in record.related.fields))
        except (OSError, ValueError):
            return f"{record.related.name}: Gewählte Profilfelder fehlen oder Profil nicht lesbar."
        if current != record.related:
            return f"{record.related.name}: Name oder ausgewählte Profilfelder wurden geändert."
        return ""

    def _allow_snapshots(self, records):
        issues = [issue for record in records if (issue := self._snapshot_issue(record))]
        if not issues:
            return True
        return self._confirm("\n".join(issues) + "\n\nGespeicherte RP-Kopie für diese Auswahl verwenden? "
                             "Andernfalls Kontakt bearbeiten und aus Profil aktualisieren.")

    def activate_saved(self):
        if self.management_only:
            return
        record = self._selected_record()
        if record is None:
            return
        items = [*self.items, record.related]
        try:
            related_payload(items, subject_name=self.subject_name)
        except ValueError as exc:
            self._warn(str(exc))
            return
        if not self._allow_snapshots((record,)):
            return
        self.items = items
        self.active_changed = True
        self.refresh_table()
        self.refresh_editor()

    def edit_saved(self):
        record = self._selected_record()
        if record is None or not self._may_replace_editor():
            return
        item = record.related
        profile = CharacterProfile(item.name, **dict(item.fields))
        self.set_loaded(profile, local_ref=record.local_ref, editing_id=record.id,
                        relationship=item.relationship, selected_fields=tuple(k for k, _ in item.fields))
        self.tabs.setCurrentWidget(self.editor_page)

    def refresh_source(self):
        record = self._record(self.editing_id)
        if record is None:
            return
        try:
            if record.local_ref is not None:
                candidate = self.candidates.get(record.local_ref)
                if candidate is None:
                    raise ValueError("Lokaler Charakter nicht mehr gefunden. Gespeicherte Kopie bleibt erhalten.")
                profile = load_profile(candidate, self.profile_directory).profile
                if profile is None:
                    raise ValueError("Lokales Profil fehlt. Gespeicherte Kopie bleibt erhalten.")
            else:
                profile = self._choose_file()
                if profile is None:
                    return
            selected = tuple(k for k, box in self.fields.items() if box.isChecked())
            relation = self.relation.text()
            self.set_loaded(profile, local_ref=record.local_ref, editing_id=record.id,
                            relationship=relation, selected_fields=selected)
            if any(not getattr(profile, k).strip() for k in selected):
                self.status.setText("Aktuelles Profil geladen. Nicht mehr vorhandene Felder wurden abgewählt. "
                                    "Bitte Vorschau und Auswahl prüfen, dann vormerken.")
            else:
                self.status.setText("Aktuelles Profil geladen. Bitte Vorschau prüfen und ausdrücklich vormerken.")
        except (OSError, ValueError) as exc:
            self._warn(str(exc))

    def delete_saved(self):
        record = self._selected_record()
        if record is None or not self._confirm(f"Bezugsperson „{record.related.name}“ aus dem lokalen Bestand löschen?"):
            return
        self.records = [r for r in self.records if r.id != record.id]
        old_items = self.items
        self.items = [i for i in self.items if _name_key(i.name) != _name_key(record.related.name)]
        self.active_changed |= old_items != self.items
        self.last_active = tuple(i for i in self.last_active if i != record.id)
        if self.editing_id == record.id:
            self.set_loaded(None)
        self.refresh_table()
        self.refresh_book()
        self.refresh_editor()

    def load_last(self):
        if self.management_only:
            return
        ids = tuple(i for i in self.last_active if self._record(i) is not None)
        if not ids:
            return
        try:
            items = selected_contacts(ContactBook(tuple(self.records)), ids, subject_name=self.subject_name)
        except ValueError as exc:
            self._warn(str(exc))
            return
        if self.items and self.items != list(items) and not self._confirm("Aktive Auswahl durch die letzte Auswahl ersetzen?"):
            return
        if not self._allow_snapshots(tuple(self._record(i) for i in ids)):
            return
        self.items = list(items)
        self.active_changed = True
        self.refresh_table()
        self.refresh_editor()

    def accept_selection(self):
        if self.management_only and self.snapshot is None:
            self._warn("Lokaler Bestand nicht sicher lesbar. Keine Änderung möglich.")
            return
        try:
            related_payload(self.items, subject_name=self.subject_name)
            if self.loaded is not None and self.relation.text().strip():
                prompt = ("Der geladene Kontakt wurde noch nicht vorgemerkt. Nur den bisherigen Bestand speichern?"
                          if self.management_only else "Der geladene Kontakt wurde noch nicht vorgemerkt. Nur den bisherigen Bestand und die aktive Auswahl übernehmen?")
                if not self._confirm(prompt):
                    return
            if self.snapshot is None:
                if not self._confirm("Lokaler Bestand nicht sicher lesbar. Auswahl nur temporär übernehmen, ohne die Datei zu ändern?"):
                    return
            else:
                # Any previously active snapshot must match a deliberately
                # saved contact; never silently replace it with newer values.
                ids = []
                active_records = []
                for item in self.items:
                    record = next((r for r in self.records if r.related == item), None)
                    if record is None:
                        raise ValueError(f"{item.name}: Aktive Kopie nicht im gespeicherten Bestand. "
                                         "Bitte aus der aktiven Auswahl entfernen und erneut auswählen.")
                    ids.append(record.id)
                    active_records.append(record)
                if not self._allow_snapshots(active_records):
                    return
                if not ids and not self.active_changed:
                    # Merely editing the address book must not erase the last
                    # reusable selection or activate it for the present run.
                    ids = [i for i in self.last_active if self._record(i) is not None]
                    try:
                        selected_contacts(ContactBook(tuple(self.records)), ids)
                    except ValueError:
                        if not self._confirm("Die letzte Auswahl ist durch Änderungen nicht mehr gültig. Letzte Auswahl zurücksetzen?"):
                            return
                        ids = []
                book = ContactBook(tuple(self.records), tuple(ids))
                self.snapshot = save_book(self.character, book, self.snapshot, self.profile_directory,
                                          subject_name=self.subject_name)
        except (OSError, ValueError) as exc:
            self._warn(str(exc))
            return
        self.accept()


class RelationshipControl(QWidget):
    """Empty per dialog; the local saved contact book is never auto-activated."""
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
        try:
            if dialog.exec() == QDialog.Accepted:
                self.selected = tuple(dialog.items)
                self.refresh()
        finally:
            dialog.deleteLater()

    def clear(self):
        self.selected = ()
        self.refresh()
