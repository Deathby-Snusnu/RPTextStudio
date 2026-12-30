"""One-pool workshop preview: explicit disclosure, one request, draft export."""
from __future__ import annotations

import json
from threading import Event
from pathlib import Path

from ai_costs_dialog import add_cost_preview, finish_usage, usage_label
from PySide6.QtCore import QThread, Signal, Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QGridLayout,
    QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPlainTextEdit,
    QPushButton, QSpinBox, QVBoxLayout,
)

from character_generation import (
    GenerationError, PROFILE_FIELDS, MAX_VARIANTS, build_request, discover_catalog, generate,
)
from character_generation_openai import OpenAIProvider  # shared adapter, also used by existing integration tests
from character_provider_dialog import ProviderControl, consent_text, preview_payload, provider_name
from character_pool_kinds import KIND_LABELS, pool_kind
from character_profiles import load_profile
from character_relationships_dialog import RelationshipControl
from character_text_transfer import write_bundle
from character_texts import LOCALES

FIELD_LABELS = {
    "name": "RP-Name", "race": "Volk", "character_class": "Klasse", "gender": "Anrede",
    "specialization": "Spezialisierung", "professions": "Berufe", "lore": "Lore",
    "personality": "Persönlichkeit", "relationships": "Beziehungen",
    "companions": "Begleiter", "music": "Musik", "speech": "Sprachstil",
    "avoid": "Unerwünschte Inhalte",
}
DEFAULT_FIELDS = {"race", "character_class", "specialization", "personality", "speech", "avoid"}


class _Worker(QThread):
    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(self, request, provider, parent=None, *, runner=generate, cancelled=None):
        super().__init__(parent)
        self.request, self.provider, self.runner = request, provider, runner
        self.cancelled = cancelled
        self.usage = getattr(provider, "usage", None)

    def run(self):
        try:
            result = self.runner(self.request, self.provider)
            if self.cancelled is not None and self.cancelled():
                self.failed.emit("Anfrage abgebrochen. Keine automatische Wiederholung.")
            else:
                self.succeeded.emit(result)
        except GenerationError as exc:
            self.failed.emit(str(exc))
        except Exception:
            # Do not expose arbitrary provider exceptions, credentials or payload.
            self.failed.emit("KI-Anfrage fehlgeschlagen. Keine automatische Wiederholung.")
        finally:
            self.provider = None


def preview_request(parent, request, provider):
    dialog = QDialog(parent)
    dialog.setWindowTitle(f"{provider_name(provider)}-Anfrage freigeben")
    dialog.resize(780, 620)
    layout = QVBoxLayout(dialog)
    label = QLabel(consent_text(provider) +
                   " Bitte selbst eingegebene Namen und sensible Angaben kontrollieren. "
                   "Nur die angezeigten Anweisungen und ausgewählten RP-Daten werden gesendet. "
                   "Die Antwort wird nicht automatisch gespeichert. Keine automatische Wiederholung.")
    label.setWordWrap(True)
    layout.addWidget(label)
    payload = QPlainTextEdit()
    payload.setPlainText(preview_payload(provider, request))
    payload.setReadOnly(True)
    layout.addWidget(payload, 1)
    row = QHBoxLayout()
    send = QPushButton(f"An {provider_name(provider)} senden")
    send.clicked.connect(dialog.accept)
    cancel = QPushButton("Abbrechen")
    cancel.clicked.connect(dialog.reject)
    send.setAutoDefault(False)
    cancel.setDefault(True)
    if getattr(provider, "usage", None) is not None:
        add_cost_preview(layout, provider.usage, (provider.payload(request),), send)
    row.addWidget(send)
    row.addWidget(cancel)
    layout.addLayout(row)
    return dialog.exec() == QDialog.Accepted


class GenerationDialog(QDialog):
    """No mutation of a character profile or SavedVariables; export only."""

    def __init__(self, character, addon, parent=None, *, profile_directory=None, selected_pool=None,
                 initial_locale=None):
        super().__init__(parent)
        self.character, self.addon = character, addon
        if initial_locale is not None and initial_locale not in LOCALES:
            raise GenerationError("Keine unterstützte Sprache für diesen Entwurf.")
        self.explicit_pool = initial_locale is not None and selected_pool is None
        self.profile = load_profile(character, profile_directory).profile
        if self.profile is None:
            raise GenerationError("Zuerst ein Charakterprofil speichern.")
        self.catalog = None
        self.worker = None
        self.cancelled = None
        self.drafts = ()
        self.setWindowTitle("Character Workshop · KI-Textentwurf")
        self.resize(820, 730)
        layout = QVBoxLayout(self)
        header = QLabel(f"{character.name} – {character.realm} ({character.account}) · {addon}\n"
                        f"RP-Profil: {self.profile.name}")
        header.setTextFormat(Qt.PlainText)
        header.setWordWrap(True)
        layout.addWidget(header)
        explanation = QLabel("Ein Textpool pro Anfrage. Vorschläge bleiben lokal im Dialog und können als "
                             "separate JSON-Sammlung exportiert werden. Keine automatische Übernahme.")
        explanation.setWordWrap(True)
        layout.addWidget(explanation)
        form = QFormLayout()
        self.locale = QComboBox()
        self.locale.addItems(LOCALES)
        self.pool = QComboBox()
        self.pool.setMinimumContentsLength(25)
        self.pool.setPlaceholderText("Textpool auswählen")
        self.variants = QSpinBox()
        self.variants.setRange(1, MAX_VARIANTS)
        self.variants.setValue(4)
        for label, widget in (("Sprache", self.locale), ("Textpool", self.pool),
                              ("Varianten", self.variants)):
            form.addRow(label, widget)
        layout.addLayout(form)
        self.provider_control = ProviderControl(self)
        self.key, self.model = self.provider_control.key, self.provider_control.model
        layout.addWidget(self.provider_control)

        fields_box = QGroupBox("An die KI übermitteln · Stilregler sind immer enthalten")
        fields_layout = QGridLayout(fields_box)
        self.fields = {}
        for i, key in enumerate(PROFILE_FIELDS):
            box = QCheckBox(FIELD_LABELS[key])
            available = bool(getattr(self.profile, key).strip())
            box.setEnabled(available)
            box.setChecked(available and key in DEFAULT_FIELDS)
            fields_layout.addWidget(box, i // 4, i % 4)
            self.fields[key] = box
        layout.addWidget(fields_box)
        self.fields_box = fields_box
        self.relationships = RelationshipControl(character, self.profile, self, profile_directory=profile_directory)
        layout.addWidget(self.relationships)
        self.status = QLabel()
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.usage_label = usage_label(layout)
        layout.addWidget(QLabel("Validierte Vorschläge (Entwurf, noch nicht gespeichert)"))
        self.result = QPlainTextEdit()
        self.result.setReadOnly(True)
        layout.addWidget(self.result, 1)
        controls = QHBoxLayout()
        self.preview_button = QPushButton("Anfrage prüfen && erzeugen…")
        self.preview_button.clicked.connect(self.preview_and_request)
        self.export_button = QPushButton("Entwurf exportieren…")
        self.export_button.clicked.connect(self.export_draft)
        self.export_button.setEnabled(False)
        self.cancel_button = QPushButton("Anfrage abbrechen")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self.cancel_request)
        close = QPushButton("Schließen")
        close.clicked.connect(self.reject)
        for widget in (self.preview_button, self.export_button, self.cancel_button, close):
            controls.addWidget(widget)
        layout.addLayout(controls)
        if initial_locale is not None:
            self.locale.setCurrentText(initial_locale)
        if selected_pool is not None:
            if selected_pool.locale not in LOCALES:
                raise GenerationError("Keine unterstützte Sprache für diesen Textpool.")
            self.locale.setCurrentText(selected_pool.locale)
        self.locale.currentTextChanged.connect(self.reload_catalog)
        self.pool.currentIndexChanged.connect(self._selection_changed)
        self.reload_catalog()
        if selected_pool is not None:
            identity = (selected_pool.locale, selected_pool.key, selected_pool.context)
            for index in range(self.pool.count()):
                if self.pool.itemData(index).identity == identity:
                    self.pool.setCurrentIndex(index)
                    break
            else:
                raise GenerationError("Gewählter Textpool nicht mehr eindeutig belegt. Bitte neu einlesen.")

    def reload_catalog(self, *_):
        self.pool.clear()
        self.catalog = None
        try:
            self.catalog = discover_catalog(self.character.client_root, self.addon, self.locale.currentText())
            for target in self.catalog.targets:
                kind = KIND_LABELS[pool_kind(self.addon, target.key)]
                self.pool.addItem(f"{kind} · {target.key} ({target.context})", target)
            status = f"{len(self.catalog.targets)} lokal belegte Pools."
            if self.catalog.warnings:
                status += f" {len(self.catalog.warnings)} Quellenhinweise (Tooltip)."
            self.status.setText(status)
            self.status.setToolTip("\n".join(self.catalog.warnings))
        except (GenerationError, OSError):
            self.status.setText("Keine sicher lesbare lokale Quelle für diese Sprache.")
            self.status.setToolTip("")
        if self.explicit_pool:
            self.pool.setCurrentIndex(-1)
        elif self.pool.count():
            self.pool.setCurrentIndex(0)
        self._selection_changed()

    def _selection_changed(self, *_):
        self.preview_button.setEnabled(self.worker is None and self.pool.currentData() is not None)

    def _warn(self, message):
        box = QMessageBox(QMessageBox.Warning, "Character Workshop", message, QMessageBox.Ok, self)
        box.setTextFormat(Qt.PlainText)
        box.exec()

    def _preview(self, request, provider):
        return preview_request(self, request, provider)

    def preview_and_request(self):
        if self.worker is not None or not self.catalog or self.pool.currentData() is None:
            return
        try:
            request = build_request(self.catalog, (self.pool.currentData(),), self.profile,
                                    (key for key, box in self.fields.items() if box.isChecked()),
                                    self.variants.value(), related=self.relationships.selected)
            cancelled = Event()
            provider = self.provider_control.create(cancelled=cancelled.is_set)
            if not self._preview(request, provider):
                return
        except (GenerationError, ValueError) as exc:
            self._warn(str(exc))
            return
        # The approved immutable request is exactly the one passed to the worker.
        self.drafts = ()
        self.result.clear()
        self.export_button.setEnabled(False)
        self.cancelled = cancelled
        self._busy(True)
        self.status.setText(f"{provider_name(provider)}-Anfrage läuft. Keine automatische Wiederholung.")
        self.usage_label.setText("Nutzungsdaten für diese Anfrage werden erfasst.")
        self.worker = _Worker(request, provider, self, cancelled=cancelled.is_set)
        self.worker.succeeded.connect(self._receive)
        self.worker.failed.connect(self._failed)
        self.worker.finished.connect(self._finished)
        self.worker.start()

    def _busy(self, busy):
        for widget in (self.locale, self.pool, self.variants, self.provider_control, self.fields_box, self.relationships):
            widget.setEnabled(not busy)
        self.preview_button.setEnabled(not busy and self.pool.currentData() is not None)
        self.cancel_button.setEnabled(busy)

    def _receive(self, drafts):
        if self.cancelled is not None and self.cancelled.is_set():
            self.status.setText("Anfrage abgebrochen. Keine automatische Wiederholung.")
            return
        self.drafts = drafts
        self.result.setPlainText("\n".join(
            f"{pool.locale} · {pool.key} ({pool.context})\n" + "\n".join(pool.entries)
            for pool in drafts))
        self.status.setText("Entwurf validiert. Bitte inhaltlich prüfen; keine WoW-Datei wurde verändert.")

    def _failed(self, message):
        self.status.setText(message)

    def _finished(self):
        worker, self.worker = self.worker, None
        finish_usage(self.usage_label, worker)
        worker.deleteLater()
        self._busy(False)
        self.export_button.setEnabled(bool(self.drafts))

    def export_draft(self):
        if self.worker or not self.drafts:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "KI-Entwurf als persönliche Sammlung exportieren",
            f"{self.addon}-ki-entwurf.json", "RP-Sammlung (*.json)",
            options=QFileDialog.Option.DontConfirmOverwrite)
        if not path:
            return
        data = {"schema": 1, "addon": self.addon, "pools": [
            {"locale": p.locale, "key": p.key, "context": p.context, "entries": list(p.entries)}
            for p in self.drafts]}
        try:
            write_bundle(Path(path), (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
            self.status.setText("Entwurf exportiert. Import nur über die normale Sammlungsvorschau.")
        except (OSError, ValueError) as exc:
            self._warn(str(exc))

    def cancel_request(self):
        if self.worker is not None:
            self.cancelled.set()
            self.cancel_button.setEnabled(False)
            self.status.setText("Abbruch angefordert. Bereits gesendete Requests können weiterlaufen.")

    def reject(self):
        if self.worker is not None:
            self.cancel_request()
            return
        super().reject()

    def closeEvent(self, event):
        if self.worker is not None:
            event.ignore()
            self.reject()
        else:
            super().closeEvent(event)
