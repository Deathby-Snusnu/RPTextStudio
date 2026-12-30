"""Read-only, character-centred overview using the existing local profile and contact stores."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFormLayout, QHBoxLayout, QLabel, QMessageBox, QPushButton, QPlainTextEdit,
    QScrollArea, QVBoxLayout, QWidget,
)

from character_contacts import load_book
from character_profile_fields import BASIC_FIELDS, LORE_FIELDS, STYLE_FIELDS
from character_profiles import load_profile
from character_profiles_dialog import CharacterProfileDialog
from character_relationships_dialog import RelationshipDialog


def plain_label(text=""):
    label = QLabel(text)
    label.setTextFormat(Qt.PlainText)
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return label


class CharacterOverview(QWidget):
    """No separate character identity, editor, store, or AI selection."""
    texts_requested = Signal()

    def __init__(self, panel):
        super().__init__(panel)
        self.panel = panel
        layout = QVBoxLayout(self)
        heading = plain_label("Meine Charaktere")
        font = heading.font()
        font.setBold(True)
        font.setPointSizeF(max(13, font.pointSizeF() * 1.35))
        heading.setFont(font)
        layout.addWidget(heading)
        self.identity = plain_label()
        layout.addWidget(self.identity)
        actions = QHBoxLayout()
        self.profile_button = QPushButton("Charakterprofil bearbeiten…")
        self.profile_button.clicked.connect(self.open_profile)
        self.contacts_button = QPushButton("Bezugspersonen verwalten…")
        self.contacts_button.clicked.connect(self.open_contacts)
        self.texts_button = QPushButton("Zu meinen RP-Texten")
        self.texts_button.clicked.connect(lambda _checked=False: self.texts_requested.emit())
        for button in (self.profile_button, self.contacts_button, self.texts_button):
            button.setEnabled(False)
            actions.addWidget(button)
        actions.addStretch(1)
        layout.addLayout(actions)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        content = QVBoxLayout(body)
        self.profile_status = plain_label()
        content.addWidget(self.profile_status)
        self.profile_fields = QWidget()
        form = QFormLayout(self.profile_fields)
        form.setContentsMargins(0, 0, 0, 0)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.fields = {}
        for key, title in (*BASIC_FIELDS, *LORE_FIELDS):
            value = plain_label("—")
            self.fields[key] = value
            form.addRow(title, value)
        content.addWidget(self.profile_fields)
        self.style = plain_label()
        content.addWidget(self.style)
        self.contacts_status = plain_label()
        content.addWidget(self.contacts_status)
        self.contacts = QPlainTextEdit()
        self.contacts.setReadOnly(True)
        self.contacts.setAccessibleName("Lokal gespeicherte Bezugspersonen")
        self.contacts.setPlaceholderText("Keine Bezugspersonen angezeigt")
        self.contacts.setMinimumHeight(120)
        content.addWidget(self.contacts)
        content.addStretch(1)
        scroll.setWidget(body)
        layout.addWidget(scroll, 1)

    def character(self):
        # Independent of the selected AddOn or a readable SavedVariables file.
        index = self.panel.character.currentIndex()
        return self.panel.characters[index] if 0 <= index < len(self.panel.characters) else None

    def refresh(self, *, discovery_error=""):
        character = self.character()
        for value in self.fields.values():
            value.setText("—")
        self.profile_fields.hide()
        self.style.clear()
        self.contacts.clear()
        self.contacts_status.clear()
        self.profile_button.setEnabled(character is not None)
        self.texts_button.setEnabled(character is not None)
        self.contacts_button.setEnabled(False)
        self.profile_button.setText("Charakterprofil bearbeiten…")
        if character is None:
            self.identity.setText("Kein Charakter ausgewählt.")
            self.profile_status.setText(discovery_error or (
                "Wähle einen Charakter in der Liste." if self.panel.characters else
                "Keine Charaktere gefunden. Wähle die WoW-Installation oder lies sie neu ein."))
            return
        self.identity.setText(f"{character.name} – {character.realm} ({character.account})")
        try:
            profile = load_profile(character).profile
        except (OSError, ValueError) as exc:
            self.profile_status.setText(f"Profil nicht sicher lesbar: {exc}")
            self.contacts_status.setText("Bezugspersonen können ohne eindeutiges Hauptprofil nicht geprüft werden.")
            self.profile_button.setEnabled(False)
            return
        if profile is None:
            self.profile_status.setText("Noch kein persönliches RP-Profil gespeichert. Angaben werden nicht aus WoW abgeleitet.")
            self.profile_button.setText("Charakterprofil anlegen…")
        else:
            self.profile_status.setText("Lokal gespeichertes RP-Profil")
            self.profile_fields.show()
            for key, value in self.fields.items():
                value.setText(getattr(profile, key) or "—")
            self.style.setText("Sprachstil (0–100): " + " · ".join(
                f"{title}: {getattr(profile.style, key)}" for key, title, _, _ in STYLE_FIELDS))
        try:
            book = load_book(character, subject_name=profile.name if profile else character.name).book
        except (OSError, ValueError) as exc:
            self.contacts_status.setText(f"Bezugspersonen nicht sicher lesbar: {exc}")
            return
        self.contacts_status.setText(f"{len(book.contacts)} lokal gespeicherte Bezugsperson(en) – keine KI-Auswahl aktiv.")
        self.contacts.setPlainText("\n\n".join(
            f"{item.related.name}\n{item.related.relationship}" for item in book.contacts))
        self.contacts_button.setEnabled(True)

    def _warn(self, title, message):
        box = QMessageBox(QMessageBox.Warning, title, str(message), QMessageBox.Ok, self)
        box.setTextFormat(Qt.PlainText)
        box.exec()

    def open_profile(self):
        character = self.character()
        if character is None:
            return
        try:
            dialog = CharacterProfileDialog(character, self)
            try:
                dialog.exec()
            finally:
                dialog.deleteLater()
        except (OSError, ValueError) as exc:
            self._warn("Charakterprofil", exc)
        self.refresh()

    def open_contacts(self):
        character = self.character()
        if character is None:
            return
        try:
            # Reload before opening, never rely on a previously displayed RP name.
            profile = load_profile(character).profile
            dialog = RelationshipDialog(character, profile, parent=self, management_only=True)
            try:
                dialog.exec()
            finally:
                dialog.deleteLater()
        except (OSError, ValueError) as exc:
            self._warn("Bezugspersonen", exc)
        self.refresh()
