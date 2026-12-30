"""Explicit local style/profile library operations and portable JSON exchange."""
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFileDialog, QHBoxLayout, QInputDialog,
    QLabel, QLineEdit, QListWidget, QMessageBox, QPlainTextEdit, QPushButton,
    QSplitter, QVBoxLayout, QWidget,
)

from character_profile_fields import BASIC_FIELDS, LORE_FIELDS, STYLE_FIELDS
from character_profiles import ProfileError
from character_template_library import (
    BUILTIN_STYLES, ProfileTemplate, StyleTemplate, apply_template, from_draft,
    load_library, name_key, read_template_file, save_library, validate_template,
    write_template_file,
)


def preview_text(entry):
    profile = entry.profile if type(entry) is ProfileTemplate else None
    style = profile.style if profile else entry.style
    lines = []
    if profile:
        for field, label in (*BASIC_FIELDS, *LORE_FIELDS):
            value = getattr(profile, field)
            if value:
                lines.append(f"{label}:\n{value}")
    elif entry.speech:
        lines.append("Optionaler Sprachstil:\n" + entry.speech)
    lines += ["Stilregler:", *(f"{label}: {getattr(style, key)} / 100"
                               for key, label, _left, _right in STYLE_FIELDS)]
    return "\n\n".join(lines)


class TemplateLibraryDialog(QDialog):
    def __init__(self, draft, parent=None, *, directory=None):
        super().__init__(parent)
        self.draft = draft
        self.directory = directory
        self.snapshot = load_library(directory)
        self.result_profile = None
        self.visible = []
        self.setWindowTitle("Vorlagenbibliothek · Stil und Charakterprofile")
        self.resize(930, 650)
        layout = QVBoxLayout(self)
        intro = QLabel("Wiederverwendbare Vorlagen für alle Charaktere. Stilvorlagen ändern nur die "
                       "sechs Regler und optional den Sprachstil. Profilvorlagen ersetzen den "
                       "Profilentwurf; Speichern des Charakterprofils bleibt ein eigener Schritt.")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        filters = QHBoxLayout()
        self.kind = QComboBox()
        self.kind.addItem("Alle Vorlagen", "")
        self.kind.addItem("Stilvorlagen", "style")
        self.kind.addItem("Profilvorlagen", "profile")
        filters.addWidget(self.kind)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Vorlagennamen suchen")
        filters.addWidget(self.search, 1)
        self.reload_button = QPushButton("Neu einlesen")
        filters.addWidget(self.reload_button)
        layout.addLayout(filters)
        splitter = QSplitter(Qt.Horizontal)
        self.items = QListWidget()
        self.items.setAccessibleName("Vorlagen")
        splitter.addWidget(self.items)
        preview = QWidget()
        preview_layout = QVBoxLayout(preview)
        self.heading = QLabel("Vorlage auswählen")
        self.heading.setWordWrap(True)
        self.heading.setTextFormat(Qt.PlainText)
        preview_layout.addWidget(self.heading)
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        preview_layout.addWidget(self.preview, 1)
        self.include_speech = QCheckBox("Sprachstil der Vorlage zusätzlich ersetzen")
        self.include_speech.setChecked(False)
        preview_layout.addWidget(self.include_speech)
        self.keep_name = QCheckBox("RP-Name des aktuellen Entwurfs beibehalten")
        self.keep_name.setChecked(True)
        preview_layout.addWidget(self.keep_name)
        splitter.addWidget(preview)
        splitter.setSizes([280, 620])
        layout.addWidget(splitter, 1)
        capture = QHBoxLayout()
        self.save_style_button = QPushButton("Stil aus Entwurf speichern…")
        self.save_profile_button = QPushButton("Profil aus Entwurf speichern…")
        self.capture_speech = QCheckBox("Sprachstil einschließen")
        self.capture_speech.setChecked(False)
        self.capture_speech.setToolTip("Nur für Stilvorlagen. Das Sprachstil-Feld kann persönliche Angaben enthalten.")
        capture.addWidget(self.save_style_button)
        capture.addWidget(self.capture_speech)
        capture.addStretch(1)
        capture.addWidget(self.save_profile_button)
        layout.addLayout(capture)
        transfers = QHBoxLayout()
        self.import_button = QPushButton("JSON importieren…")
        self.export_button = QPushButton("Vorlage exportieren…")
        self.delete_button = QPushButton("Eigene Vorlage löschen…")
        for button in (self.import_button, self.export_button, self.delete_button):
            transfers.addWidget(button)
        transfers.addStretch(1)
        layout.addLayout(transfers)
        self.status = QLabel()
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        actions = QHBoxLayout()
        actions.addStretch(1)
        self.apply_button = QPushButton("In Profilentwurf übernehmen")
        close = QPushButton("Schließen")
        actions.addWidget(self.apply_button)
        actions.addWidget(close)
        layout.addLayout(actions)

        self.kind.currentIndexChanged.connect(self.refresh)
        self.search.textChanged.connect(self.refresh)
        self.items.currentRowChanged.connect(self.show_selection)
        self.reload_button.clicked.connect(self.reload)
        self.save_style_button.clicked.connect(lambda: self.capture(True))
        self.save_profile_button.clicked.connect(lambda: self.capture(False))
        self.import_button.clicked.connect(self.import_entry)
        self.export_button.clicked.connect(self.export_entry)
        self.delete_button.clicked.connect(self.delete_entry)
        self.apply_button.clicked.connect(self.apply_entry)
        close.clicked.connect(self.reject)
        self.refresh()

    def selection(self):
        index = self.items.currentRow()
        return self.visible[index] if 0 <= index < len(self.visible) else None

    def refresh(self, *_, select=None):
        old = self.selection()
        wanted = select or (old[0].name if old else None)
        self.items.blockSignals(True)
        try:
            self.items.clear()
            self.visible = []
            entries = [(entry, True) for entry in BUILTIN_STYLES]
            entries.extend((entry, False) for entry in sorted(self.snapshot.entries,
                                                              key=lambda e: name_key(e.name)))
            needle = name_key(self.search.text())
            for entry, builtin in entries:
                style = type(entry) is StyleTemplate
                kind = "style" if style else "profile"
                if self.kind.currentData() not in ("", kind) or needle not in name_key(entry.name):
                    continue
                label = "Stil · integriert" if builtin else "Stil · eigen" if style else "Profil · eigen"
                self.visible.append((entry, builtin))
                self.items.addItem(f"{entry.name}  ·  {label}")
            index = next((i for i, (entry, _) in enumerate(self.visible) if entry.name == wanted), -1)
            self.items.setCurrentRow(index)
        finally:
            self.items.blockSignals(False)
        self.status.setText(f"{len(self.snapshot.entries)} eigene Vorlagen · {len(BUILTIN_STYLES)} integrierte Stile. "
                            "Bibliotheksänderungen werden separat lokal gespeichert.")
        self.show_selection()

    def show_selection(self, *_):
        selected = self.selection()
        entry, builtin = selected if selected else (None, False)
        is_style = type(entry) is StyleTemplate
        self.heading.setText(entry.name if entry else "Vorlage auswählen")
        self.preview.setPlainText(preview_text(entry) if entry else "")
        self.include_speech.setVisible(is_style)
        self.include_speech.setChecked(False)
        self.include_speech.setEnabled(bool(is_style and entry.speech))
        self.keep_name.setVisible(type(entry) is ProfileTemplate)
        self.keep_name.setChecked(True)
        self.export_button.setEnabled(entry is not None)
        self.delete_button.setEnabled(entry is not None and not builtin)
        self.apply_button.setEnabled(entry is not None)

    def warn(self, exc):
        box = QMessageBox(QMessageBox.Warning, "Vorlagenbibliothek", str(exc), QMessageBox.Ok, self)
        box.setTextFormat(Qt.PlainText)
        box.exec()

    def confirmed(self, title, text):
        return QMessageBox.question(self, title, text, QMessageBox.Yes | QMessageBox.No,
                                    QMessageBox.No) == QMessageBox.Yes

    def reload(self):
        try:
            self.snapshot = load_library(self.directory)
        except (OSError, ProfileError) as exc:
            self.warn(exc)
            return
        self.refresh()

    def assign_name(self, entry):
        suggestion = entry.name
        if name_key(suggestion) in {name_key(e.name) for e in BUILTIN_STYLES}:
            suggestion = suggestion + " (Kopie)"
        name, ok = QInputDialog.getText(self, "Vorlagenname", "Name in der Bibliothek:", text=suggestion)
        if not ok:
            return None
        return replace(entry, name=name.strip())

    def store_entry(self, entry):
        validate_template(entry)
        key = name_key(entry.name)
        if key in {name_key(e.name) for e in BUILTIN_STYLES}:
            raise ProfileError("Integrierte Stile bleiben unverändert. Bitte einen anderen Namen wählen.")
        old = next((e for e in self.snapshot.entries if name_key(e.name) == key), None)
        if old is not None:
            if type(old) is not type(entry):
                raise ProfileError("Vorlagenname gehört bereits zu einem anderen Vorlagentyp.")
            if not self.confirmed("Eigene Vorlage ersetzen",
                                  "Die gleichnamige eigene Vorlage durch die neue Kopie ersetzen? "
                                  "Bereits gespeicherte Charakterprofile bleiben unverändert."):
                return
        updated = tuple(e for e in self.snapshot.entries if name_key(e.name) != key) + (entry,)
        self.snapshot = save_library(updated, self.snapshot, self.directory)
        self.kind.setCurrentIndex(0)
        self.search.clear()
        self.refresh(select=entry.name)
        self.status.setText("Eigene Vorlage lokal gespeichert. Charakterprofil unverändert.")

    def capture(self, style_only):
        try:
            entry = from_draft("Eigener Stil" if style_only else "Profilkopie", self.draft,
                               style_only=style_only, include_speech=self.capture_speech.isChecked())
            entry = self.assign_name(entry)
            if entry is None:
                return
            if type(entry) is ProfileTemplate and not self.confirmed(
                    "Profilkopie speichern", "Alle RP-Profilfelder einschließlich Lore, Beziehungen "
                    "und RP-Name als lokale, ungebundene Kopie speichern?"):
                return
            self.store_entry(entry)
        except (OSError, ProfileError) as exc:
            self.warn(exc)

    def import_entry(self):
        selected, _ = QFileDialog.getOpenFileName(self, "Vorlage importieren", "", "Vorlagen (*.json)")
        if not selected:
            return
        try:
            entry = self.assign_name(read_template_file(Path(selected)))
            if entry is None:
                return
            # Explicit confirmation of imported fields before committing the library.
            validate_template(entry)
            preview = QDialog(self)
            preview.setWindowTitle("Vorlagenimport prüfen")
            preview.resize(620, 480)
            layout = QVBoxLayout(preview)
            view = QPlainTextEdit(preview_text(entry))
            view.setReadOnly(True)
            layout.addWidget(view)
            row = QHBoxLayout()
            row.addStretch(1)
            save = QPushButton("In Bibliothek speichern")
            save.clicked.connect(preview.accept)
            cancel = QPushButton("Abbrechen")
            cancel.clicked.connect(preview.reject)
            row.addWidget(save)
            row.addWidget(cancel)
            layout.addLayout(row)
            if preview.exec() != QDialog.Accepted:
                return
            self.store_entry(entry)
        except (OSError, ProfileError) as exc:
            self.warn(exc)

    def export_entry(self):
        selected = self.selection()
        if not selected:
            return
        entry = selected[0]
        path, _ = QFileDialog.getSaveFileName(
            self, "Vorlage exportieren",
            "RPTextStudio-Stil.json" if type(entry) is StyleTemplate else "RPTextStudio-Charakterprofil.json",
            "Vorlagen (*.json)")
        if not path:
            return
        try:
            destination = Path(path)
            if not destination.suffix:
                destination = destination.with_suffix(".json")
            write_template_file(destination, entry)
            self.status.setText("Vorlage als separate JSON-Datei exportiert.")
        except (OSError, ProfileError) as exc:
            self.warn(exc)

    def delete_entry(self):
        selected = self.selection()
        if not selected or selected[1]:
            return
        if not self.confirmed("Eigene Vorlage löschen",
                              "Die ausgewählte Bibliothekskopie löschen? "
                              "Bestehende Charakterprofile bleiben unverändert."):
            return
        try:
            entries = tuple(e for e in self.snapshot.entries if e != selected[0])
            self.snapshot = save_library(entries, self.snapshot, self.directory)
            self.refresh()
        except (OSError, ProfileError) as exc:
            self.warn(exc)

    def apply_entry(self):
        selected = self.selection()
        if not selected:
            return
        entry = selected[0]
        if type(entry) is ProfileTemplate:
            note = ("Alle RP-Felder des aktuellen Entwurfs durch die Profilvorlage ersetzen? "
                    "Der RP-Name bleibt erhalten." if self.keep_name.isChecked() else
                    "Alle RP-Felder einschließlich RP-Name des aktuellen Entwurfs ersetzen?")
            if not self.confirmed("Profilvorlage übernehmen", note + " Gespeicherte Daten bleiben bis zum Speichern unverändert."):
                return
        try:
            self.result_profile = apply_template(self.draft, entry,
                                                 include_speech=self.include_speech.isChecked(),
                                                 keep_name=self.keep_name.isChecked())
        except ProfileError as exc:
            self.warn(exc)
            return
        self.accept()
