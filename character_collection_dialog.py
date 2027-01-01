"""Multi-pool collection workshop: plan, consent, cancellable run, review."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from threading import Event

from ai_costs_dialog import add_cost_preview, finish_usage, usage_label
from PySide6.QtCore import QThread, Signal, Qt
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QGridLayout, QGroupBox,
    QHeaderView, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPlainTextEdit,
    QProgressBar, QPushButton, QSpinBox, QTabWidget, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from character_collection import (
    MODES, MAX_DRAFT_LINES, MAX_REQUESTS, assert_current, build_job, bundle_bytes,
    capacity_warning, complete_translation_pools, compose_bundle, discover_collection_catalog, estimate, identity,
    prepare_collection_import, read_collection, reconcile_job, reload_collection,
    acknowledge_generation_conflict, run_job, selectable, within_limits,
)
from character_generation import GenerationError, LANGUAGES, MAX_VARIANTS, PROFILE_FIELDS
from character_translation import TranslationRequest
from character_generation_dialog import DEFAULT_FIELDS, FIELD_LABELS
from character_generation_openai import OpenAIProvider
from character_provider_dialog import ProviderControl, consent_text, preview_payload, provider_name
from character_pool_kinds import KIND_LABELS, available_kinds, pool_kind
from character_profiles import load_profile
from character_relationships_dialog import RelationshipControl
from character_revision import GOALS, MAX_NOTE
from character_text_edit_dialog import PoolReviewDialog
from character_text_transfer import apply_transfer, write_bundle
from character_texts import LOCALES
from character_workspace import (
    ReviewRow, Workspace, checkpoint_entry, discard_unreadable_checkpoint, encode_workspace, read_checkpoint, restore_workspace,
    acquire_run_guard, pending_requests, prepare_remaining, workspace_path, write_checkpoint,
)

APPROVE, POOL, ORIGINAL, PROPOSAL = range(4)


class _BatchWorker(QThread):
    step = Signal(int, object)
    outcome = Signal(object)

    def __init__(self, job, provider, cancelled, parent=None, *, offset=0, prior=()):
        super().__init__(parent)
        self.job, self.provider, self.cancelled = job, provider, cancelled
        self.usage = getattr(provider, "usage", None)
        self.offset, self.prior = offset, tuple(prior)
        self.checkpointed = Event()

    def _step(self, completed, drafts):
        self.checkpointed.clear()
        self.step.emit(self.offset + completed, drafts)
        # Do not dispatch another paid request until the GUI has persisted
        # this validated response. A dead event loop must not block forever.
        if not self.checkpointed.wait(timeout=30):
            self.cancelled.set()

    def run(self):
        try:
            result = run_job(self.job, self.provider, cancelled=self.cancelled.is_set,
                             on_step=self._step)
            self.outcome.emit(replace(result, completed=self.offset + result.completed,
                                      total=self.offset + result.total,
                                      drafts=self.prior + result.drafts))
        finally:
            self.provider = None


def preview_job(parent, job, provider, *, resumed=False):
    """Show every exact payload and get one explicitly scoped consent."""
    dialog = QDialog(parent)
    dialog.setWindowTitle("KI-Sammlung · alle Anfragen prüfen")
    dialog.resize(850, 680)
    layout = QVBoxLayout(dialog)
    choices = tuple(target for request in job.requests if hasattr(request, "targets")
                    for target in request.targets)
    if job.mode == "translate":
        choices = tuple(request.target for request in job.requests if isinstance(request, TranslationRequest))
    warning = capacity_warning(job.collection, job.mode, choices)
    request_count = len(job.requests)
    request_description = ("Eine API-Anfrage" if request_count == 1
                           else f"{request_count} aufeinanderfolgende API-Anfragen")
    suggestion_description = f"{job.line_count} " + ("Vorschlag" if job.line_count == 1 else "Vorschläge")
    label = QLabel(f"{MODES[job.mode]}\n{request_description}, "
                   f"bis zu {suggestion_description}. "
                   + consent_text(provider) +
                   " Abbruch stoppt lokale Verarbeitung und weitere Anfragen. Keine automatische Wiederholung."
                   + ("\nNur noch nicht erfolgreich gespeicherte Anfragen. Bereits übermittelte, "
                      "abgebrochene oder ungültig beantwortete Anfragen können dennoch berechnet "
                      "worden sein; ein erneuter Versand kann erneut Kosten verursachen. "
                      "Die Einstellungen und Profildaten dieser neuen Vorschau gelten."
                      if resumed else "")
                   + (f"\n{warning}" if warning else ""))
    label.setWordWrap(True)
    layout.addWidget(label)
    choices = QComboBox()
    for i, request in enumerate(job.requests, 1):
        choices.addItem(f"Anfrage {i} von {len(job.requests)}")
    layout.addWidget(choices)
    edit = QPlainTextEdit()
    edit.setReadOnly(True)
    layout.addWidget(edit, 1)

    def show(index):
        edit.setPlainText(preview_payload(provider, job.requests[index]))

    choices.currentIndexChanged.connect(show)
    show(0)
    row = QHBoxLayout()
    send_label = (f"Eine Anfrage an {provider_name(provider)} senden" if request_count == 1
                  else f"Alle {request_count} Anfragen an {provider_name(provider)} senden")
    send = QPushButton(send_label)
    send.setAutoDefault(False)
    send.clicked.connect(dialog.accept)
    cancel = QPushButton("Abbrechen")
    cancel.setDefault(True)
    cancel.clicked.connect(dialog.reject)
    if getattr(provider, "usage", None) is not None:
        add_cost_preview(layout, provider.usage, (provider.payload(request) for request in job.requests), send)
    row.addWidget(send)
    row.addWidget(cancel)
    layout.addLayout(row)
    return dialog.exec() == QDialog.Accepted


class CollectionDialog(QDialog):
    def __init__(self, character, addon, snapshot, parent=None, *, profile_directory=None,
                 initial_mode=None, initial_locale=None, initial_goal=None, initial_source_locale=None):
        super().__init__(parent)
        if initial_mode is not None and initial_mode not in MODES:
            raise GenerationError("Unbekannte Aufgabe für die KI-Sammlung.")
        if initial_locale is not None and initial_locale not in LOCALES:
            raise GenerationError("Nicht unterstützte Sprache für die KI-Sammlung.")
        if initial_goal is not None and (initial_mode != "revise" or initial_goal not in GOALS):
            raise GenerationError("Ungültiges Überarbeitungsziel.")
        if initial_source_locale is not None and (initial_mode != "translate"
                or initial_source_locale not in LOCALES or initial_source_locale == initial_locale):
            raise GenerationError("Ungültige Quell-/Zielsprachvorgabe für die Übersetzung.")
        self.collection = read_collection(character, addon, snapshot)
        self.profile = load_profile(character, profile_directory).profile
        self.catalog = discover_collection_catalog(character.client_root, addon)
        self.existing = {identity(p): p for p in self.collection.pools}
        self.job = None
        self.run_collection = None
        self.reloaded = False
        self.worker = None
        self.run_guard = None
        self.resume_preparing = False
        self.cancelled = None
        self.outcome = None
        self.drafts = []
        self.backup = None
        self.choices = ()
        self.checkpoint_path = workspace_path(
            character, addon, Path(profile_directory) / "workspaces" if profile_directory is not None else None)
        self.checkpoint_raw = None
        self.checkpoint_error = ""
        self.checkpoint_pending = False
        self.checkpoint_available = True
        self.checkpoint_entry = None
        self.restoring = False
        try:
            self.checkpoint_entry = checkpoint_entry(self.checkpoint_path)
            self.checkpoint_raw = read_checkpoint(self.checkpoint_path)
            self.checkpoint_pending = self.checkpoint_raw is not None
        except (OSError, ValueError):
            self.checkpoint_available = False
            self.checkpoint_pending = True
            self.checkpoint_error = "Lokaler KI-Arbeitsstand ist nicht sicher lesbar. Keine neuen Läufe möglich."
        self.setWindowTitle("KI-Textwerkstatt · KI-Sammlung")
        self.resize(1080, 800)
        layout = QVBoxLayout(self)
        header = QLabel(f"{character.name} – {character.realm} ({character.account}) · {addon}")
        header.setTextFormat(Qt.PlainText)
        header.setWordWrap(True)
        layout.addWidget(header)
        checkpoint_row = QHBoxLayout()
        self.checkpoint_label = QLabel()
        self.checkpoint_label.setTextFormat(Qt.PlainText)
        self.checkpoint_label.setWordWrap(True)
        self.checkpoint_label.setToolTip(str(self.checkpoint_path))
        checkpoint_row.addWidget(self.checkpoint_label, 1)
        self.restore_button = QPushButton("Arbeitsstand wiederherstellen")
        self.restore_button.clicked.connect(self.restore_checkpoint)
        self.discard_checkpoint_button = QPushButton("Arbeitsstand verwerfen…")
        self.discard_checkpoint_button.clicked.connect(self.discard_checkpoint)
        checkpoint_row.addWidget(self.restore_button)
        checkpoint_row.addWidget(self.discard_checkpoint_button)
        layout.addLayout(checkpoint_row)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)

        self.selection_page = QWidget()
        selection = QVBoxLayout(self.selection_page)
        self.tabs.addTab(self.selection_page, "Auswahl und Anfrage")

        self.mode = QComboBox()
        for code, label in MODES.items():
            self.mode.addItem(label, code)
        self.source_language = QComboBox()
        for lang in LOCALES:
            self.source_language.addItem(f"{LANGUAGES[lang]} ({lang})", lang)
        available_sources = {p.locale for p in self.collection.pools}
        if available_sources:
            self.source_language.setCurrentIndex(self.source_language.findData(
                next(lang for lang in LOCALES if lang in available_sources)))
        self.source_language.setToolTip("Nur persönliche Texte der gewählten Quellsprache werden übersetzt.")
        self.variants = QSpinBox()
        self.variants.setRange(1, MAX_VARIANTS)
        self.variants.setValue(4)
        self.goal = QComboBox()
        for value, label in GOALS.items():
            self.goal.addItem(label, value)
        self.note = QLineEdit()
        self.note.setMaxLength(MAX_NOTE)
        self.note.setPlaceholderText("Optionaler Wunsch zur Überarbeitung")
        form = QFormLayout()
        for label, widget in (("Modus", self.mode), ("Quellsprache (Übersetzung)", self.source_language),
                              ("Varianten pro Pool", self.variants), ("Überarbeitungsziel", self.goal),
                              ("Zusatzwunsch", self.note)):
            form.addRow(label, widget)
        selection.addLayout(form)
        self.provider_control = ProviderControl(self)
        self.key, self.model = self.provider_control.key, self.provider_control.model
        selection.addWidget(self.provider_control)

        self.fields = {}
        self.fields_box = QGroupBox("Übermittelte Profildaten · Stilregler aus gespeichertem Profil")
        field_layout = QGridLayout(self.fields_box)
        if self.profile is None:
            hint = QLabel("Kein Charakterprofil gespeichert. Überarbeitung und Übersetzung vorhandener Texte sind möglich.")
            hint.setWordWrap(True)
            field_layout.addWidget(hint, 0, 0)
            if self.existing:
                self.mode.setCurrentIndex(self.mode.findData("revise"))
        else:
            for i, key in enumerate(PROFILE_FIELDS):
                check = QCheckBox(FIELD_LABELS[key])
                available = bool(getattr(self.profile, key).strip())
                check.setEnabled(available)
                check.setChecked(available and key in DEFAULT_FIELDS)
                field_layout.addWidget(check, i // 4, i % 4)
                self.fields[key] = check
        selection.addWidget(self.fields_box)
        self.relationships = RelationshipControl(character, self.profile, self, profile_directory=profile_directory)
        selection.addWidget(self.relationships)

        filters = QHBoxLayout()
        self.language = QComboBox()
        self.language.addItem("Alle (Ziel-)Sprachen", "")
        for lang in LOCALES:
            self.language.addItem(lang, lang)
        self.kind = QComboBox()
        self.kind.addItem("Alle Bereiche", "")
        for kind in available_kinds(addon):
            self.kind.addItem(KIND_LABELS[kind], kind)
        self.search = QLineEdit()
        self.search.setPlaceholderText("RP-Schlüssel filtern")
        filters.addWidget(self.language)
        filters.addWidget(self.kind)
        filters.addWidget(self.search, 1)
        selection.addLayout(filters)
        self.pools = QTableWidget(0, 6)
        self.pools.setHorizontalHeaderLabels(("Auswahl", "Sprache", "Bereich", "RP-Schlüssel", "Kontext", "Vorhanden"))
        self.pools.setSortingEnabled(False)
        header = self.pools.horizontalHeader()
        for column in (0, 1, 2, 4, 5):
            header.setSectionResizeMode(column, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.Stretch)
        selection.addWidget(self.pools, 1)
        row = QHBoxLayout()
        self.select_button = QPushButton("Sichtbare im Lauf-Limit markieren")
        self.select_button.clicked.connect(self.select_visible)
        self.clear_button = QPushButton("Auswahl aufheben")
        self.clear_button.clicked.connect(self.clear_selection)
        row.addWidget(self.select_button)
        row.addWidget(self.clear_button)
        row.addStretch()
        self.count = QLabel()
        row.addWidget(self.count)
        selection.addLayout(row)
        self.hint = QLabel()
        self.hint.setTextFormat(Qt.PlainText)
        self.hint.setWordWrap(True)
        selection.addWidget(self.hint)
        self.start_button = QPushButton("Anfrageplan prüfen…")
        self.start_button.clicked.connect(self.start)
        selection.addWidget(self.start_button)

        self.review_page = QWidget()
        review_layout = QVBoxLayout(self.review_page)
        self.tabs.addTab(self.review_page, "Vorschläge prüfen")
        self.review = QTableWidget(0, 4)
        self.review.setHorizontalHeaderLabels(("Freigabe", "Pool · Zeile", "Original / Quelltext", "Vorschlag (bearbeitbar)"))
        self.review.setSortingEnabled(False)
        header = self.review.horizontalHeader()
        header.setSectionResizeMode(APPROVE, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(POOL, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(ORIGINAL, QHeaderView.Stretch)
        header.setSectionResizeMode(PROPOSAL, QHeaderView.Stretch)
        self.review.setWordWrap(True)
        review_layout.addWidget(self.review, 1)
        self.originals_view = QPlainTextEdit()
        self.originals_view.setReadOnly(True)
        self.originals_view.setMaximumHeight(95)
        self.originals_view.setPlaceholderText("Vorhandenen Pool durch Auswahl einer Vorschlagszeile ansehen.")
        review_layout.addWidget(self.originals_view)
        row = QHBoxLayout()
        self.approve_all_button = QPushButton("Alle Vorschläge freigeben")
        self.approve_all_button.clicked.connect(lambda: self.mark_approvals(True))
        self.approve_none_button = QPushButton("Alle Freigaben aufheben")
        self.approve_none_button.clicked.connect(lambda: self.mark_approvals(False))
        row.addWidget(self.approve_all_button)
        row.addWidget(self.approve_none_button)
        self.approve_pool_button = QPushButton("Diesen Zielpool freigeben")
        self.approve_pool_button.clicked.connect(lambda: self.mark_pool(True))
        self.unapprove_pool_button = QPushButton("Zielpool abwählen")
        self.unapprove_pool_button.clicked.connect(lambda: self.mark_pool(False))
        row.addWidget(self.approve_pool_button)
        row.addWidget(self.unapprove_pool_button)
        self.review_conflict_button = QPushButton("Konfliktpool prüfen…")
        self.review_conflict_button.clicked.connect(self.review_conflict)
        self.copy_conflicts_button = QPushButton("Konfliktentwürfe kopieren")
        self.copy_conflicts_button.clicked.connect(self.copy_conflicts)
        self.copy_drafts_button = QPushButton("Alle Entwürfe als Text kopieren")
        self.copy_drafts_button.clicked.connect(self.copy_drafts)
        row.addStretch()
        self.approval_count = QLabel()
        row.addWidget(self.approval_count)
        review_layout.addLayout(row)
        conflict_row = QHBoxLayout()
        for button in (self.review_conflict_button, self.copy_conflicts_button, self.copy_drafts_button):
            conflict_row.addWidget(button)
        conflict_row.addStretch()
        review_layout.addLayout(conflict_row)
        self.save_hint = QLabel()
        self.save_hint.setWordWrap(True)
        review_layout.addWidget(self.save_hint)
        row = QHBoxLayout()
        self.export_button = QPushButton("Freigegebene Sammlung exportieren…")
        self.export_button.clicked.connect(self.export_approved)
        self.apply_button = QPushButton("Freigegebene Änderungen prüfen…")
        self.apply_button.clicked.connect(self.apply_approved)
        self.resume_button = QPushButton("Fehlende Anfragen fortsetzen…")
        self.resume_button.clicked.connect(self.prepare_resume)
        self.reset_button = QPushButton("Neuen Lauf vorbereiten…")
        self.reset_button.clicked.connect(self.reset)
        for button in (self.export_button, self.apply_button, self.resume_button, self.reset_button):
            row.addWidget(button)
        review_layout.addLayout(row)
        self.tabs.setTabEnabled(1, False)

        self.progress = QProgressBar()
        self._idle_progress()
        layout.addWidget(self.progress)
        self.status = QLabel("Keine KI-Anfrage gestartet.")
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.usage_label = usage_label(layout)
        row = QHBoxLayout()
        self.cancel_button = QPushButton("Lauf abbrechen")
        self.cancel_button.clicked.connect(self.cancel_run)
        self.close_button = QPushButton("Schließen")
        self.close_button.clicked.connect(self.reject)
        self.reload_button = QPushButton("SavedVariables neu einlesen")
        self.reload_button.clicked.connect(self.reload_saved_variables)
        row.addWidget(self.reload_button)
        row.addStretch()
        row.addWidget(self.cancel_button)
        row.addWidget(self.close_button)
        layout.addLayout(row)

        # Task shortcuts only prefill controls. No pool is selected and no
        # request or checkpoint restoration is started by opening the dialog.
        if initial_mode is not None:
            self.mode.setCurrentIndex(self.mode.findData(initial_mode))
        if initial_locale is not None:
            self.language.setCurrentIndex(self.language.findData(initial_locale))
        if initial_source_locale is not None:
            self.source_language.setCurrentIndex(self.source_language.findData(initial_source_locale))
        if initial_goal is not None:
            self.goal.setCurrentIndex(self.goal.findData(initial_goal))
        self.mode.currentIndexChanged.connect(self.rebuild_choices)
        self.source_language.currentIndexChanged.connect(self.rebuild_choices)
        self.variants.valueChanged.connect(self.refresh_selection)
        self.language.currentIndexChanged.connect(self.filter_choices)
        self.kind.currentIndexChanged.connect(self.filter_choices)
        self.search.textChanged.connect(self.filter_choices)
        self.pools.cellChanged.connect(self.refresh_selection)
        self.review.cellChanged.connect(self.review_changed)
        self.review.currentCellChanged.connect(self.show_original_pool)
        self.rebuild_choices()
        self.refresh_review()
        self.refresh_checkpoint()

    def refresh_checkpoint(self):
        if self.checkpoint_error:
            message = self.checkpoint_error
        elif self.checkpoint_pending:
            message = "Lokaler Arbeitsstand vorhanden. Wiederherstellen oder ausdrücklich verwerfen."
        elif self.job is not None:
            message = "KI-Arbeitsstand lokal gespeichert. Beim Schließen bleiben Entwürfe und Freigaben erhalten."
        else:
            message = "KI-Arbeitsstände werden lokal automatisch gespeichert (keine Zugangsdaten oder KI-Anfragen)."
        self.checkpoint_label.setText(message)
        self.restore_button.setVisible(self.checkpoint_pending)
        self.restore_button.setEnabled(self.checkpoint_available)
        self.discard_checkpoint_button.setVisible(self.checkpoint_pending)

    def workspace(self):
        rows = tuple(ReviewRow(draft, self.review.item(i, PROPOSAL).text(),
                              self.review.item(i, APPROVE).checkState() == Qt.Checked
                              and draft.identity not in self.job.conflicts)
                     for i, draft in enumerate(self.drafts))
        return Workspace(self.job, self.run_collection, self.progress.value(), rows)

    def persist_checkpoint(self):
        if self.job is None or self.restoring:
            return True
        try:
            raw = encode_workspace(self.checkpoint_path, self.workspace())
            write_checkpoint(self.checkpoint_path, raw, self.checkpoint_raw)
            self.checkpoint_raw = raw
            self.checkpoint_error = ""
        except (OSError, ValueError) as exc:
            self.checkpoint_error = "Arbeitsstand NICHT aktuell gespeichert: " + str(exc)
            self.refresh_checkpoint()
            return False
        self.refresh_checkpoint()
        return True

    def clear_checkpoint(self):
        try:
            if not self.checkpoint_available:
                discard_unreadable_checkpoint(self.checkpoint_path, self.checkpoint_entry)
            else:
                write_checkpoint(self.checkpoint_path, None, self.checkpoint_raw,
                                 missing_ok=self.backup is not None)
        except (OSError, ValueError) as exc:
            prefix = "Änderungen wurden gespeichert. " if self.backup is not None else ""
            self._warn(prefix + "Lokaler Arbeitsstand konnte nicht entfernt werden: " + str(exc))
            return False
        self.checkpoint_raw = None
        self.checkpoint_pending = False
        self.checkpoint_available = True
        self.checkpoint_entry = None
        self.checkpoint_error = ""
        self.refresh_checkpoint()
        return True

    def discard_checkpoint(self):
        if self.job is not None or not self.checkpoint_pending:
            return
        if self._confirm("Den gespeicherten KI-Arbeitsstand mit allen Entwürfen und Freigaben endgültig löschen?"):
            if self.clear_checkpoint():
                self.refresh_selection()

    def restore_checkpoint(self):
        if self.job is not None or not self.checkpoint_pending or not self.checkpoint_available:
            return
        try:
            if read_checkpoint(self.checkpoint_path) != self.checkpoint_raw:
                raise GenerationError("Arbeitsstand wurde inzwischen geändert. Dialog neu öffnen.")
            saved = restore_workspace(self.checkpoint_path, self.checkpoint_raw, self.collection, self.catalog)
        except (OSError, ValueError) as exc:
            self._warn("Wiederherstellung fehlgeschlagen. Der Arbeitsstand bleibt auf der Festplatte: " + str(exc))
            return
        self.restoring = True
        try:
            self.job, self.run_collection = saved.job, saved.original
            self.collection = self.job.collection
            self.existing = {identity(p): p for p in self.collection.pools}
            self.reloaded = True
            self.checkpoint_pending = False
            self.mode.setCurrentIndex(self.mode.findData(self.job.mode))
            self.selection_page.setEnabled(False)
            self.tabs.setTabEnabled(1, True)
            self.tabs.setCurrentIndex(1)
            self._request_progress(len(self.job.requests))
            self.receive(saved.completed, tuple(row.draft for row in saved.rows))
            self.review.blockSignals(True)
            try:
                for i, row in enumerate(saved.rows):
                    self.review.item(i, PROPOSAL).setText(row.edited)
                    self.review.item(i, APPROVE).setCheckState(Qt.Checked if row.approved else Qt.Unchecked)
                    self.review.resizeRowToContents(i)
            finally:
                self.review.blockSignals(False)
            self.update_conflict_rows()
            self.refresh_review()
            self.status.setText(f"Arbeitsstand wiederhergestellt: {saved.completed}/{len(self.job.requests)} "
                                "Anfragen erfolgreich gespeichert. Keine neue KI-Anfrage. "
                                "Geänderte Textpools müssen erneut geprüft werden.")
        finally:
            self.restoring = False
        self.persist_checkpoint()

    @staticmethod
    def _check():
        item = QTableWidgetItem()
        item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
        item.setCheckState(Qt.Unchecked)
        return item

    @staticmethod
    def _text(value, editable=False):
        item = QTableWidgetItem(value)
        item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled |
                      (Qt.ItemIsEditable if editable else Qt.NoItemFlags))
        return item

    def _warn(self, message):
        box = QMessageBox(QMessageBox.Warning, "KI-Sammlung", message, QMessageBox.Ok, self)
        box.setTextFormat(Qt.PlainText)
        box.exec()

    def _confirm(self, message):
        return QMessageBox.question(self, "KI-Sammlung", message, QMessageBox.Yes | QMessageBox.No,
                                    QMessageBox.No) == QMessageBox.Yes

    def rebuild_choices(self, *_):
        mode = self.mode.currentData()
        self.variants.setEnabled(mode not in ("revise", "translate"))
        self.source_language.setEnabled(mode == "translate")
        self.fields_box.setTitle("Übermittelte Profildaten · Quellstimme hat Vorrang"
                                 if mode == "translate" else
                                 "Übermittelte Profildaten · Stilregler aus gespeichertem Profil")
        self.goal.setEnabled(mode == "revise")
        self.note.setEnabled(mode == "revise")
        self.choices = selectable(self.collection, self.catalog, mode, source_locale=self.source_language.currentData())
        self.pools.setHorizontalHeaderItem(5, self._text("Quellzeilen" if mode == "translate" else "Vorhanden"))
        self.pools.blockSignals(True)
        self.pools.setRowCount(len(self.choices))
        for i, choice in enumerate(self.choices):
            prior = self.existing.get(identity(choice))
            self.pools.setItem(i, 0, self._check())
            for col, value in enumerate((choice.locale, KIND_LABELS[pool_kind(self.collection.addon, choice.key)],
                                         choice.key, choice.context, str(len(choice.entries) if mode == "translate" else len(prior.entries) if prior else 0)), 1):
                self.pools.setItem(i, col, self._text(value))
        self.pools.blockSignals(False)
        self.filter_choices()

    def filter_choices(self, *_):
        lang, kind, search = self.language.currentData(), self.kind.currentData(), self.search.text().casefold().strip()
        for i, choice in enumerate(self.choices):
            self.pools.setRowHidden(i, bool((lang and choice.locale != lang) or
                (kind and pool_kind(self.collection.addon, choice.key) != kind) or
                (search and search not in choice.key.casefold())))
        self.refresh_selection()

    def selected(self):
        return tuple(choice for i, choice in enumerate(self.choices)
                     if self.pools.item(i, 0).checkState() == Qt.Checked)

    def refresh_selection(self, *_):
        if self.resume_preparing and self.job is not None:
            pending = pending_requests(self.job, self.progress.value())
            self.count.setText(f"{self.progress.value()} erfolgreich · {len(pending)} offen")
            self.hint.setText("Der ursprüngliche Pool-/Zeilenplan bleibt fest. "
                              "Nur offene Anfragen werden mit den jetzt ausgewählten KI- und "
                              "Profilangaben neu vorbereitet. Vor Versand alle Payloads erneut prüfen. "
                              "Frühere, nicht erfolgreich gespeicherte Anfragen können bereits Kosten verursacht haben.")
            self.start_button.setEnabled(bool(pending) and self.worker is None)
            return
        mode, choices, variants = self.mode.currentData(), self.selected(), self.variants.value()
        requests, lines = estimate(mode, choices, variants)
        fits = within_limits(mode, choices, variants)
        hidden = sum(self.pools.isRowHidden(i) and self.pools.item(i, 0).checkState() == Qt.Checked
                     for i in range(len(self.choices)))
        pool_count = f"{len(choices)} " + ("Pool" if len(choices) == 1 else "Pools")
        request_count = f"{requests} " + ("Anfrage" if requests == 1 else "Anfragen")
        line_count = f"{lines} " + ("Zeile" if lines == 1 else "Zeilen")
        self.count.setText(f"{pool_count} ({hidden} ausgeblendet) · {request_count} · {line_count}")
        hint = {
            "missing": "Vorhandene persönliche Pools sind von der Auswahl ausgeschlossen.",
            "append": "Freigegebene neue Varianten werden an vorhandene Texte angehängt.",
            "replace": "Achtung: Freigegebene neue Varianten ersetzen sämtliche alten Zeilen des jeweiligen Pools.",
            "revise": "Alle Originalzeilen der markierten Pools werden gruppenweise übermittelt; nur freigegebene Änderungen werden ersetzt.",
            "translate": "Nur fehlende, lokal belegte Zielpools mit passenden Platzhaltern. "
                         "Alle Quellzeilen werden übertragen; bestehende Übersetzungen bleiben erhalten. "
                         "Nur vollständige Zielpools können freigegeben werden.",
        }[mode]
        if mode == "translate" and not self.choices:
            hint += " Keine passenden fehlenden Zielpools für diese Quellsprache."
        hint += f" Lauf-Limit: {MAX_REQUESTS} Anfragen, {MAX_DRAFT_LINES} Vorschläge."
        if not fits:
            hint += " Auswahl zu groß."
        warning = capacity_warning(self.collection, mode, choices)
        if warning:
            hint += " " + warning
        if mode != "revise" and self.catalog.warnings:
            hint += f" {len(self.catalog.warnings)} Quellenhinweise (Tooltip)."
        self.hint.setText(hint)
        self.hint.setToolTip("\n".join(self.catalog.warnings) if mode != "revise" else "")
        self.start_button.setEnabled(bool(choices) and fits and (mode in ("revise", "translate") or self.profile is not None)
                                     and self.job is None and self.checkpoint_available
                                     and not self.checkpoint_pending)

    def select_visible(self):
        self.pools.blockSignals(True)
        current = list(self.selected())
        for i, choice in enumerate(self.choices):
            if self.pools.isRowHidden(i) or choice in current:
                continue
            if within_limits(self.mode.currentData(), (*current, choice), self.variants.value()):
                self.pools.item(i, 0).setCheckState(Qt.Checked)
                current.append(choice)
        self.pools.blockSignals(False)
        self.refresh_selection()

    def clear_selection(self):
        self.pools.blockSignals(True)
        for i in range(self.pools.rowCount()):
            self.pools.item(i, 0).setCheckState(Qt.Unchecked)
        self.pools.blockSignals(False)
        self.refresh_selection()

    def _preview(self, job, provider):
        return preview_job(self, job, provider, resumed=self.resume_preparing)

    def set_resume_controls(self, preparing):
        self.resume_preparing = preparing
        for widget in (self.language, self.kind, self.search, self.pools,
                       self.select_button, self.clear_button):
            widget.setVisible(not preparing)
        self.mode.setEnabled(not preparing)
        self.variants.setEnabled(not preparing and self.mode.currentData() not in ("revise", "translate"))
        self.source_language.setEnabled(not preparing and self.mode.currentData() == "translate")
        self.start_button.setText("Fehlende Anfragen prüfen…" if preparing else "Anfrageplan prüfen…")
        self.tabs.setTabText(0, "Fortsetzen vorbereiten" if preparing else "Auswahl und Anfrage")

    def prepare_resume(self):
        if self.worker is not None or self.job is None or self.backup is not None:
            return
        pending = pending_requests(self.job, self.progress.value())
        if not pending:
            return
        self.selection_page.setEnabled(True)
        self.mode.setCurrentIndex(self.mode.findData(self.job.mode))
        if self.job.mode == "translate":
            self.source_language.setCurrentIndex(self.source_language.findData(pending[0].source_locale))
        elif self.job.mode in ("append", "missing", "replace"):
            self.variants.setValue(pending[0].variants)
        self.set_resume_controls(True)
        self.refresh_selection()
        self.tabs.setCurrentIndex(0)
        self.status.setText("Fortsetzung vorbereiten: KI-Anbieter und freigegebene Profildaten prüfen. "
                            "Vorhandene Entwürfe und Freigaben bleiben erhalten.")

    def _idle_progress(self):
        # A non-zero internal maximum avoids the indeterminate busy animation;
        # the label must not imply a request was planned or sent.
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.progress.setFormat("Kein Lauf gestartet")

    def _request_progress(self, total):
        self.progress.setRange(0, total)
        self.progress.setValue(0)
        self.progress.setFormat("%v/%m Anfrage" if total == 1 else "%v/%m Anfragen")

    def _release_run_guard(self):
        if self.run_guard is not None:
            self.run_guard.close()
            self.run_guard = None

    def _start_worker(self, job, provider, cancelled, *, offset=0):
        self.cancelled = cancelled
        self.outcome = None
        self.selection_page.setEnabled(False)
        self.set_resume_controls(False)
        self.tabs.setTabEnabled(1, True)
        self.tabs.setCurrentIndex(1)
        execution = ("Eine Anfrage wird ausgeführt." if len(job.requests) == 1
                     else f"{len(job.requests)} Anfragen werden ausgeführt.")
        self.status.setText(f"{provider_name(provider)}-Lauf gestartet: {offset} erfolgreich. "
                            f"{execution} Keine automatische Wiederholung.")
        self.usage_label.setText("Nutzungsdaten für diesen Ausführungsversuch werden erfasst; frühere Läufe nicht enthalten.")
        self.worker = _BatchWorker(job, provider, cancelled, self, offset=offset, prior=self.drafts)
        self.worker.step.connect(self.receive)
        self.worker.outcome.connect(self.finish_outcome)
        self.worker.finished.connect(self._finished)
        self.refresh_review()
        self.worker.start()

    def start_remaining(self):
        if (not self.resume_preparing or self.worker is not None or self.job is None
                or self.backup is not None):
            return
        # Re-read immediately before planning; sticky conflicts reset affected
        # approvals. A restore alone never authorizes an outbound request.
        if not self.reload_saved_variables():
            return
        try:
            catalog = discover_collection_catalog(self.collection.character.client_root, self.collection.addon)
            job = prepare_remaining(self.workspace(), catalog, self.profile,
                                    (k for k, box in self.fields.items() if box.isChecked()),
                                    goal=self.goal.currentData(), note=self.note.text(),
                                    related=self.relationships.selected)
            cancelled = Event()
            provider = self.provider_control.create(cancelled=cancelled.is_set)
            if not self._preview(job, provider):
                return
            self.run_guard = acquire_run_guard(self.checkpoint_path)
            assert_current(job.collection)
            # Even while the consent dialog is open, installed AddOn sources
            # can change. Recheck the exact plan before dispatch.
            rechecked = prepare_remaining(
                self.workspace(),
                discover_collection_catalog(self.collection.character.client_root, self.collection.addon),
                self.profile, (k for k, box in self.fields.items() if box.isChecked()),
                goal=self.goal.currentData(), note=self.note.text(), related=self.relationships.selected)
            if rechecked.requests != job.requests:
                raise GenerationError("Anfrageplan wurde geändert. Bitte erneut prüfen.")
            if not self.persist_checkpoint():
                raise GenerationError("Fortsetzung nicht gestartet: Arbeitsstand kann nicht sicher gespeichert werden.")
        except (OSError, ValueError) as exc:
            self._release_run_guard()
            self._warn(str(exc))
            return
        self._start_worker(job, provider, cancelled, offset=self.progress.value())

    def start(self):
        if self.resume_preparing:
            self.start_remaining()
            return
        if (self.job is not None or self.worker is not None or self.checkpoint_pending
                or not self.checkpoint_available):
            return
        try:
            job = build_job(self.collection, self.catalog, self.mode.currentData(), self.selected(),
                            self.profile, (k for k, box in self.fields.items() if box.isChecked()),
                            self.variants.value(), goal=self.goal.currentData(), note=self.note.text(),
                            source_locale=self.source_language.currentData(), related=self.relationships.selected)
            cancelled = Event()
            provider = self.provider_control.create(cancelled=cancelled.is_set)
            if not self._preview(job, provider):
                return
            self.run_guard = acquire_run_guard(self.checkpoint_path)
            assert_current(self.collection)
        except (OSError, ValueError) as exc:
            self._release_run_guard()
            self._warn(str(exc))
            return
        self.job, self.cancelled = job, cancelled
        self.run_collection = job.collection
        self._request_progress(len(job.requests))
        if not self.persist_checkpoint():
            self.job, self.run_collection, self.cancelled = None, None, None
            self._idle_progress()
            self._release_run_guard()
            self._warn("Lauf nicht gestartet: Arbeitsstand kann nicht sicher gespeichert werden.")
            self.refresh_selection()
            return
        self._start_worker(job, provider, cancelled)

    def receive(self, completed, drafts):
        self.review.blockSignals(True)
        try:
            for draft in drafts:
                i = len(self.drafts)
                self.drafts.append(draft)
                self.review.insertRow(i)
                self.review.setItem(i, APPROVE, self._check())
                self.review.setItem(i, POOL, self._text(" · ".join(draft.identity) + f" · {draft.index + 1}"))
                self.review.setItem(i, ORIGINAL, self._text(draft.original or ""))
                self.review.setItem(i, PROPOSAL, self._text(draft.text, editable=True))
                self.review.resizeRowToContents(i)
        finally:
            self.review.blockSignals(False)
        self.progress.setValue(completed)
        if self.worker is not None:
            finish_usage(self.usage_label, self.worker)
        self.refresh_review()
        try:
            if not self.persist_checkpoint() and self.worker is not None:
                self.cancelled.set()
                self.cancel_button.setEnabled(False)
        finally:
            if self.worker is not None:
                self.worker.checkpointed.set()

    def finish_outcome(self, result):
        self.outcome = result
        if result.status == "completed":
            message = "Lauf abgeschlossen."
        elif result.status == "cancelled":
            message = "Lauf abgebrochen; keine weiteren Requests. Bereits gesendete Anfragen können serverseitig weiterlaufen (Cloud ggf. mit Kosten)."
        else:
            message = "Lauf bei einer fehlgeschlagenen Anfrage gestoppt: " + result.error
        if self.checkpoint_error:
            message += " Achtung: letzter Arbeitsstand nicht sicher gespeichert."
        unit = "Anfrage" if result.total == 1 else "Anfragen"
        self.status.setText(f"{message} {result.completed}/{result.total} {unit} erfolgreich. "
                            "Vorhandene Vorschläge können geprüft werden.")

    def _finished(self):
        worker, self.worker = self.worker, None
        finish_usage(self.usage_label, worker)
        worker.deleteLater()
        try:
            self.refresh_review()
            self.persist_checkpoint()
        finally:
            self._release_run_guard()

    def cancel_run(self):
        if self.worker is not None:
            self.cancelled.set()
            self.cancel_button.setEnabled(False)
            self.status.setText("Abbruch angefordert. Es werden keine weiteren Anfragen gestartet.")

    def reload_saved_variables(self):
        if self.worker is not None:
            return False
        try:
            if self.job is not None:
                job = reconcile_job(self.job)
                collection = job.collection
            else:
                job = None
                collection = reload_collection(self.collection)
        except (OSError, ValueError) as exc:
            self._warn("Neu einlesen fehlgeschlagen. Bisherige Vorschläge und Freigaben bleiben erhalten. " + str(exc))
            return False
        selected = self.selected() if job is None else ()
        old = self.existing
        self.collection, self.job = collection, job
        self.reloaded = True
        self.existing = {identity(p): p for p in collection.pools}
        if job is None:
            self.rebuild_choices()
            self.pools.blockSignals(True)
            for i, choice in enumerate(self.choices):
                coord = identity(choice)
                if choice in selected and old.get(coord) == self.existing.get(coord):
                    self.pools.item(i, 0).setCheckState(Qt.Checked)
            self.pools.blockSignals(False)
            self.refresh_selection()
        else:
            self.update_conflict_rows()
            self.show_original_pool(self.review.currentRow())
        blocked = self.blocked_draft_pools()
        self.status.setText(f"SavedVariables neu eingelesen. {len(blocked)} Konfliktpools mit Vorschlägen. "
                            "Keine KI-Anfrage und keine Dateiänderung; bisherige Entwürfe bleiben erhalten.")
        self.refresh_review()
        if self.resume_preparing:
            self.refresh_selection()
        return self.persist_checkpoint()

    def blocked_draft_pools(self):
        return {d.identity for d in self.drafts if self.job and d.identity in self.job.conflicts}

    def update_conflict_rows(self):
        self.review.blockSignals(True)
        try:
            for i, draft in enumerate(self.drafts):
                blocked = draft.identity in self.job.conflicts
                approve = self.review.item(i, APPROVE)
                if blocked:
                    approve.setCheckState(Qt.Unchecked)
                    approve.setFlags(approve.flags() & ~Qt.ItemIsUserCheckable)
                    approve.setToolTip("Seit dem Einlesen veränderter Pool; Freigabe zurückgesetzt.")
                else:
                    approve.setFlags(approve.flags() | Qt.ItemIsUserCheckable)
                    approve.setToolTip("")
                self.review.item(i, POOL).setText(
                    ("KONFLIKT · " if blocked else "") + " · ".join(draft.identity) + f" · {draft.index + 1}")
        finally:
            self.review.blockSignals(False)

    @staticmethod
    def _pool_text(pool):
        return "\n".join(pool.entries) if pool else "Kein vorhandener persönlicher Pool."

    def _review_changed_target(self, coord):
        dialog = QDialog(self)
        dialog.setWindowTitle("Konfliktpool · neue Freigabe")
        dialog.resize(780, 520)
        layout = QVBoxLayout(dialog)
        title = QLabel(" · ".join(coord))
        title.setTextFormat(Qt.PlainText)
        layout.addWidget(title)
        layout.addWidget(QLabel("Stand beim Erzeugen der Vorschläge"))
        before = QPlainTextEdit()
        before.setReadOnly(True)
        original = {identity(p): p for p in self.run_collection.pools}
        before.setPlainText(self._pool_text(original.get(coord)))
        layout.addWidget(before, 1)
        layout.addWidget(QLabel("Aktuell eingelesener Stand"))
        after = QPlainTextEdit()
        after.setReadOnly(True)
        after.setPlainText(self._pool_text(self.existing.get(coord)))
        layout.addWidget(after, 1)
        meaning = ("Freigegebene Vorschläge werden an die aktuellen Texte angehängt."
                   if self.job.mode == "append" else
                   "Achtung: Freigegebene Vorschläge ersetzen sämtliche aktuellen Zeilen dieses Pools.")
        note = QLabel(meaning + " Die Vorschläge werden noch nicht übernommen; alle Freigaben dieses Pools müssen neu gesetzt werden.")
        note.setWordWrap(True)
        layout.addWidget(note)
        row = QHBoxLayout()
        accept = QPushButton("Aktuellen Stand für neue Freigabe verwenden")
        accept.setAutoDefault(False)
        accept.clicked.connect(dialog.accept)
        cancel = QPushButton("Abbrechen")
        cancel.setDefault(True)
        cancel.clicked.connect(dialog.reject)
        row.addWidget(accept)
        row.addWidget(cancel)
        layout.addLayout(row)
        return dialog.exec() == QDialog.Accepted

    def review_conflict(self):
        row = self.review.currentRow()
        if self.worker is not None or not self.job or not 0 <= row < len(self.drafts):
            return
        coord = self.drafts[row].identity
        if coord not in self.job.conflicts or self.job.mode not in ("append", "replace"):
            return
        try:
            assert_current(self.collection)
            if not self._review_changed_target(coord):
                return
            self.job = acknowledge_generation_conflict(self.job, coord, confirmed=True)
        except (OSError, ValueError) as exc:
            self._warn(str(exc))
            return
        self.update_conflict_rows()
        self.show_original_pool(row)
        self.status.setText("Aktueller Poolstand bestätigt. Vorschläge dieses Pools bitte erneut einzeln freigeben.")
        self.persist_checkpoint()

    def copy_conflicts(self):
        self._copy_draft_text(self.blocked_draft_pools(), "Konfliktentwürfe")

    def copy_drafts(self):
        self._copy_draft_text({d.identity for d in self.drafts}, "Alle Entwürfe")

    def _copy_draft_text(self, coords, label):
        if self.worker is not None or not self.job or not coords:
            return
        # Plain text, deliberately not an importable collection. Keep manually
        # edited proposals available for a new review, even when import is blocked.
        groups = {}
        for i, draft in enumerate(self.drafts):
            if draft.identity in coords:
                groups.setdefault(draft.identity, []).append(self.review.item(i, PROPOSAL).text())
        text = "\n\n".join(" · ".join(coord) + "\n" + "\n".join(lines)
                            for coord, lines in sorted(groups.items()))
        QApplication.clipboard().setText(text)
        self.status.setText(label + " als Klartext kopiert (keine importierbare Sammlung).")

    def show_original_pool(self, row, *_):
        if not 0 <= row < len(self.drafts):
            self.originals_view.clear()
            return
        coord = self.drafts[row].identity
        prior = self.existing.get(coord)
        blocked = self.job is not None and coord in self.job.conflicts
        if self.job and self.job.mode == "translate":
            request = next(r for r in self.job.requests if (r.locale, r.key, r.context) == coord)
            source = self.existing.get((request.source_locale, coord[1], coord[2]))
            details = f"Quellpool: {request.source_locale} → {coord[0]}\n" + self._pool_text(source)
            if blocked:
                details += "\nAktueller Zielpool:\n" + self._pool_text(prior)
        else:
            details = self._pool_text(prior)
        if blocked:
            details = "KONFLIKT: aktueller Stand (Vorschläge basieren auf dem früheren Lauf).\n" + details
        self.originals_view.setPlainText(details)
        self.refresh_review()

    def review_changed(self, row, column):
        if (column == PROPOSAL or (column == APPROVE and self.job and 0 <= row < len(self.drafts)
                                   and self.drafts[row].identity in self.job.conflicts)) and 0 <= row < len(self.drafts):
            self.review.blockSignals(True)
            self.review.item(row, APPROVE).setCheckState(Qt.Unchecked)
            self.review.resizeRowToContents(row)
            self.review.blockSignals(False)
        self.refresh_review()
        self.persist_checkpoint()

    def approved(self):
        return tuple(replace(draft, text=self.review.item(i, PROPOSAL).text())
                     for i, draft in enumerate(self.drafts)
                     if self.review.item(i, APPROVE).checkState() == Qt.Checked
                     and (not self.job or draft.identity not in self.job.conflicts))

    def mark_approvals(self, selected):
        if self.worker is not None:
            return
        complete = (complete_translation_pools(self.job, self.drafts)
                    if self.job and self.job.mode == "translate" else None)
        self.review.blockSignals(True)
        for i, draft in enumerate(self.drafts):
            checked = (selected and (complete is None or draft.identity in complete)
                       and (not self.job or draft.identity not in self.job.conflicts))
            self.review.item(i, APPROVE).setCheckState(Qt.Checked if checked else Qt.Unchecked)
        self.review.blockSignals(False)
        self.refresh_review()
        self.persist_checkpoint()

    def mark_pool(self, selected):
        if self.worker is not None or not self.job or self.job.mode != "translate":
            return
        row = self.review.currentRow()
        if not 0 <= row < len(self.drafts):
            return
        coord = self.drafts[row].identity
        if selected and (coord in self.job.conflicts or
                         coord not in complete_translation_pools(self.job, self.drafts)):
            return
        self.review.blockSignals(True)
        for i, draft in enumerate(self.drafts):
            if draft.identity == coord:
                self.review.item(i, APPROVE).setCheckState(Qt.Checked if selected else Qt.Unchecked)
        self.review.blockSignals(False)
        self.refresh_review()
        self.persist_checkpoint()

    def refresh_review(self):
        idle = self.worker is None
        approved = self.approved()
        count = len(approved)
        translating = self.job is not None and self.job.mode == "translate"
        complete = complete_translation_pools(self.job, self.drafts) if translating else set()
        ready = complete_translation_pools(self.job, approved) if translating else set()
        valid_selection = not translating or {d.identity for d in approved} == ready
        row = self.review.currentRow()
        active = self.drafts[row].identity if 0 <= row < len(self.drafts) else None
        self.approve_pool_button.setVisible(translating)
        self.unapprove_pool_button.setVisible(translating)
        blocked = self.blocked_draft_pools()
        eligible = {d.identity for d in self.drafts} - blocked
        self.approve_pool_button.setEnabled(idle and active in complete and active not in blocked)
        self.review_conflict_button.setVisible(bool(self.job and self.job.mode in ("append", "replace") and blocked))
        self.review_conflict_button.setEnabled(idle and active in blocked)
        self.copy_conflicts_button.setVisible(bool(blocked))
        self.copy_conflicts_button.setEnabled(idle and bool(blocked))
        self.copy_drafts_button.setEnabled(idle and bool(self.drafts))
        self.reload_button.setEnabled(idle)
        self.unapprove_pool_button.setEnabled(idle and active is not None)
        self.approval_count.setText(f"{count}/{len(self.drafts)} freigegeben")
        self.review.setEnabled(idle)
        self.approve_all_button.setEnabled(idle and bool((complete & eligible) if translating else eligible))
        self.approve_none_button.setEnabled(idle and bool(self.drafts))
        self.export_button.setEnabled(idle and count > 0 and valid_selection)
        self.apply_button.setEnabled(idle and count > 0 and valid_selection and self.collection.snapshot is not None)
        self.reset_button.setEnabled(idle and self.job is not None)
        pending = len(pending_requests(self.job, self.progress.value())) if self.job is not None else 0
        self.resume_button.setVisible(bool(pending))
        self.resume_button.setEnabled(idle and pending > 0 and self.backup is None)
        self.resume_button.setText(f"{pending} fehlende Anfrage{'n' if pending != 1 else ''} fortsetzen…")
        self.cancel_button.setEnabled(not idle and not self.cancelled.is_set())
        hint = "Nicht freigegebene Vorschläge werden nicht übernommen."
        if self.job and self.job.mode == "replace":
            hint = "Ersetzen: Je Pool mit Freigabe werden alle alten Zeilen durch die freigegebenen neuen Varianten ersetzt."
        if translating:
            hint = f"Übersetzung: {len(complete)} vollständige Zielpools, {len(ready)} vollständig freigegeben. "
            hint += "Nur vollständige Pools können gespeichert werden; Quelltexte und vorhandene Übersetzungen bleiben unverändert."
            if not valid_selection:
                hint += " Teilfreigabe vervollständigen oder zurücknehmen."
        if blocked:
            hint += f" {len(blocked)} Konfliktpools gesperrt; ihre Entwürfe bleiben sichtbar und kopierbar."
            if self.job.mode in ("append", "replace"):
                hint += " Konfliktpool auswählen und aktuellen Stand prüfen, dann erneut freigeben."
            else:
                hint += " Für geänderte Originale oder neu vorhandene Ziele ist ein neuer Lauf erforderlich."
        if self.collection.snapshot is None:
            hint += " Keine SavedVariables-Datei: Nur Export möglich."
        self.save_hint.setText(hint)

    def export_approved(self):
        if self.worker is not None or self.job is None:
            return
        try:
            assert_current(self.collection)
            bundle = compose_bundle(self.job, self.approved())
            path, _ = QFileDialog.getSaveFileName(
                self, "Freigegebene persönliche Sammlung exportieren",
                self.collection.addon + "-ki-sammlung.json", "RP-Sammlung (*.json)",
                options=QFileDialog.Option.DontConfirmOverwrite)
            if not path:
                return
            # The save-file dialog may have been open while WoW rewrote data.
            assert_current(self.collection)
            write_bundle(Path(path), bundle_bytes(bundle))
            self.status.setText("Übersetzungen exportiert. Beim Import „Nur fehlende Pools hinzufügen“ wählen."
                                if self.job.mode == "translate" else
                                "Freigegebene Sammlung exportiert. Bei Ergänzen/Ersetzen/Überarbeiten "
                                "beinhaltet die Datei die vollständigen Zielpools.")
        except (OSError, ValueError) as exc:
            self._warn(str(exc))

    def apply_approved(self):
        if self.worker is not None or self.job is None or self.backup is not None:
            return
        try:
            approved = self.approved()
            plan = prepare_collection_import(self.job, approved)
            if not plan.changed:
                self.status.setText("Keine Änderung.")
                return
            if self.job.mode == "replace" and not self._confirm(
                    "Bei den freigegebenen Pools alle vorhandenen Zeilen durch die neuen Varianten ersetzen?"):
                return
            pending = len(pending_requests(self.job, self.progress.value()))
            if len(approved) < len(self.drafts) or pending:
                warning = "Beim Speichern wird der Dialog geschlossen; nicht freigegebene Vorschläge werden verworfen."
                if self.blocked_draft_pools():
                    warning += " Auch gesperrte Konfliktentwürfe gehen verloren. Diese vorher kopieren."
                if pending:
                    warning += f" {pending} offene Anfragen können danach nicht mehr in diesem Lauf fortgesetzt werden."
                if not self._confirm(warning + " Fortfahren?"):
                    return
            review = PoolReviewDialog(plan, self)
            if review.exec() != QDialog.Accepted:
                return
            self.backup = apply_transfer(plan, confirmed_closed=review.closed.isChecked())
        except (OSError, ValueError) as exc:
            self._warn(str(exc))
            return
        # Only after successful SavedVariables transfer. A failed cleanup
        # must not conceal the successful write or overwrite another instance.
        if self.clear_checkpoint():
            self.accept()
        else:
            self.tabs.setEnabled(False)
            self.reload_button.setEnabled(False)
            self.close_button.setText("Arbeitsstand entfernen und schließen")
            self.status.setText("Änderungen gespeichert. Vor dem Schließen muss der lokale Arbeitsstand entfernt werden. "
                                "Falls ein anderer Dialog ihn geändert hat, dort zuerst entfernen und erneut versuchen.")

    def reset(self):
        if self.worker is not None:
            return
        if self.job is not None:
            if not self._confirm("Alle Entwürfe und den lokalen Arbeitsstand dieses Laufs endgültig verwerfen?"):
                return
            if not self.clear_checkpoint():
                return
        reloaded = self.job is not None and self.job.review_only
        self.job, self.outcome, self.cancelled = None, None, None
        self.run_collection = None
        self.drafts.clear()
        self.relationships.clear()
        self.review.setRowCount(0)
        self.originals_view.clear()
        self.selection_page.setEnabled(True)
        self.set_resume_controls(False)
        self.tabs.setCurrentIndex(0)
        self.tabs.setTabEnabled(1, False)
        self._idle_progress()
        self.status.setText("Neuen Lauf vorbereiten.")
        self.refresh_checkpoint()
        if reloaded:
            self.rebuild_choices()
        else:
            self.refresh_selection()
        self.refresh_review()

    def reject(self):
        if self.backup is not None:
            if self.clear_checkpoint():
                self.accept()
            return
        if self.worker is not None:
            self.cancel_run()
            return
        # Commit an open cell editor before taking the final checkpoint.
        focus = QApplication.focusWidget()
        if focus is not None and self.review.isAncestorOf(focus):
            self.review.setFocus()
        if self.job is not None and not self.persist_checkpoint():
            if not self._confirm("Der aktuelle Arbeitsstand konnte nicht gespeichert werden. "
                                 "Trotzdem schließen und die seit der letzten Sicherung geänderten Entwürfe verlieren?"):
                return
        super().reject()

    def closeEvent(self, event):
        if self.backup is not None:
            event.ignore()
            self.reject()
            return
        if self.worker is not None:
            event.ignore()
            self.cancel_run()
            return
        super().closeEvent(event)
