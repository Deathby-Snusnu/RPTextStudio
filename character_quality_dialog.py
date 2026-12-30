"""Read-only personal quality dialog and explicit, bounded AI sample review."""
from threading import Event

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox,
    QGridLayout, QHBoxLayout, QLabel, QListWidget, QMessageBox, QPlainTextEdit,
    QPushButton, QVBoxLayout,
)

from ai_costs_dialog import finish_usage, usage_label
from character_contacts import load_book, selected_contacts
from character_generation import MAX_VARIANTS, PROFILE_FIELDS
from character_generation_dialog import FIELD_LABELS, _Worker, preview_request
from character_profiles import load_profile
from character_provider_dialog import ProviderControl
from character_quality import CATEGORIES, audit, build_request, review
from character_revision import read_revision_pool
from character_texts import LOCALES, inventory_from_bytes, read_personal_bytes


def plain_label(text):
    label = QLabel(text)
    label.setTextFormat(Qt.PlainText)
    label.setWordWrap(True)
    return label


def warn(parent, text):
    box = QMessageBox(QMessageBox.Warning, "Textqualität", text, QMessageBox.Ok, parent)
    box.setTextFormat(Qt.PlainText)
    box.exec()


def pool_name(pool):
    return f"{pool.locale} · {pool.key} ({pool.context})"


class CharacterQualityDialog(QDialog):
    def __init__(self, character, addon, parent=None):
        super().__init__(parent)
        self.character, self.addon = character, addon
        self.snapshot = None
        self.report = None
        self.setWindowTitle("Persönliche RP-Texte · Qualitätsprüfung")
        self.resize(960, 700)
        layout = QVBoxLayout(self)
        layout.addWidget(plain_label(f"{character.name} – {character.realm} ({character.account}) · {addon}"))
        layout.addWidget(plain_label("Lokale Momentaufnahme aller drei persönlichen Sprachbestände dieses AddOns. "
                                     "Befunde sind Hinweise, keine Lösch- oder Laufzeitempfehlung. "
                                     "Keine Standardquellen oder automatische Korrektur."))
        row = QHBoxLayout()
        self.locale = QComboBox()
        self.locale.addItem("Alle Sprachen", "")
        for lang in LOCALES:
            self.locale.addItem(lang, lang)
        self.pool = QComboBox()
        self.pool.setMinimumContentsLength(25)
        self.reload_button = QPushButton("Neu einlesen")
        self.reload_button.clicked.connect(self.reload)
        row.addWidget(self.locale)
        row.addWidget(self.pool, 1)
        row.addWidget(self.reload_button)
        layout.addLayout(row)
        self.summary = plain_label("")
        layout.addWidget(self.summary)
        self.findings = QPlainTextEdit()
        self.findings.setReadOnly(True)
        layout.addWidget(self.findings, 1)
        self.lines = QPlainTextEdit()
        self.lines.setReadOnly(True)
        self.lines.setPlaceholderText("Einen Pool auswählen, um seine Originaltexte zu sehen.")
        layout.addWidget(self.lines, 1)
        self.ai_button = QPushButton("Ausgewählten Pool mit KI prüfen…")
        self.ai_button.clicked.connect(self.open_ai)
        layout.addWidget(self.ai_button)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.locale.currentIndexChanged.connect(self.refresh_pools)
        self.pool.currentIndexChanged.connect(self.show_findings)
        self.reload()

    def reload(self):
        self.report, self.snapshot = None, None
        try:
            raw = read_personal_bytes(self.character, self.addon)
            inventory = inventory_from_bytes(raw, self.addon)
            report = audit(self.addon, inventory)
            if read_personal_bytes(self.character, self.addon) != raw:
                raise ValueError("SavedVariables beim Einlesen geändert. Bitte neu einlesen.")
            self.report, self.snapshot = report, raw
        except (OSError, ValueError, RecursionError) as exc:
            self.summary.setText(f"Bestand nicht sicher lesbar: {exc}")
            self.refresh_pools()
            return
        self.summary.setText(f"{len(report.pools)} lokalisierte Pools · {sum(len(p.entries) for p in report.pools)} Texte · "
                             f"{len(report.findings)} Befundgruppen · {report.legacy_count} Altbestands-Pools ausgelassen. "
                             + ("Vollständig lesbarer persönlicher Bestand." if report.complete else
                                "Keine vollständige Datei bestätigt; Nummern beziehen sich ggf. nur auf sichtbare Einträge. Keine Aussage über fehlende Sprachvarianten.")
                             + (" Hinweise: " + "; ".join(report.warnings[:5]) if report.warnings else ""))
        self.refresh_pools()

    def refresh_pools(self, *_):
        self.pool.blockSignals(True)
        self.pool.clear()
        self.pool.addItem("Alle sichtbaren Pools", None)
        if self.report:
            for pool in self.report.pools:
                if not self.locale.currentData() or pool.locale == self.locale.currentData():
                    self.pool.addItem(pool_name(pool), pool)
        self.pool.blockSignals(False)
        self.show_findings()

    def show_findings(self, *_):
        self.lines.clear()
        pool = self.pool.currentData()
        self.ai_button.setEnabled(bool(pool and pool.entries and self.report and self.report.complete))
        if self.report is None:
            self.findings.clear()
            return
        items = [f for f in self.report.findings if (not self.locale.currentData() or f.pool.locale == self.locale.currentData())
                 and (pool is None or f.pool == pool)]
        self.findings.setPlainText("\n\n".join(
            f"{f.kind} · {pool_name(f.pool)}" + (" · Zeilen " + ", ".join(map(str, f.indices)) if f.indices else "")
            + "\n" + f.detail for f in items) or "Keine Befunde in diesem Ausschnitt. Keine Garantie für Textqualität.")
        if pool is not None:
            self.lines.setPlainText("\n".join(f"{i}. {line}" for i, line in enumerate(pool.entries, 1)))

    def open_ai(self):
        pool = self.pool.currentData()
        if not self.ai_button.isEnabled() or pool is None:
            return
        try:
            dialog = AIQualityDialog(self.character, self.addon, self.snapshot, pool, self)
        except (OSError, ValueError) as exc:
            warn(self, str(exc))
            return
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()


class AIQualityDialog(QDialog):
    def __init__(self, character, addon, snapshot, pool, parent=None, *, profile_directory=None):
        super().__init__(parent)
        self.character, self.addon, self.snapshot = character, addon, snapshot
        self.pool = read_revision_pool(character, addon, snapshot, pool)
        self.profile = load_profile(character, profile_directory).profile
        self.book = load_book(character, profile_directory,
                              subject_name=self.profile.name if self.profile else character.name).book
        self.worker = self.cancelled = None
        self.setWindowTitle("KI-Qualitätsprüfung · Stichprobe")
        self.resize(960, 820)
        layout = QVBoxLayout(self)
        layout.addWidget(plain_label(f"{addon} · {pool_name(pool)}. 1–{MAX_VARIANTS} Zeilen auswählen. "
                                     "Plausibilität, Wiederholungen, Sprachstil und Bezugspersonen nur in dieser Stichprobe beurteilen. "
                                     "Keine KI-Aussage ist ein gesicherter Befund. Keine Änderung oder Speicherung."))
        self.provider_control = ProviderControl(self)
        layout.addWidget(self.provider_control)
        self.lines = QListWidget()
        self.lines.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.lines.setWordWrap(True)
        self.lines.addItems([f"{i}. {line}" for i, line in enumerate(pool.entries, 1)])
        layout.addWidget(self.lines, 2)
        layout.addWidget(plain_label("Optional: Profilfelder und Stilregler für den Vergleich freigeben (nichts vorausgewählt)."))
        self.style = QCheckBox("Stilregler und ausgewählte Profilfelder mitsenden")
        self.style.setEnabled(self.profile is not None)
        layout.addWidget(self.style)
        self.fields = {}
        grid = QGridLayout()
        for i, key in enumerate(PROFILE_FIELDS):
            box = QCheckBox(FIELD_LABELS[key])
            box.setEnabled(False)
            grid.addWidget(box, i // 4, i % 4)
            self.fields[key] = box
        layout.addLayout(grid)
        self.style.toggled.connect(self.toggle_fields)
        layout.addWidget(plain_label("Optional: höchstens vier gespeicherte Bezugspersonen wählen. "
                                     "Nur RP-Name und Beziehungsbeschreibung, keine Kontakt-ID oder Profildaten."))
        self.contacts = QListWidget()
        self.contacts.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.contacts.setMaximumHeight(90)
        self.contacts.addItems([c.related.name for c in self.book.contacts])
        layout.addWidget(self.contacts)
        self.result = QPlainTextEdit()
        self.result.setReadOnly(True)
        layout.addWidget(self.result, 2)
        self.status = plain_label("Noch keine Anfrage. Vor dem Senden wird die vollständige Nutzlast gezeigt.")
        layout.addWidget(self.status)
        self.usage_label = usage_label(layout)
        row = QHBoxLayout()
        self.send = QPushButton("Anfrage prüfen und freigeben…")
        self.send.clicked.connect(self.start_review)
        self.cancel = QPushButton("Anfrage abbrechen")
        self.cancel.clicked.connect(self.cancel_review)
        self.cancel.setEnabled(False)
        close = QPushButton("Schließen")
        close.clicked.connect(self.reject)
        for button in (self.send, self.cancel, close):
            row.addWidget(button)
        layout.addLayout(row)
        self.lines.itemSelectionChanged.connect(self.refresh)
        self.contacts.itemSelectionChanged.connect(self.refresh)
        self.refresh()

    def toggle_fields(self, enabled):
        for key, box in self.fields.items():
            box.setEnabled(bool(enabled and self.profile and getattr(self.profile, key).strip()))
            if not enabled:
                box.setChecked(False)

    def refresh(self):
        self.send.setEnabled(self.worker is None and 1 <= len(self.lines.selectedItems()) <= MAX_VARIANTS
                             and len(self.contacts.selectedItems()) <= 4)

    def start_review(self):
        if not self.send.isEnabled() or self.worker is not None:
            return
        try:
            read_revision_pool(self.character, self.addon, self.snapshot, self.pool)
            indices = tuple(self.lines.row(item) for item in self.lines.selectedItems())
            subject = self.profile.name if self.profile else self.character.name
            chosen = selected_contacts(self.book, (self.book.contacts[self.contacts.row(item)].id
                                                    for item in self.contacts.selectedItems()), subject_name=subject)
            # Minimize disclosure: only contact names and relationship descriptions.
            from character_relationships import RelatedCharacter
            related = tuple(RelatedCharacter(c.name, c.relationship) for c in chosen)
            request = build_request(self.addon, self.pool, indices, self.profile if self.style.isChecked() else None,
                                    tuple(key for key, box in self.fields.items() if box.isChecked()),
                                    related=related, subject_name=subject)
            cancelled = Event()
            provider = self.provider_control.create(cancelled=cancelled.is_set)
            if not preview_request(self, request, provider):
                return
            read_revision_pool(self.character, self.addon, self.snapshot, self.pool)
        except (OSError, ValueError) as exc:
            warn(self, str(exc))
            return
        self.cancelled = cancelled
        self.result.clear()
        self.status.setText("KI-Prüfung läuft. Keine automatische Wiederholung.")
        self.usage_label.setText("Nutzungsdaten werden erfasst.")
        self.worker = _Worker(request, provider, self, runner=review, cancelled=cancelled.is_set)
        self.worker.succeeded.connect(self.receive)
        self.worker.failed.connect(self.status.setText)
        self.worker.finished.connect(self.finished)
        self.busy(True)
        self.worker.start()

    def busy(self, busy):
        for widget in (self.lines, self.contacts, self.provider_control, self.style, *self.fields.values()):
            widget.setEnabled(not busy)
        if not busy:
            self.style.setEnabled(self.profile is not None)
            self.toggle_fields(self.style.isChecked())
        self.cancel.setEnabled(busy)
        self.refresh()

    def receive(self, advice):
        if self.cancelled.is_set():
            self.status.setText("Prüfung abgebrochen.")
            return
        self.result.setPlainText("\n\n".join(f"{CATEGORIES[f.category]} · Zeilen {', '.join(map(str, f.indices))}\n{f.detail}"
                                             for f in advice) or "Die KI meldet keine Befunde für die gewählte Stichprobe.")
        self.status.setText("Unverbindliche KI-Hinweise für die gesendete Momentaufnahme. Keine Texte geändert.")

    def finished(self):
        worker, self.worker = self.worker, None
        finish_usage(self.usage_label, worker)
        worker.deleteLater()
        self.busy(False)

    def cancel_review(self):
        if self.worker is not None:
            self.cancelled.set()
            self.cancel.setEnabled(False)
            self.status.setText("Abbruch angefordert. Bereits gesendete Anfragen können weiterlaufen.")

    def reject(self):
        if self.worker is not None:
            self.cancel_review()
            return
        super().reject()

    def closeEvent(self, event):
        if self.worker is not None:
            event.ignore()
            self.cancel_review()
            return
        super().closeEvent(event)
