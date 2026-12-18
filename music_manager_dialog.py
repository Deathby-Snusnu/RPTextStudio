"""MusicRP source manager for the developer editor (no live WoW changes)."""
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFileDialog,
                               QHBoxLayout, QInputDialog, QLabel, QLineEdit,
                               QMessageBox, QPlainTextEdit, QPushButton, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout)
from music_manager import (KINDS, export_voices_csv, filter_voices, language_counts,
                           load_voice_files, save_voice)
from spell_registry_import import LANGS


class MusicManagerDialog(QDialog):
    def __init__(self, root, parent=None):
        super().__init__(parent)
        self.root = Path(root)
        self.files = load_voice_files(self.root)
        self.setWindowTitle("MusicRP-Verwaltung")
        self.resize(1250, 780)
        layout = QVBoxLayout(self)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        note = QLabel("Originale RP-Texte mit internen Künstler-/Titelreferenzen und separate CreativeVoices. "
                      "Nur lokale Literalquellen; keine Musikwiedergabe, keine Chat- oder SavedVariables-Änderung. "
                      "Einzeltexte werden nur nach Bestätigung direkt in der Quelldatei gespeichert.")
        note.setWordWrap(True)
        layout.addWidget(note)

        filters = QHBoxLayout()
        self.addon = QComboBox()
        self.language = QComboBox()
        self.kind = QComboBox()
        self.artist = QComboBox()
        self.search = QLineEdit()
        self.search.setPlaceholderText("RP-Schlüssel, Titel, Motiv, Text …")
        self.addon.addItem("Alle AddOns", "")
        for name in sorted({f.path.parent.parent.name for f in self.files}):
            self.addon.addItem(name, name)
        self.language.addItem("Alle Sprachen", "")
        for lang in LANGS:
            self.language.addItem(lang, lang)
        self.kind.addItem("Alle Quellarten", "")
        for code, name in KINDS.items():
            self.kind.addItem(name, code)
        self.artist.addItem("Alle Künstler", "")
        for name in sorted({v.artist for f in self.files for v in f.voices if v.artist}):
            self.artist.addItem(name, name)
        for widget in (self.addon, self.language, self.kind, self.artist, self.search):
            filters.addWidget(widget, 1 if widget is self.search else 0)
        layout.addLayout(filters)

        self.tree = QTreeWidget()
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(True)
        self.tree.setUniformRowHeights(True)
        self.tree.setHeaderLabels(["AddOn", "Sprache", "Schlüssel", "Quelle", "Künstler", "Titel", "Text"])
        for column, width in enumerate((110, 75, 170, 190, 130, 180, 400)):
            self.tree.setColumnWidth(column, width)
        layout.addWidget(self.tree, 3)
        self.status = QLabel()
        layout.addWidget(self.status)
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setPlaceholderText("Einen Originaltext zur Vorschau und Sprachübersicht auswählen.")
        layout.addWidget(self.preview, 2)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.edit_button = QPushButton("Text bearbeiten…")
        self.edit_button.clicked.connect(self.edit_voice)
        buttons.addButton(self.edit_button, QDialogButtonBox.ButtonRole.ActionRole)
        export = QPushButton("Gefilterte Texte als CSV…")
        export.clicked.connect(self.save_csv)
        buttons.addButton(export, QDialogButtonBox.ButtonRole.ActionRole)
        warnings = QPushButton("Quellhinweise…")
        warnings.clicked.connect(self.show_warnings)
        buttons.addButton(warnings, QDialogButtonBox.ButtonRole.ActionRole)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        for widget in (self.addon, self.language, self.kind, self.artist):
            widget.currentIndexChanged.connect(self.refresh)
        self.search.textChanged.connect(self.refresh)
        self.tree.itemSelectionChanged.connect(self.show_voice)
        self.refresh()

    def refresh(self, *_):
        self.rows = tuple(v for v in filter_voices(self.files, self.addon.currentData(),
                          self.language.currentData(), self.kind.currentData(), self.search.text())
                          if not self.artist.currentData() or v.artist == self.artist.currentData())
        total = sum(len(f.voices) for f in self.files)
        self.summary.setText(f"{len(self.files)} Quelldateien · {total} sichtbare Texte · "
                             f"{sum(bool(f.warnings) for f in self.files)} Dateien mit Quellhinweisen (nicht bearbeitbar)")
        self.tree.clear()
        for index, v in enumerate(self.rows):
            item = QTreeWidgetItem([v.addon, v.lang, v.key, KINDS[v.kind], v.artist or "—", v.song or "—", v.text])
            item.setData(0, Qt.ItemDataRole.UserRole, index)
            item.setToolTip(6, v.text)
            self.tree.addTopLevelItem(item)
        self.status.setText(f"{len(self.rows)} von {total} sichtbaren Texten")
        self.show_voice()

    def show_voice(self):
        item = self.tree.currentItem()
        self.current_voice = None
        self.edit_button.setEnabled(False)
        if item is None:
            self.preview.clear()
            return
        index = item.data(0, Qt.ItemDataRole.UserRole)
        if index is None or not 0 <= index < len(self.rows):
            self.preview.clear()
            return
        v = self.rows[index]
        self.current_voice = v
        f = next(f for f in self.files if f.path == v.path)
        counts = language_counts(self.files, v)
        ref = "\n".join(f"{key}: {value}" for key, value in v.metadata)
        if not ref:
            ref = ("Keine eigene Referenz sichtbar." if v.kind != "creative"
                   else "Nichtmusikalische CreativeVoices.")
        self.preview.setPlainText(
            f"{v.path.name}:{v.line} · {v.key} · {v.section} · {v.lang}\n"
            f"{KINDS[v.kind]} {v.motif}\n{ref}\n"
            "Sichtbare Varianten (keine Übersetzungszuordnung): "
            + " / ".join(f"{lang}: {counts[lang]}" for lang in LANGS)
            + f"\n\n{'/me' if v.text.startswith('*') and v.text.endswith('*') else '/say'}: {v.text}"
            + ("\n\nQuelle gesperrt: " + "; ".join(f.warnings) if f.warnings else ""))
        self.edit_button.setEnabled(not f.warnings)

    def edit_voice(self):
        v = self.current_voice
        if v is None:
            return
        f = next(f for f in self.files if f.path == v.path)
        if f.warnings:
            return
        text, ok = QInputDialog.getText(self, "RP-Text bearbeiten",
                                       f"{v.addon} · {v.lang} · {v.key}\n"
                                       "Eigener RP-Text; Platzhalter und Emote-Sterne beibehalten:",
                                       text=v.text)
        if not ok or text == v.text:
            return
        if QMessageBox.question(self, "Quelldatei speichern?",
                                "Genau dieses Textliteral speichern und eine Sicherungskopie erstellen?",
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        try:
            backup = save_voice(f, v, text)
        except (OSError, ValueError, UnicodeError) as exc:
            QMessageBox.warning(self, "Speichern nicht möglich", str(exc))
            return
        self.files = load_voice_files(self.root)
        self.refresh()
        for index, row in enumerate(self.rows):
            if (row.path, row.start) == (v.path, v.start):
                self.tree.setCurrentItem(self.tree.topLevelItem(index))
                break
        if backup:
            QMessageBox.information(self, "Gespeichert", f"Text gespeichert. Sicherung: {backup.name}")

    def show_warnings(self):
        warnings = [f"{f.path.parent.parent.name}/{f.path.name}: " + "; ".join(f.warnings)
                    for f in self.files if f.warnings]
        msg = QMessageBox(self)
        msg.setWindowTitle("Quellhinweise")
        msg.setTextFormat(Qt.TextFormat.PlainText)
        msg.setText("\n\n".join(warnings) if warnings else "Keine Lese- oder Strukturhinweise in den erkannten Quelldateien.")
        msg.exec()

    def save_csv(self):
        name, _ = QFileDialog.getSaveFileName(self, "MusicRP exportieren", "RP-MusicRP.csv", "CSV-Datei (*.csv)")
        if not name:
            return
        try:
            Path(name).write_text(export_voices_csv(self.rows), encoding="utf-8-sig", newline="")
        except OSError as exc:
            QMessageBox.warning(self, "Export nicht möglich", str(exc))
