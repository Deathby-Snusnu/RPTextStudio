"""Cross-AddOn inventory, reusing the existing reviewed character edit paths."""
from collections import Counter

from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (
    QApplication, QAbstractItemView, QComboBox, QDialog, QDialogButtonBox,
    QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QVBoxLayout,
)

from character_comparison import compare_pools, verify_standard
from character_comparison_dialog import ComparisonDialog
from character_generation import GenerationError
from character_generation_dialog import GenerationDialog
from character_inventory import (
    build_inventory, STATUS_LABELS, MISSING, PRESENT, PERSONAL_ONLY,
)
from character_pool_kinds import KIND_LABELS, pool_kind
from character_profiles import ProfileError
from character_text_edit import prepare_edit, apply_edit
from character_text_edit_dialog import PoolEditDialog, PoolReviewDialog
from character_texts import (
    LEGACY, LOCALES, CharacterDataError, PersonalPool, read_personal_bytes,
)


class CharacterInventoryDialog(QDialog):
    def __init__(self, character, parent=None):
        super().__init__(parent)
        self.character = character
        self.inventory = None
        self.visible = []
        self.setWindowTitle("Textinventur des Charakters")
        self.resize(1150, 740)
        layout = QVBoxLayout(self)
        heading = QLabel(f"{character.name} – {character.realm} ({character.account})")
        heading.setTextFormat(Qt.PlainText)
        layout.addWidget(heading)
        note = QLabel("Lokale Standardquellen sind mögliche Rückfalltexte, keine Garantie der "
                      "Laufzeitauswahl. – = Standard nicht bestätigt; ? = eigener Bestand unbekannt; "
                      "≥ = mindestens so viele auswertbare Varianten. Keine Prozentabdeckung.")
        note.setWordWrap(True)
        layout.addWidget(note)
        filters = QHBoxLayout()
        self.addon, self.locale, self.kind, self.state = (QComboBox() for _ in range(4))
        for label, combo in (("AddOn", self.addon), ("Sprache", self.locale),
                             ("Bereich", self.kind), ("Bestand", self.state)):
            filters.addWidget(QLabel(label + ":"))
            combo.addItem("Alle", "")
            filters.addWidget(combo)
        for locale in (*LOCALES, LEGACY):
            self.locale.addItem(locale, locale)
        for key, label in KIND_LABELS.items():
            self.kind.addItem(label, key)
        for key, label in STATUS_LABELS.items():
            self.state.addItem(label, key)
        layout.addLayout(filters)
        query = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Schlüssel, Kontext oder Text")
        query.addWidget(self.search, 1)
        self.reload_button = QPushButton("Neu einlesen")
        query.addWidget(self.reload_button)
        layout.addLayout(query)
        self.summary = QLabel()
        self.summary.setTextFormat(Qt.PlainText)
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(("AddOn", "Sprache", "Bereich", "Schlüssel",
                                             "Kontext", "Standard", "Persönlich", "Bestand"))
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table, 3)
        actions = QHBoxLayout()
        self.compare_button = QPushButton("Standardtexte vergleichen…")
        self.edit_button = QPushButton("Eigene Texte bearbeiten…")
        self.generate_button = QPushButton("KI-Textentwurf für diesen Pool…")
        for button, callback in ((self.compare_button, self.open_comparison),
                                 (self.edit_button, self.open_editor),
                                 (self.generate_button, self.open_generator)):
            button.clicked.connect(callback)
            actions.addWidget(button)
        actions.addStretch(1)
        layout.addLayout(actions)
        layout.addWidget(QLabel("Quellenhinweise und Dateistatus der berücksichtigten AddOns"))
        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        layout.addWidget(self.details, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        for combo in (self.addon, self.locale, self.kind, self.state):
            combo.currentIndexChanged.connect(self.refresh_table)
        self.search.textChanged.connect(self.refresh_table)
        self.table.itemSelectionChanged.connect(self.update_actions)
        self.reload_button.clicked.connect(self.reload)
        self.reload()

    def reload(self):
        previous = self.selection()
        selected_addon = self.addon.currentData()
        self.inventory = None
        self.refresh_table()
        QApplication.setOverrideCursor(QCursor(Qt.WaitCursor))
        try:
            self.inventory = build_inventory(self.character)
        except (OSError, CharacterDataError) as exc:
            self.details.setPlainText(str(exc))
            self.summary.setText("Inventur nicht verfügbar. Bitte neu einlesen.")
            return
        finally:
            QApplication.restoreOverrideCursor()
        self.addon.blockSignals(True)
        try:
            self.addon.clear()
            self.addon.addItem("Alle", "")
            for state in self.inventory.addons:
                self.addon.addItem(state.addon, state.addon)
            self.addon.setCurrentIndex(max(0, self.addon.findData(selected_addon)))
        finally:
            self.addon.blockSignals(False)
        self.refresh_table()
        if previous:
            for index, row in enumerate(self.visible):
                if row.identity == previous.identity:
                    self.table.selectRow(index)
                    break

    def refresh_table(self, *_):
        self.table.clearSelection()
        self.table.setRowCount(0)
        self.visible = []
        if self.inventory is None:
            self.summary.setText("Inventur wird neu eingelesen.")
            self.details.clear()
            self.update_actions()
            return
        needle = self.search.text().strip().casefold()
        for row in self.inventory.rows:
            if any(combo.currentData() and combo.currentData() != value for combo, value in (
                    (self.addon, row.addon), (self.locale, row.locale),
                    (self.kind, pool_kind(row.addon, row.key)), (self.state, row.status))):
                continue
            if needle and not any(needle in value.casefold() for value in (
                    row.key, row.context, *(line for pool in (row.standard, row.personal)
                                            if pool for line in pool.entries))):
                continue
            self.visible.append(row)
        self.table.setRowCount(len(self.visible))
        for i, row in enumerate(self.visible):
            for j, value in enumerate((row.addon, row.locale, KIND_LABELS[pool_kind(row.addon, row.key)],
                                      row.key, row.context, row.standard_count, row.personal_count,
                                      STATUS_LABELS[row.status])):
                self.table.setItem(i, j, QTableWidgetItem(value))
        self.table.resizeColumnsToContents()
        counts = Counter(row.status for row in self.visible)
        breakdown = " · ".join(f"{STATUS_LABELS[key]}: {counts[key]}"
                               for key in STATUS_LABELS if counts[key])
        self.summary.setText(f"{len(self.visible)} von {len(self.inventory.rows)} erfassten Pools "
                             f"({len(self.inventory.addons)} AddOns)."
                             + (" " + breakdown if breakdown else " Keine passenden Pools."))
        labels = {"complete": "ausgewertet", "partial": "Teilbestand",
                  "absent": "nicht vorhanden", "unreadable": "nicht auswertbar"}
        details = list(self.inventory.warnings)
        for addon in self.inventory.addons:
            if self.addon.currentData() and self.addon.currentData() != addon.addon:
                continue
            details.append(f"{addon.addon}: {'lokal installiert' if addon.installed else 'Installation nicht bestätigt'}; "
                           f"SavedVariables {labels[addon.saved_state]}.")
            details.extend("    " + warning for warning in addon.warnings)
        self.details.setPlainText("\n".join(details) or "Keine unterstützten AddOns gefunden.")
        self.update_actions()

    def selection(self):
        index = self.table.currentRow()
        if self.table.selectedItems() and 0 <= index < len(self.visible):
            return self.visible[index]
        return None

    def update_actions(self):
        row = self.selection()
        localized = row is not None and row.locale in LOCALES
        state = next((a for a in self.inventory.addons if a.addon == row.addon), None) if row and self.inventory else None
        self.compare_button.setEnabled(bool(localized and state and state.saved_state != "unreadable"))
        self.edit_button.setEnabled(bool(localized and row.status in (MISSING, PRESENT, PERSONAL_ONLY)))
        self.edit_button.setText("Fehlenden persönlichen Pool anlegen…" if row and row.status == MISSING
                                 else "Eigene Texte bearbeiten…")
        self.generate_button.setEnabled(bool(localized and row.standard))

    def _warn(self, exc):
        box = QMessageBox(QMessageBox.Warning, "Textinventur", str(exc), QMessageBox.Ok, self)
        box.setTextFormat(Qt.PlainText)
        box.exec()

    def open_comparison(self):
        row = self.selection()
        if not row or not self.compare_button.isEnabled():
            return
        try:
            snapshot = read_personal_bytes(self.character, row.addon)
            dialog = ComparisonDialog(self.character, row.addon, snapshot, locale=row.locale,
                                      selected_pool=PersonalPool(row.locale, row.key, row.context, ()),
                                      parent=self)
            try:
                dialog.exec()
            finally:
                dialog.deleteLater()
        except (OSError, CharacterDataError) as exc:
            self._warn(exc)
        finally:
            self.reload()

    def open_editor(self):
        row = self.selection()
        if not row or not self.edit_button.isEnabled():
            return
        try:
            snapshot = read_personal_bytes(self.character, row.addon)
            comparison = compare_pools(self.character, row.addon, row.locale, snapshot)
            current = next((r for r in comparison.rows if (r.key, r.context) == (row.key, row.context)), None)
            if (snapshot is None or not comparison.personal_complete or current is None or
                    current.personal != row.personal or current.standard != row.standard):
                raise CharacterDataError("Inventur nicht mehr aktuell. Bitte neu einlesen.")
            dialog = PoolEditDialog(pool=row.personal or PersonalPool(row.locale, row.key, row.context, ()),
                                    addon=row.addon, parent=self)
            if row.personal is None:
                dialog.setWindowTitle("Fehlenden persönlichen Pool anlegen")
            if not dialog.exec():
                return
            entries = tuple(dialog.entries.toPlainText().splitlines())
            if not entries:
                raise CharacterDataError("Bitte mindestens einen Text eingeben.")
            plan = prepare_edit(self.character, row.addon, row.locale, row.key, row.context,
                                snapshot, entries, create_only=row.personal is None)
            if plan.before != (row.personal.entries if row.personal else ()):
                raise CharacterDataError("Persönlicher Pool wurde geändert. Bitte neu einlesen.")
            if not plan.changed:
                return
            review = PoolReviewDialog(plan, self)
            if not review.exec():
                return
            if row.standard:
                verify_standard(comparison, current)
            backup = apply_edit(plan, confirmed_closed=review.closed.isChecked())
            QMessageBox.information(self, "Textinventur", f"Textpool gespeichert. Sicherung: {backup}")
        except (OSError, CharacterDataError) as exc:
            self._warn(exc)
        finally:
            self.reload()

    def open_generator(self):
        row = self.selection()
        if not row or not self.generate_button.isEnabled():
            return
        try:
            dialog = GenerationDialog(self.character, row.addon, self,
                                      selected_pool=PersonalPool(row.locale, row.key, row.context, ()))
            try:
                dialog.exec()
            finally:
                dialog.deleteLater()
        except (OSError, ProfileError, CharacterDataError, GenerationError) as exc:
            self._warn(exc)
