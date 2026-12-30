"""Opt-in relationship draft, with the shared provider and disclosure workflow."""
from __future__ import annotations

from threading import Event

from ai_costs_dialog import finish_usage, usage_label
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFormLayout, QGridLayout, QGroupBox,
    QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget,
)

from character_generation import GenerationError, LANGUAGES
from character_generation_dialog import _Worker, preview_request
from character_provider_dialog import ProviderControl, provider_name
from character_relationship_suggestion import (
    SUGGESTION_FIELDS, build_request, suggest, validate_draft,
)
from character_relationships import MAX_RELATION

FIELD_LABELS = {
    "race": "Volk", "character_class": "Klasse", "gender": "Anrede",
    "specialization": "Spezialisierung", "professions": "Berufe",
    "personality": "Persönlichkeit", "lore": "Lore", "speech": "Sprachstil",
    "companions": "Begleiter", "relationships": "Beziehungen (Profilnotizen)",
}


class RelationshipSuggestionDialog(QDialog):
    def __init__(self, main, contact, existing="", parent=None):
        super().__init__(parent)
        self.main, self.contact, self.existing = main, contact, existing
        self.worker = self.cancelled = None
        self.draft = None
        self.accepted_text = None
        self.setWindowTitle("Character Workshop · KI-Beziehungsvorschlag")
        self.resize(790, 730)
        layout = QVBoxLayout(self)
        header = QLabel(f"{main.name} → {contact.name}")
        header.setTextFormat(Qt.PlainText)
        layout.addWidget(header)
        explanation = QLabel(
            "Wähle die Profildaten aus, auf die sich der Vorschlag stützen soll. "
            "Beide RP-Namen werden mitgesendet. Die Auswahl gilt nur für diese Anfrage; "
            "gespeicherte Feldfreigaben bleiben unverändert. Ohne belegte Beziehung "
            "soll die KI nur eine mögliche Dynamik vorschlagen.")
        explanation.setWordWrap(True)
        layout.addWidget(explanation)
        self.inputs = QWidget()
        inputs_layout = QVBoxLayout(self.inputs)
        inputs_layout.setContentsMargins(0, 0, 0, 0)
        form = QFormLayout()
        self.locale = QComboBox()
        for code, language in LANGUAGES.items():
            self.locale.addItem(language, code)
        form.addRow("Sprache des Vorschlags", self.locale)
        inputs_layout.addLayout(form)
        self.provider_control = ProviderControl(self)
        inputs_layout.addWidget(self.provider_control)
        fields_row = QHBoxLayout()
        self.main_fields = self._fields(main, "Hauptcharakter", fields_row)
        self.contact_fields = self._fields(contact, "Bezugsperson", fields_row)
        inputs_layout.addLayout(fields_row)
        self.include_existing = QCheckBox("Bisherigen Beziehungstext als Vorgabe mitübermitteln")
        self.include_existing.setEnabled(bool(existing.strip()))
        self.include_existing.setChecked(False)
        inputs_layout.addWidget(self.include_existing)
        layout.addWidget(self.inputs)
        self.status = QLabel("Felder auswählen, anschließend Anfrage und Ziel prüfen.")
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.usage_label = usage_label(layout)
        layout.addWidget(QLabel("Vorschlag (bearbeitbar, noch nicht übernommen)"))
        self.edit = QPlainTextEdit()
        self.edit.setReadOnly(True)
        layout.addWidget(self.edit, 1)
        self.count = QLabel(f"0 / {MAX_RELATION} Zeichen")
        layout.addWidget(self.count)
        row = QHBoxLayout()
        self.preview_button = QPushButton("Anfrage prüfen && erzeugen…")
        self.preview_button.clicked.connect(self.preview_and_request)
        self.cancel_button = QPushButton("Anfrage abbrechen")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self.cancel_request)
        self.accept_button = QPushButton("In Beziehungseditor übernehmen")
        self.accept_button.setEnabled(False)
        self.accept_button.clicked.connect(self.accept_draft)
        self.close_button = QPushButton("Schließen")
        self.close_button.clicked.connect(self.reject)
        self.close_button.setDefault(True)
        for button in (self.preview_button, self.cancel_button, self.accept_button, self.close_button):
            row.addWidget(button)
        layout.addLayout(row)
        self.edit.textChanged.connect(self._refresh_accept)

    @staticmethod
    def _fields(profile, title, row):
        group = QGroupBox(title)
        grid = QGridLayout(group)
        boxes = {}
        for i, key in enumerate(SUGGESTION_FIELDS):
            box = QCheckBox(FIELD_LABELS[key])
            box.setEnabled(bool(getattr(profile, key).strip()))
            grid.addWidget(box, i // 2, i % 2)
            boxes[key] = box
        row.addWidget(group, 1)
        return boxes

    def _preview(self, request, provider):
        return preview_request(self, request, provider)

    def preview_and_request(self):
        if self.worker is not None:
            return
        try:
            request = build_request(
                self.main, self.contact,
                (k for k, box in self.main_fields.items() if box.isChecked()),
                (k for k, box in self.contact_fields.items() if box.isChecked()),
                locale=self.locale.currentData(),
                existing=self.existing if self.include_existing.isChecked() else None,
            )
            cancelled = Event()
            provider = self.provider_control.create(cancelled=cancelled.is_set)
            if not self._preview(request, provider):
                return
        except (GenerationError, ValueError) as exc:
            self.status.setText(str(exc))
            return
        self.draft = None
        self.edit.clear()
        self.cancelled = cancelled
        self.inputs.setEnabled(False)
        self.edit.setReadOnly(True)
        self.preview_button.setEnabled(False)
        self.accept_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self.status.setText(f"{provider_name(provider)}-Anfrage läuft. Keine automatische Wiederholung.")
        self.usage_label.setText("Nutzungsdaten für diese Anfrage werden erfasst.")
        self.worker = _Worker(request, provider, self, runner=suggest, cancelled=cancelled.is_set)
        self.worker.succeeded.connect(self._receive)
        self.worker.failed.connect(self._failed)
        self.worker.finished.connect(self._finished)
        self.worker.start()

    def _receive(self, draft):
        if self.cancelled.is_set():
            return
        self.draft = draft
        self.edit.setPlainText(draft)
        self.status.setText("Vorschlag erhalten. Bitte sachlich prüfen und bei Bedarf bearbeiten.")

    def _failed(self, message):
        self.status.setText(message)

    def _finished(self):
        worker, self.worker = self.worker, None
        finish_usage(self.usage_label, worker)
        worker.deleteLater()
        if self.cancelled.is_set():
            self.draft = None
            self.edit.clear()
            self.status.setText("Anfrage abgebrochen. Keine automatische Wiederholung.")
        self.inputs.setEnabled(True)
        self.preview_button.setEnabled(True)
        self.cancel_button.setEnabled(False)
        self.edit.setReadOnly(self.draft is None)
        self._refresh_accept()

    def _refresh_accept(self):
        text = self.edit.toPlainText()
        self.count.setText(f"{len(text)} / {MAX_RELATION} Zeichen")
        try:
            validate_draft(text)
            valid = True
        except GenerationError:
            valid = False
        self.accept_button.setEnabled(self.worker is None and self.draft is not None and valid)

    def accept_draft(self):
        if self.worker is not None or self.draft is None:
            return
        try:
            self.accepted_text = validate_draft(self.edit.toPlainText())
        except GenerationError as exc:
            self.status.setText(str(exc))
            return
        self.accept()

    def cancel_request(self):
        if self.worker is not None:
            self.cancelled.set()
            self.cancel_button.setEnabled(False)
            self.status.setText("Abbruch angefordert. Bereits gesendete Anfragen können weiterlaufen.")

    def reject(self):
        if self.worker is not None:
            self.cancel_request()
            return
        super().reject()

    def closeEvent(self, event):
        if self.worker is not None:
            event.ignore()
            self.cancel_request()
        else:
            super().closeEvent(event)
