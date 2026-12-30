"""Offline profile editor for the explicitly selected WoW character."""
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QSlider,
    QTabWidget, QVBoxLayout, QWidget,
)

from character_profiles import (
    CharacterProfile, CharacterStyle, MULTILINE, TEXT_LIMITS, ProfileError,
    default_profile, load_profile, read_profile_file, remove_profile, save_profile,
    serialize_profile, write_profile_file,
)
from character_profile_fields import BASIC_FIELDS, LORE_FIELDS, STYLE_FIELDS
from character_template_library_dialog import TemplateLibraryDialog


class CharacterProfileDialog(QDialog):
    def __init__(self, character, parent=None, *, directory: Path | None = None):
        super().__init__(parent)
        self.character = character
        self.directory = directory
        # A corrupt profile must not be silently treated as missing.
        self.snapshot = load_profile(character, directory)
        self.initial = self.snapshot.profile or default_profile(character)
        self.setWindowTitle("Charakterprofil · Lore und Persönlichkeit")
        self.resize(760, 650)
        layout = QVBoxLayout(self)
        heading = QLabel(f"{character.name} – {character.realm} ({character.account})")
        heading.setTextFormat(Qt.PlainText)
        heading.setWordWrap(True)
        layout.addWidget(heading)
        intro = QLabel("Dieses Profil gilt für alle AddOns des gewählten Charakters. "
                       "Die Angaben sind frei editierbar; kein KI-Aufruf und keine Änderung an WoW-Dateien.")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.editors = {}
        self.sliders = {}
        self.tabs = QTabWidget()
        self.tabs.addTab(self._text_tab(BASIC_FIELDS), "Grunddaten")
        self.tabs.addTab(self._text_tab(LORE_FIELDS), "Lore && Beziehungen")
        self.tabs.addTab(self._style_tab(), "Sprachstil")
        layout.addWidget(self.tabs, 1)

        transfers = QHBoxLayout()
        self.library_button = QPushButton("Vorlagenbibliothek…")
        self.library_button.setToolTip("Stilvorlagen und Profilkopien lokal verwalten und in den Entwurf übernehmen.")
        self.library_button.clicked.connect(self.open_library)
        transfers.addWidget(self.library_button)
        self.import_button = QPushButton("Profil importieren…")
        self.import_button.clicked.connect(self.import_profile)
        transfers.addWidget(self.import_button)
        self.export_button = QPushButton("Profil exportieren…")
        self.export_button.clicked.connect(self.export_profile)
        transfers.addWidget(self.export_button)
        transfers.addStretch(1)
        self.remove_button = QPushButton("Profil löschen…")
        self.remove_button.setEnabled(self.snapshot.profile is not None)
        self.remove_button.clicked.connect(self.delete_profile)
        transfers.addWidget(self.remove_button)
        layout.addLayout(transfers)
        self.status = QLabel("Gespeichertes Profil geladen." if self.snapshot.profile
                             else "Neues Profil – mit Speichern anlegen.")
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Speichern")
        buttons.button(QDialogButtonBox.Cancel).setText("Abbrechen")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.set_profile(self.initial)

    @staticmethod
    def _scroll(content):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(content)
        return scroll

    def _text_tab(self, specifications):
        content = QWidget()
        form = QFormLayout(content)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form.setFormAlignment(Qt.AlignTop)
        for key, title in specifications:
            if key in MULTILINE:
                editor = QPlainTextEdit()
                # Preserve readable forms without letting each text editor
                # expand to its large default size hint. Each editor scrolls.
                editor.setFixedHeight(150 if key == "lore" else 86)
                editor.setToolTip(f"Maximal {TEXT_LIMITS[key]} Zeichen.")
            else:
                editor = QLineEdit()
                # Qt counts UTF-16 code units; the validator counts code points.
                editor.setMaxLength(2 * TEXT_LIMITS[key])
                editor.setToolTip(f"Maximal {TEXT_LIMITS[key]} Zeichen.")
            self.editors[key] = editor
            form.addRow(title, editor)
        return self._scroll(content)

    def _style_tab(self):
        content = QWidget()
        form = QFormLayout(content)
        intro = QLabel("Die Regler beschreiben die gewünschte Stimme für den späteren "
                       "KI-Generator. Sie ändern weder die Ingame-Ausgabechance noch die persönliche "
                       "Textpriorität. RPChatMod bleibt auf gesprochene Texte beschränkt.")
        intro.setWordWrap(True)
        form.addRow(intro)
        for key, label, left, right in STYLE_FIELDS:
            box = QWidget()
            row = QVBoxLayout(box)
            row.setContentsMargins(0, 0, 0, 0)
            slider_row = QHBoxLayout()
            slider = QSlider(Qt.Horizontal)
            slider.setRange(0, 100)
            slider.setValue(50)
            slider.setTickInterval(10)
            slider.setTickPosition(QSlider.TicksBelow)
            slider.setAccessibleName(label)
            value = QLabel("50 %")
            slider.valueChanged.connect(lambda n, target=value: target.setText(f"{n} %"))
            slider_row.addWidget(slider, 1)
            slider_row.addWidget(value)
            row.addLayout(slider_row)
            endpoints = QHBoxLayout()
            endpoints.addWidget(QLabel(left))
            endpoints.addStretch(1)
            endpoints.addWidget(QLabel(right))
            row.addLayout(endpoints)
            self.sliders[key] = slider
            form.addRow(label, box)
        return self._scroll(content)

    def set_profile(self, profile):
        for key, editor in self.editors.items():
            value = getattr(profile, key)
            if key in MULTILINE:
                editor.setPlainText(value)
            else:
                editor.setText(value)
        for key, slider in self.sliders.items():
            slider.setValue(getattr(profile.style, key))

    def draft(self):
        values = {key: (editor.toPlainText() if key in MULTILINE else editor.text())
                  for key, editor in self.editors.items()}
        return CharacterProfile(**values, style=CharacterStyle(
            **{key: slider.value() for key, slider in self.sliders.items()}))

    def _warn(self, exc):
        # QLabel/QMessageBox auto-detect rich text; treat imported content as data.
        dialog = QMessageBox(QMessageBox.Warning, "Charakterprofil", str(exc),
                             QMessageBox.Ok, self)
        dialog.setTextFormat(Qt.PlainText)
        dialog.exec()

    def open_library(self):
        try:
            dialog = TemplateLibraryDialog(self.draft(), self, directory=self.directory)
            try:
                if dialog.exec() == QDialog.Accepted and dialog.result_profile is not None:
                    self.set_profile(dialog.result_profile)
                    self.status.setText("Vorlage als Entwurf übernommen. Bitte prüfen und speichern.")
            finally:
                dialog.deleteLater()
        except (OSError, ProfileError) as exc:
            self._warn(exc)

    def import_profile(self):
        selected, _ = QFileDialog.getOpenFileName(self, "Charakterprofil importieren",
                                                   "", "Charakterprofile (*.json)")
        if not selected:
            return
        try:
            profile = read_profile_file(Path(selected))
            if self.draft() != self.initial or self.snapshot.profile is not None:
                if QMessageBox.question(self, "Profil importieren",
                                        "Aktuellen Entwurf durch die importierten Angaben ersetzen? "
                                        "Die gespeicherten Daten bleiben bis zum Speichern unverändert.",
                                        QMessageBox.Yes | QMessageBox.No,
                                        QMessageBox.No) != QMessageBox.Yes:
                    return
            self.set_profile(profile)
            self.status.setText("Import als Entwurf geladen. Bitte alle Register prüfen und speichern.")
        except (OSError, ProfileError) as exc:
            self._warn(exc)

    def export_profile(self):
        try:
            draft = self.draft()
            serialize_profile(draft)  # Validate before opening a file dialog.
            selected, _ = QFileDialog.getSaveFileName(
                self, "Charakterprofil exportieren", "RPTextStudio-Charakterprofil.json",
                "Charakterprofile (*.json)")
            if not selected:
                return
            file = Path(selected)
            if not file.suffix:
                file = file.with_suffix(".json")
            write_profile_file(file, draft)
            self.status.setText("Profilentwurf exportiert. Der lokale Speicherstand bleibt unverändert.")
        except (OSError, ProfileError) as exc:
            self._warn(exc)

    def delete_profile(self):
        if self.snapshot.profile is None:
            return
        if QMessageBox.question(self, "Charakterprofil löschen",
                                "Nur das lokale Lore-Profil löschen und den aktuellen Entwurf verwerfen? "
                                "Persönliche RP-Texte und WoW-Dateien bleiben unverändert.",
                                QMessageBox.Yes | QMessageBox.No,
                                QMessageBox.No) != QMessageBox.Yes:
            return
        try:
            remove_profile(self.character, self.snapshot, self.directory)
        except (OSError, ProfileError) as exc:
            self._warn(exc)
            return
        super().accept()

    def accept(self):
        try:
            self.snapshot = save_profile(self.character, self.draft(), self.snapshot, self.directory)
        except (OSError, ProfileError) as exc:
            self._warn(exc)
            return
        super().accept()

    def reject(self):
        if self.draft() != self.initial:
            if QMessageBox.question(self, "Charakterprofil",
                                    "Nicht gespeicherte Änderungen verwerfen?",
                                    QMessageBox.Yes | QMessageBox.No,
                                    QMessageBox.No) != QMessageBox.Yes:
                return
        super().reject()
