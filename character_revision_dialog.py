"""Review-first one-pool revision, using the existing SavedVariables transaction."""
from __future__ import annotations

from threading import Event

from ai_costs_dialog import finish_usage, usage_label
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFormLayout, QGridLayout, QGroupBox, QHeaderView,
    QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout,
)

from character_generation import GenerationError, MAX_VARIANTS, PROFILE_FIELDS
from character_generation_dialog import DEFAULT_FIELDS, FIELD_LABELS, _Worker, preview_request
from character_generation_openai import OpenAIProvider
from character_provider_dialog import ProviderControl, provider_name
from character_profiles import load_profile
from character_relationships_dialog import RelationshipControl
from character_revision import (
    GOALS, MAX_NOTE, RevisedLine, build_revision_request, prepare_revision,
    read_revision_pool, revise,
)
from character_text_edit import apply_edit
from character_text_edit_dialog import PoolReviewDialog

SEND, ORIGINAL, PROPOSAL, APPROVE = range(4)


class RevisionDialog(QDialog):
    def __init__(self, character, addon, snapshot, pool, parent=None, *, profile_directory=None):
        super().__init__(parent)
        self.character, self.addon, self.snapshot = character, addon, snapshot
        self.pool = read_revision_pool(character, addon, snapshot, pool)
        self.profile = load_profile(character, profile_directory).profile
        self.worker = None
        self.cancelled = None
        self.proposed_indices = set()
        self.backup = None
        self.setWindowTitle("Character Workshop · KI-Überarbeitung")
        self.resize(1060, 760)
        layout = QVBoxLayout(self)
        header = QLabel(f"{character.name} – {character.realm} ({character.account})\n"
                        f"{addon} · {pool.locale} · {pool.key} ({pool.context})")
        header.setTextFormat(Qt.PlainText)
        header.setWordWrap(True)
        layout.addWidget(header)
        explanation = QLabel(f"Bis zu {MAX_VARIANTS} Originalzeilen pro Anfrage wählen. "
                             "Vorschläge prüfen, bei Bedarf bearbeiten und einzeln freigeben. "
                             "Alle nicht freigegebenen Texte bleiben unverändert.")
        explanation.setWordWrap(True)
        layout.addWidget(explanation)

        form = QFormLayout()
        self.goal = QComboBox()
        for value, label in GOALS.items():
            self.goal.addItem(label, value)
        self.note = QLineEdit()
        self.note.setMaxLength(MAX_NOTE)
        self.note.setPlaceholderText("Optional, z. B. trockener Humor oder weniger Pathos")
        for label, widget in (("Ziel", self.goal), ("Zusatzwunsch", self.note)):
            form.addRow(label, widget)
        layout.addLayout(form)
        self.provider_control = ProviderControl(self)
        self.key, self.model = self.provider_control.key, self.provider_control.model
        layout.addWidget(self.provider_control)

        self.fields = {}
        self.fields_box = QGroupBox("An die KI übermitteln · Stilregler aus gespeichertem Profil")
        fields_layout = QGridLayout(self.fields_box)
        if self.profile is None:
            hint = QLabel("Kein Charakterprofil gespeichert. Überarbeitung anhand der Originaltexte und Zielsetzung.")
            hint.setWordWrap(True)
            fields_layout.addWidget(hint, 0, 0)
        else:
            for i, key in enumerate(PROFILE_FIELDS):
                box = QCheckBox(FIELD_LABELS[key])
                available = bool(getattr(self.profile, key).strip())
                box.setEnabled(available)
                box.setChecked(available and key in DEFAULT_FIELDS)
                fields_layout.addWidget(box, i // 4, i % 4)
                self.fields[key] = box
        layout.addWidget(self.fields_box)
        self.relationships = RelationshipControl(character, self.profile, self, profile_directory=profile_directory)
        layout.addWidget(self.relationships)

        selection = QHBoxLayout()
        self.next_button = QPushButton("Bis zu 8 offene Zeilen markieren")
        self.next_button.clicked.connect(self.select_next)
        self.clear_button = QPushButton("Sendeauswahl aufheben")
        self.clear_button.clicked.connect(self.clear_selection)
        selection.addWidget(self.next_button)
        selection.addWidget(self.clear_button)
        selection.addStretch()
        self.count = QLabel()
        selection.addWidget(self.count)
        layout.addLayout(selection)

        self.table = QTableWidget(len(pool.entries), 4)
        self.table.setHorizontalHeaderLabels(("Senden", "Originaltext", "Vorschlag (bearbeitbar)", "Übernehmen"))
        self.table.setWordWrap(True)
        self.table.setSortingEnabled(False)  # row identity is the original index
        horizontal = self.table.horizontalHeader()
        horizontal.setSectionResizeMode(SEND, QHeaderView.ResizeToContents)
        horizontal.setSectionResizeMode(APPROVE, QHeaderView.ResizeToContents)
        horizontal.setSectionResizeMode(ORIGINAL, QHeaderView.Stretch)
        horizontal.setSectionResizeMode(PROPOSAL, QHeaderView.Stretch)
        for i, original in enumerate(pool.entries):
            self.table.setItem(i, SEND, self._check_item(True))
            self.table.setItem(i, ORIGINAL, self._text_item(original))
            self.table.setItem(i, PROPOSAL, self._text_item(""))
            self.table.setItem(i, APPROVE, self._check_item(False))
        self.table.resizeRowsToContents()
        layout.addWidget(self.table, 1)
        self.status = QLabel("Noch keine KI-Anfrage. Nur die markierten Originalzeilen werden gesendet.")
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.usage_label = usage_label(layout)
        actions = QHBoxLayout()
        self.request_button = QPushButton("Anfrage prüfen && überarbeiten…")
        self.request_button.clicked.connect(self.preview_and_request)
        self.apply_button = QPushButton("Freigegebene Änderungen prüfen…")
        self.apply_button.clicked.connect(self.apply_approved)
        self.cancel_button = QPushButton("Anfrage abbrechen")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self.cancel_request)
        self.close_button = QPushButton("Schließen")
        self.close_button.clicked.connect(self.reject)
        for button in (self.request_button, self.apply_button, self.cancel_button, self.close_button):
            actions.addWidget(button)
        layout.addLayout(actions)
        self.table.cellChanged.connect(self.cell_changed)
        self.refresh_actions()

    @staticmethod
    def _check_item(enabled):
        item = QTableWidgetItem()
        item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsUserCheckable |
                      (Qt.ItemIsEnabled if enabled else Qt.NoItemFlags))
        item.setCheckState(Qt.Unchecked)
        return item

    @staticmethod
    def _text_item(text, editable=False):
        item = QTableWidgetItem(text)
        item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable |
                      (Qt.ItemIsEditable if editable else Qt.NoItemFlags))
        return item

    def selected_indices(self):
        return tuple(i for i in range(self.table.rowCount())
                     if self.table.item(i, SEND).checkState() == Qt.Checked)

    def approved_indices(self):
        return tuple(i for i in sorted(self.proposed_indices)
                     if self.table.item(i, APPROVE).checkState() == Qt.Checked)

    def refresh_actions(self):
        selected, approved = len(self.selected_indices()), len(self.approved_indices())
        idle = self.worker is None
        self.count.setText(f"{selected}/{MAX_VARIANTS} zum Senden · {approved} freigegeben")
        self.request_button.setEnabled(idle and 1 <= selected <= MAX_VARIANTS)
        self.apply_button.setEnabled(idle and approved > 0)

    def cell_changed(self, row, column):
        if column == PROPOSAL and row in self.proposed_indices:
            # Editing a suggestion requires a new explicit approval.
            self.table.blockSignals(True)
            self.table.item(row, APPROVE).setCheckState(Qt.Unchecked)
            self.table.resizeRowToContents(row)
            self.table.blockSignals(False)
        self.refresh_actions()

    def select_next(self):
        if self.worker is not None:
            return
        selected = set(i for i in range(self.table.rowCount()) if i not in self.proposed_indices)
        selected = set(sorted(selected)[:MAX_VARIANTS])
        self.table.blockSignals(True)
        for i in range(self.table.rowCount()):
            self.table.item(i, SEND).setCheckState(Qt.Checked if i in selected else Qt.Unchecked)
        self.table.blockSignals(False)
        self.refresh_actions()

    def clear_selection(self):
        self.table.blockSignals(True)
        for i in range(self.table.rowCount()):
            self.table.item(i, SEND).setCheckState(Qt.Unchecked)
        self.table.blockSignals(False)
        self.refresh_actions()

    def _warn(self, message):
        box = QMessageBox(QMessageBox.Warning, "KI-Überarbeitung", message, QMessageBox.Ok, self)
        box.setTextFormat(Qt.PlainText)
        box.exec()

    def _preview(self, request, provider):
        return preview_request(self, request, provider)

    def _confirm(self, message):
        return QMessageBox.question(self, "KI-Überarbeitung", message,
                                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes

    def preview_and_request(self):
        if self.worker is not None:
            return
        indices = self.selected_indices()
        if self.proposed_indices.intersection(indices) and not self._confirm(
                "Vorhandene Vorschläge für erneut ausgewählte Zeilen bei Erfolg ersetzen?"):
            return
        try:
            read_revision_pool(self.character, self.addon, self.snapshot, self.pool)
            request = build_revision_request(self.addon, self.pool, indices, self.profile,
                                             (key for key, box in self.fields.items() if box.isChecked()),
                                             goal=self.goal.currentData(), note=self.note.text(),
                                             related=self.relationships.selected, subject_name=self.character.name)
            cancelled = Event()
            provider = self.provider_control.create(cancelled=cancelled.is_set)
            if not self._preview(request, provider):
                return
            # Recheck after consent. Never disclose a stale selected snapshot.
            read_revision_pool(self.character, self.addon, self.snapshot, self.pool)
        except (OSError, ValueError) as exc:
            self._warn(str(exc))
            return
        self.cancelled = cancelled
        self.status.setText(f"{provider_name(provider)}-Anfrage läuft. Keine automatische Wiederholung.")
        self.usage_label.setText("Nutzungsdaten für diese Anfrage werden erfasst.")
        self.worker = _Worker(request, provider, self, runner=revise, cancelled=cancelled.is_set)
        self.worker.succeeded.connect(self._receive)
        self.worker.failed.connect(self.status.setText)
        self.worker.finished.connect(self._finished)
        self._busy(True)
        self.worker.start()

    def _busy(self, busy):
        for widget in (self.goal, self.note, self.provider_control, self.fields_box,
                       self.next_button, self.clear_button, self.table, self.relationships):
            widget.setEnabled(not busy)
        self.cancel_button.setEnabled(busy)
        self.refresh_actions()

    def _receive(self, lines):
        if self.cancelled is not None and self.cancelled.is_set():
            self.status.setText("Anfrage abgebrochen. Keine automatische Wiederholung.")
            return
        self.table.blockSignals(True)
        try:
            for line in lines:
                row = line.index
                self.proposed_indices.add(row)
                self.table.setItem(row, PROPOSAL, self._text_item(line.text, editable=True))
                self.table.setItem(row, APPROVE, self._check_item(True))
                self.table.item(row, SEND).setCheckState(Qt.Unchecked)
                self.table.resizeRowToContents(row)
        finally:
            self.table.blockSignals(False)
        self.status.setText("Vorschläge validiert. Bitte inhaltlich vergleichen und ausdrücklich freigeben.")

    def _finished(self):
        worker, self.worker = self.worker, None
        finish_usage(self.usage_label, worker)
        worker.deleteLater()
        self._busy(False)

    def apply_approved(self):
        if self.worker is not None:
            return
        approved = tuple(RevisedLine(i, self.pool.entries[i], self.table.item(i, PROPOSAL).text())
                         for i in self.approved_indices())
        try:
            plan = prepare_revision(self.character, self.addon, self.snapshot, self.pool, approved)
            if not plan.changed:
                self.status.setText("Die freigegebenen Texte entsprechen den Originalen.")
                return
            if self.proposed_indices - {line.index for line in approved} and not self._confirm(
                    "Beim Speichern wird der Dialog geschlossen und alle nicht freigegebenen "
                    "Vorschläge werden verworfen. Fortfahren?"):
                return
            review = PoolReviewDialog(plan, self)
            if review.exec() != QDialog.Accepted:
                return
            self.backup = apply_edit(plan, confirmed_closed=review.closed.isChecked())
        except (OSError, ValueError) as exc:
            self._warn(str(exc))
            return
        self.accept()

    def cancel_request(self):
        if self.worker is not None:
            self.cancelled.set()
            self.cancel_button.setEnabled(False)
            self.status.setText("Abbruch angefordert. Bereits gesendete Requests können weiterlaufen.")

    def reject(self):
        if self.worker is not None:
            self.cancel_request()
            return
        if self.proposed_indices and not self._confirm("Ungespeicherte KI-Vorschläge verwerfen?"):
            return
        super().reject()

    def closeEvent(self, event):
        if self.worker is not None:
            event.ignore()
            self.reject()
            return
        # QDialog.closeEvent calls reject; let that path handle discard once.
        super().closeEvent(event)
