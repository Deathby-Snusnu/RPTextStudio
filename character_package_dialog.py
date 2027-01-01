"""Explicit package export and single-component reviewed restoration."""
from dataclasses import asdict
from pathlib import Path
import json

from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (
    QApplication, QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox,
    QFileDialog, QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QVBoxLayout,
)

from character_package import (
    Component, components, component_preview, read_package, read_package_personal_bytes,
    scan_character, subset_package, write_package,
)
from character_package_import import (
    apply_contacts, apply_language, apply_profile, prepare_contacts, prepare_language, prepare_profile,
)
from character_text_edit_dialog import PoolReviewDialog
from character_text_priority import prepare_priority, apply_priority
from character_text_transfer import Bundle, prepare_import, apply_transfer
from character_texts import LOCALES, CharacterDataError


def _character_scope_label(character, prefix):
    # The same account/realm/name can occur in two local client installations.
    # This label is for local review only, never part of the portable package.
    label = QLabel(
        f"{prefix}: {character.name} – {character.realm} ({character.account})\n"
        f"WoW-Installation: {character.client_root}"
    )
    label.setTextFormat(Qt.PlainText)
    label.setWordWrap(True)
    return label


class LocalReviewDialog(QDialog):
    def __init__(self, character, title, preview, explanation, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(820, 650)
        layout = QVBoxLayout(self)
        self.target_label = _character_scope_label(character, "Ziel")
        layout.addWidget(self.target_label)
        note = QLabel(explanation)
        note.setWordWrap(True)
        note.setTextFormat(Qt.PlainText)
        layout.addWidget(note)
        view = QPlainTextEdit(preview)
        view.setReadOnly(True)
        layout.addWidget(view, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Übernahme bestätigen")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class CharacterPackageDialog(QDialog):
    def __init__(self, character, parent=None, *, directory=None):
        super().__init__(parent)
        self.character = character
        self.directory = directory
        self.package = None
        self.rows = ()
        self.mode = ""
        self.setWindowTitle("Charakterpaket · Export und Import")
        self.resize(1050, 760)
        layout = QVBoxLayout(self)
        self.target_label = _character_scope_label(character, "Ausgewählter Charakter")
        layout.addWidget(self.target_label)
        intro = QLabel("Export: lokale Paketbestandteile auswählen und als neue JSON-Datei speichern. "
                       "Import: Paket öffnen, Zielinstallation und Zielcharakter oben prüfen, Bestandteile einzeln "
                       "mit Vorschau übernehmen. Kein automatischer Import oder KI-Aufruf.")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        source = QHBoxLayout()
        self.scan_button = QPushButton("Lokalen Bestand für Export einlesen")
        self.open_button = QPushButton("Paketdatei für Import öffnen…")
        source.addWidget(self.scan_button)
        source.addWidget(self.open_button)
        source.addStretch(1)
        layout.addLayout(source)
        self.source_label = QLabel("Noch kein Paketbestand eingelesen.")
        self.source_label.setTextFormat(Qt.PlainText)
        self.source_label.setWordWrap(True)
        layout.addWidget(self.source_label)
        self.status = QLabel("Bitte Export oder Import wählen.")
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(("Export", "Bestandteil", "AddOn", "Inhalt", "Importstatus"))
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table, 2)
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setPlaceholderText("Bestandteil auswählen, um den Paketinhalt zu prüfen.")
        layout.addWidget(self.preview, 2)
        self.options = QHBoxLayout()
        self.mode_label = QLabel("Textimport:")
        self.import_mode = QComboBox()
        self.import_mode.addItem("Nur fehlende Pools hinzufügen", "missing")
        self.import_mode.addItem("Gleichnamige Pools ersetzen", "replace")
        self.locale_label = QLabel("Sprache:")
        self.locale = QComboBox()
        self.locale.addItem("Alle Paketsprachen", "")
        for lang in LOCALES:
            self.locale.addItem(lang, lang)
        self.keep_name = QCheckBox("RP-Name des Zielcharakters beibehalten")
        self.keep_name.setChecked(True)
        for widget in (self.mode_label, self.import_mode, self.locale_label, self.locale, self.keep_name):
            self.options.addWidget(widget)
        self.options.addStretch(1)
        layout.addLayout(self.options)
        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setMaximumHeight(105)
        self.details.setPlaceholderText("Hinweise zu ausgelassenen oder nicht lesbaren Daten")
        layout.addWidget(self.details)
        actions = QHBoxLayout()
        self.all_button = QPushButton("Alle auswählen")
        self.none_button = QPushButton("Auswahl aufheben")
        self.export_button = QPushButton("Auswahl als Paket exportieren…")
        self.apply_button = QPushButton("Ausgewählten Bestandteil prüfen && übernehmen…")
        for button in (self.all_button, self.none_button, self.export_button, self.apply_button):
            actions.addWidget(button)
        actions.addStretch(1)
        close = QPushButton("Schließen")
        actions.addWidget(close)
        layout.addLayout(actions)
        self.scan_button.clicked.connect(self.scan)
        self.open_button.clicked.connect(self.open_package)
        self.table.itemSelectionChanged.connect(self.update_actions)
        self.table.itemChanged.connect(self.update_actions)
        self.all_button.clicked.connect(lambda: self.check_all(True))
        self.none_button.clicked.connect(lambda: self.check_all(False))
        self.export_button.clicked.connect(self.export_selected)
        self.apply_button.clicked.connect(self.apply_selected)
        close.clicked.connect(self.reject)
        self.update_actions()

    def message(self, text, *, warning=False):
        box = QMessageBox(QMessageBox.Warning if warning else QMessageBox.Information,
                          "Charakterpaket", str(text), QMessageBox.Ok, self)
        box.setTextFormat(Qt.PlainText)
        box.exec()

    def clear_package(self):
        self.package = None
        self.mode = ""
        self.rows = ()
        self.table.setRowCount(0)
        self.details.clear()
        self.status.setText("Bitte Export oder Import wählen.")
        self.source_label.setText("Noch kein Paketbestand eingelesen.")
        self.update_actions()

    def scan(self):
        self.clear_package()
        QApplication.setOverrideCursor(QCursor(Qt.WaitCursor))
        try:
            result = scan_character(self.character, self.directory)
        except (OSError, ValueError) as exc:
            self.message(exc, warning=True)
            return
        finally:
            QApplication.restoreOverrideCursor()
        self.set_package(result.package, "export", result.warnings, source_name='Lokale Momentaufnahme des ausgewählten Charakters')

    def open_package(self):
        selected, _ = QFileDialog.getOpenFileName(self, "Charakterpaket öffnen", "", "Charakterpakete (*.json)")
        if not selected:
            return False
        self.clear_package()
        try:
            package = read_package(Path(selected))
        except (OSError, ValueError) as exc:
            self.message(exc, warning=True)
            return False
        self.set_package(package, "import", (), source_name=Path(selected).name)
        return True

    def set_package(self, package, mode, warnings=(), *, source_name=""):
        self.package, self.mode = package, mode
        self.source_label.setText(("Quelle: " + source_name) if source_name else "Paketbestand")
        self.rows = components(package)
        self.table.blockSignals(True)
        try:
            self.table.clearSelection()
            self.table.setRowCount(0)
            self.table.setRowCount(len(self.rows))
            self.table.setColumnHidden(0, mode != "export")
            self.table.setColumnHidden(4, mode != "import")
            for i, row in enumerate(self.rows):
                check = QTableWidgetItem()
                check.setFlags(check.flags() | Qt.ItemIsUserCheckable)
                check.setCheckState(Qt.Unchecked)
                self.table.setItem(i, 0, check)
                for col, text in enumerate((row.label, row.addon or "–", row.description, "Offen"), 1):
                    self.table.setItem(i, col, QTableWidgetItem(text))
            self.table.resizeColumnsToContents()
        finally:
            self.table.blockSignals(False)
        self.import_mode.setCurrentIndex(0)
        self.locale.setCurrentIndex(0)
        self.keep_name.setChecked(True)
        self.details.setPlainText("\n".join(warnings) if warnings else
                                  ("Kein sprachunabhängiger Altbestand, keine Konto-/Pfadbindungen, "
                                   "API-Einstellungen oder aktiven KI-Kontaktauswahlen im Paket."))
        self.status.setText(f"{len(self.rows)} Bestandteile · " +
                            ("Exportauswahl treffen." if mode == "export" else
                             "Jeweils einen Bestandteil für den oben genannten Zielcharakter prüfen."))
        self.update_actions()

    def selection(self):
        index = self.table.currentRow()
        if self.table.selectedItems() and 0 <= index < len(self.rows):
            return self.rows[index]
        return None

    def checked(self):
        return tuple(row.identity for i, row in enumerate(self.rows)
                     if self.table.item(i, 0) is not None and
                     self.table.item(i, 0).checkState() == Qt.Checked)

    def check_all(self, checked):
        if self.mode != "export":
            return
        self.table.blockSignals(True)
        try:
            for index in range(len(self.rows)):
                self.table.item(index, 0).setCheckState(Qt.Checked if checked else Qt.Unchecked)
        finally:
            self.table.blockSignals(False)
        self.update_actions()

    def update_actions(self, *_):
        row = self.selection()
        export = self.mode == "export"
        importing = self.mode == "import"
        self.preview.setPlainText(component_preview(row) if row else "")
        self.all_button.setVisible(export)
        self.none_button.setVisible(export)
        self.export_button.setVisible(export)
        self.export_button.setEnabled(bool(export and self.checked()))
        self.apply_button.setVisible(importing)
        self.apply_button.setEnabled(bool(importing and row))
        pools = bool(importing and row and row.kind == "pools")
        for widget in (self.mode_label, self.import_mode, self.locale_label, self.locale):
            widget.setVisible(pools)
        self.keep_name.setVisible(bool(importing and row and row.kind == "profile"))

    def export_selected(self):
        if self.mode != "export":
            return
        try:
            package = subset_package(self.package, self.checked())
            path, _ = QFileDialog.getSaveFileName(self, "Ausgewähltes Charakterpaket exportieren",
                                                   "RPTextStudio-Charakterpaket.json", "Charakterpakete (*.json)")
            if not path:
                return
            destination = Path(path)
            if not destination.suffix:
                destination = destination.with_suffix(".json")
            write_package(destination, package)
            self.status.setText(f"{len(components(package))} ausgewählte Bestandteile exportiert. "
                                "Keine WoW- oder Profildatei verändert.")
        except (OSError, ValueError) as exc:
            self.message(exc, warning=True)

    def local_review(self, title, preview, explanation):
        dialog = LocalReviewDialog(self.character, title, preview, explanation, self)
        try:
            return dialog.exec() == QDialog.Accepted
        finally:
            dialog.deleteLater()

    def review_profile(self, row):
        plan = prepare_profile(self.character, row.value, keep_name=self.keep_name.isChecked(),
                               directory=self.directory)
        if not plan.changed:
            return "Bereits identisch."
        preview = ("VORHER\n" + (component_preview(Component("profile", "", plan.snapshot.profile))
                                    if plan.snapshot.profile else "Kein Profil") +
                   "\n\nNACHHER\n" + json.dumps(asdict(plan.after), ensure_ascii=False, indent=2))
        if not self.local_review("Profilübernahme prüfen", preview,
                                 "Nur das lokale Lore-Profil des Zielcharakters wird ersetzt. "
                                 "Ein vorhandenes Profil wird davor separat als JSON gesichert."):
            return None
        backup = apply_profile(plan, confirmed=True, directory=self.directory)
        return "Profil übernommen." + (f" Sicherung: {backup}" if backup else "")

    def review_contacts(self, row):
        plan = prepare_contacts(self.character, row.value, directory=self.directory)
        preview = ("NEUE BEZUGSPERSONEN\n" + component_preview(Component("contacts", "", plan.additions))
                   + "\n\nBEREITS VORHANDEN (unverändert):\n" + ("\n".join(plan.skipped) or "–")
                   + "\n\nZIELCHARAKTER SELBST (ausgelassen):\n" + ("\n".join(plan.self_skipped) or "–"))
        if not plan.changed:
            # Show why nothing would be added, without presenting a write.
            self.message("Keine neuen Bezugspersonen.\n" + preview)
            return "Keine neuen Kontakte."
        if not self.local_review("Bezugspersonenübernahme prüfen", preview,
                                 "Nur fehlende RP-Namen werden als neue ungebundene Kontakte hinzugefügt. "
                                 "Bestehende Kontakte, Verknüpfungen und letzte KI-Auswahl bleiben unverändert."):
            return None
        apply_contacts(plan, confirmed=True, directory=self.directory)
        return f"{len(plan.additions)} neue Bezugspersonen übernommen."

    def review_game(self, row):
        snapshot = read_package_personal_bytes(self.character, row.addon)
        if row.kind == "pools":
            locale = self.locale.currentData()
            pools = tuple(p for p in row.value if not locale or p.locale == locale)
            if not pools:
                self.message("Keine Pools in der ausgewählten Sprache.")
                return None
            plan = prepare_import(self.character, row.addon, snapshot,
                                  Bundle(row.addon, pools), mode=self.import_mode.currentData(),
                                  read_snapshot=read_package_personal_bytes)
            apply = apply_transfer
        elif row.kind == "priority":
            plan = prepare_priority(self.character, row.addon, snapshot, row.value,
                                    read_snapshot=read_package_personal_bytes)
            apply = apply_priority
        else:
            plan = prepare_language(self.character, row.addon, snapshot, row.value)
            apply = apply_language
        if not plan.changed:
            return "Keine Änderung nötig."
        review = PoolReviewDialog(plan, self)
        try:
            if review.exec() != QDialog.Accepted:
                return None
            if read_package_personal_bytes(self.character, row.addon) != snapshot:
                raise CharacterDataError("Zieldatei wurde seit der Vorschau geändert.")
            if row.kind == "output_language":
                backup = apply(plan, confirmed_closed=review.closed.isChecked())
            else:
                backup = apply(plan, confirmed_closed=review.closed.isChecked(),
                               read_snapshot=read_package_personal_bytes)
        finally:
            review.deleteLater()
        scope = (' · ' + (self.locale.currentData() or 'alle Paketsprachen')) if row.kind == 'pools' else ''
        return f"Übernommen{scope}. Sicherung: {backup}"

    def apply_selected(self):
        row = self.selection()
        if self.mode != "import" or not row:
            return
        try:
            if row.kind == "profile":
                result = self.review_profile(row)
            elif row.kind == "contacts":
                result = self.review_contacts(row)
            else:
                result = self.review_game(row)
        except (OSError, ValueError) as exc:
            self.message(exc, warning=True)
            return
        if result is not None:
            index = self.rows.index(row)
            self.table.item(index, 4).setText("Geprüft")
            self.status.setText(result + " Weitere Bestandteile können einzeln geprüft werden.")
