"""Guided entry to existing AI dialogs; no provider call or write on navigation."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QVBoxLayout, QWidget,
)

from character_overview import plain_label
from character_revision import GOALS
from character_text_presentation import LANGUAGE_LABELS
from character_texts import ADDONS, LOCALES
from character_workshop import inspect_workshop


class AIWorkshopPage(QScrollArea):
    def __init__(self, panel):
        super().__init__(panel)
        self.panel = panel
        self.state = inspect_workshop(None, "", None)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setAccessibleName("KI-Textwerkstatt")
        body = QWidget()
        self.setWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 8, 0)
        heading = plain_label("KI-Textwerkstatt")
        font = heading.font()
        font.setBold(True)
        font.setPointSizeF(max(13, font.pointSizeF() * 1.35))
        heading.setFont(font)
        layout.addWidget(heading)

        self.target = plain_label()
        self.profile_hint = plain_label()
        self.saved_hint = plain_label()
        for item in (self.target, self.profile_hint, self.saved_hint):
            layout.addWidget(item)
        row = QHBoxLayout()
        self.profile_button = QPushButton("Charakterprofil bearbeiten…")
        self.profile_button.clicked.connect(self.open_profile)
        self.settings_button = QPushButton("KI-Einstellungen…")
        self.settings_button.clicked.connect(panel.open_ai_settings)
        row.addWidget(self.profile_button)
        row.addWidget(self.settings_button)
        row.addStretch(1)
        layout.addLayout(row)

        row = QHBoxLayout()
        row.addWidget(QLabel("Sprache der Texte:"))
        self.language = QComboBox()
        self.language.setAccessibleName("Sprache der KI-Texte")
        for code in LOCALES:
            self.language.addItem(LANGUAGE_LABELS[code], code)
        row.addWidget(self.language)
        row.addStretch(1)
        layout.addLayout(row)

        self.task_buttons = {}
        self.task("generate", layout, "Einzelnen Entwurf erstellen",
                  "Einen lokal belegten Textpool und die Anzahl neuer Varianten auswählen. "
                  "Vorschläge prüfen und als JSON-Sammlung exportieren.",
                  "Entwurf vorbereiten…")
        self.task("missing", layout, "Fehlende persönliche Texte ergänzen",
                  "Nur noch nicht vorhandene persönliche Pools aus lokalen Standardquellen auswählen.",
                  "Fehlende Pools auswählen…")
        self.task("append", layout, "Neue Varianten hinzufügen",
                  "Weitere RP-Zeilen für gewählte Pools erzeugen; vorhandene Zeilen bleiben erhalten.",
                  "Varianten vorbereiten…")
        revision = self.task("revise", layout, "Vorhandene Texte überarbeiten",
                             "Originalzeilen ausgewählter persönlicher Pools verbessern. "
                             "Nur freigegebene Vorschläge ersetzen Originale.",
                             "Überarbeitung vorbereiten…")
        row = QHBoxLayout()
        row.addWidget(QLabel("Überarbeitungsziel:"))
        self.goal = QComboBox()
        self.goal.setAccessibleName("Überarbeitungsziel")
        for code, label in GOALS.items():
            self.goal.addItem(label, code)
        row.addWidget(self.goal, 1)
        revision.addLayout(row, 2, 0, 1, 2)

        self.checkpoint_hint = plain_label()
        layout.addWidget(self.checkpoint_hint)
        self.task("collection", layout, "KI-Sammlung und lokaler Arbeitsstand",
                  "Alle Sammlungsmodi, Vorschläge prüfen, exportieren, "
                  "gespeicherten Arbeitsstand öffnen oder ausdrücklich verwerfen.",
                  "Sammlungswerkstatt öffnen…")
        layout.addWidget(plain_label(
            "Anfrage und Kostenhinweise vor dem Versand prüfen. "
            "Keine KI-Anfrage beim Öffnen dieser Seite. Übernahme in WoW erst nach "
            "separater Prüfung, beendeten WoW-Clients und Sicherung."))
        layout.addStretch(1)
        self.language.currentIndexChanged.connect(self.update_actions)
        self.update_actions()

    def task(self, code, layout, title, description, action):
        frame = QFrame()
        frame.setFrameShape(QFrame.StyledPanel)
        grid = QGridLayout(frame)
        heading = plain_label(title)
        font = heading.font()
        font.setBold(True)
        heading.setFont(font)
        grid.addWidget(heading, 0, 0)
        grid.addWidget(plain_label(description), 1, 0)
        button = QPushButton(action)
        button.clicked.connect(lambda _checked=False, target=code: self.launch(target))
        self.task_buttons[code] = button
        grid.addWidget(button, 0, 1, 2, 1, Qt.AlignVCenter)
        grid.setColumnStretch(0, 1)
        layout.addWidget(frame)
        return grid

    def refresh(self):
        index = self.panel.character.currentIndex()
        character = self.panel.characters[index] if 0 <= index < len(self.panel.characters) else None
        self.state = inspect_workshop(character, self.panel.addon.currentText(), self.panel.inventory)
        self.update_actions()

    def update_actions(self, *_):
        state = self.state
        locale = self.language.currentData()
        self.profile_button.setEnabled(state.character is not None)
        if state.character is None:
            self.target.setText("Wähle zuerst einen Charakter und danach ein RP-AddOn.")
        else:
            c = state.character
            self.target.setText(f"{c.name} – {c.realm} ({c.account}) · "
                                + (state.addon if state.addon in ADDONS else "AddOn auswählen"))
        self.profile_hint.setText({
            "unselected": "", "present": "Charakterprofil lokal vorhanden. "
            "Profildaten und Bezugspersonen werden erst im Anfragefenster ausgewählt.",
            "absent": "Noch kein Charakterprofil gespeichert. Neue Texte benötigen ein Profil; "
            "vorhandene Texte können auch ohne Profil überarbeitet werden.",
            "unclear": "Charakterprofil nicht sicher lesbar. Bitte im Profileditor prüfen.",
        }[state.profile])
        if state.addon not in ADDONS or state.character is None:
            self.saved_hint.clear()
        elif not state.inventory_readable:
            self.saved_hint.setText("Persönliche Textdatei nicht auswertbar. Nur separate Einzelentwürfe "
                                    "sind bei passendem Profil und belegter Quelle möglich.")
        elif not state.saved_file:
            self.saved_hint.setText("Noch keine persönliche Datei. Sammlungen können exportiert werden; "
                                    "eine Übernahme ist erst nach Anlegen der Datei durch WoW möglich.")
        else:
            count = state.localized_counts[LOCALES.index(locale)]
            self.saved_hint.setText(f"{count} auswertbare persönliche Pools mit Texten in {LANGUAGE_LABELS[locale]}. "
                                    "Der Sammlungsdialog prüft den vollständigen Bestand erneut.")
        self.checkpoint_hint.setText({
            "unselected": "", "absent": "Kein lokaler Sammlungsarbeitsstand gefunden.",
            "present": "Lokaler Arbeitsstand vorhanden. In der Sammlungswerkstatt erst prüfen, "
                       "wiederherstellen oder ausdrücklich verwerfen.",
            "unclear": "Arbeitsstand nicht sicher prüfbar. Sammlungswerkstatt zur Klärung öffnen.",
        }[state.checkpoint])
        self.goal.setEnabled(state.can_prepare("revise", locale))
        for code, button in self.task_buttons.items():
            button.setEnabled(state.can_prepare(code, locale))
        self.task_buttons["collection"].setText(
            "Arbeitsstand prüfen…" if state.checkpoint in ("present", "unclear") else
            "Sammlungswerkstatt öffnen…")

    def open_profile(self):
        self.panel.open_lore_profile()
        self.panel.load_inventory()

    def launch(self, task):
        # Refresh the exact currently selected target and check the same local gates.
        if self.panel.section != "ai":
            return
        self.panel.load_inventory()
        locale = self.language.currentData()
        if not self.state.can_prepare(task, locale):
            return
        if task == "generate":
            self.panel.open_generator(initial_locale=locale)
        elif task == "collection":
            self.panel.open_collection_workshop()
        else:
            self.panel.open_collection_workshop(initial_mode=task, initial_locale=locale,
                                                initial_goal=self.goal.currentData() if task == "revise" else None)
