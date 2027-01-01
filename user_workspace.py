"""Task-oriented entry point. All buttons use existing authoritative workflows."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QLabel, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)


def label(text, *, heading=False):
    item = QLabel(text)
    item.setTextFormat(Qt.PlainText)
    item.setWordWrap(True)
    if heading:
        font = item.font()
        font.setBold(True)
        font.setPointSizeF(max(13, font.pointSizeF() * 1.35))
        item.setFont(font)
    return item


def button(text, callback, *, checkable=False):
    item = QPushButton(text)
    item.setAccessibleName(text)
    item.setCheckable(checkable)
    item.clicked.connect(lambda _checked=False: callback())
    return item


class UserNavigation(QFrame):
    """Page navigation and shared settings/help actions."""
    def __init__(self, studio):
        super().__init__(studio)
        self.setFrameShape(QFrame.StyledPanel)
        self.setAccessibleName("Anwender-Navigation")
        from workspace_layout import scroll_body
        self.scroll, _body, layout = scroll_body(self, navigation=True)
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Expanding)
        self.scroll.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Expanding)
        layout.setContentsMargins(12, 16, 12, 12)
        layout.setSpacing(8)
        layout.addWidget(label("RPTextStudio", heading=True))
        self.home = button("Startseite", studio.open_user_home, checkable=True)
        self.characters = button("Meine Charaktere", studio.open_characters, checkable=True)
        self.personal = button("Meine RP-Texte", studio.open_personal_texts, checkable=True)
        self.workshop = button("KI-Textwerkstatt", studio.open_ai_workshop, checkable=True)
        self.translations = button("Übersetzungen", studio.open_user_translations, checkable=True)
        self.simulator = button("RP-Simulator", studio.open_simulator, checkable=True)
        layout.addWidget(self.home)
        layout.addWidget(self.characters)
        layout.addWidget(self.personal)
        layout.addWidget(self.workshop)
        layout.addWidget(self.translations)
        layout.addWidget(self.simulator)
        self.backup = button("Sichern und übertragen", studio.open_backup, checkable=True)
        layout.addWidget(self.backup)
        layout.addWidget(button("WoW-Installation…", studio.choose_user_installation))
        self.addons = button("Meine AddOns", lambda: studio.open_user_addon_manager(), checkable=True)
        layout.addWidget(self.addons)
        layout.addStretch(1)
        layout.addWidget(button("KI-Einstellungen…", lambda: studio.open_ai_settings()))
        self.settings = button("Einstellungen und Hilfe", studio.open_user_settings, checkable=True)
        layout.addWidget(self.settings)
        self.set_active("home")

    def set_active(self, page):
        self.home.setChecked(page == "home")
        self.characters.setChecked(page == "characters")
        self.addons.setChecked(page == "addons")
        self.personal.setChecked(page == "personal")
        self.workshop.setChecked(page == "ai")
        self.translations.setChecked(page == "translations")
        self.simulator.setChecked(page == "simulator")
        self.backup.setChecked(page == "backup")
        self.settings.setChecked(page == "settings")


class UserHomePage(QScrollArea):
    def __init__(self, studio):
        super().__init__(studio)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setAccessibleName("Anwender-Startseite")
        body = QWidget()
        self.setWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)
        layout.addWidget(label("Was möchtest du tun?", heading=True))
        self.context = label("Noch keine WoW-Installation für persönliche Texte ausgewählt.")
        layout.addWidget(self.context)
        self.drafts = label("")
        self.drafts.hide()
        layout.addWidget(self.drafts)
        self.addons_button = self.task(layout, "Meine AddOns", "Installierte RP-AddOns prüfen, fehlende installieren und Updates vorbereiten.",
                                      "AddOns verwalten", lambda: studio.open_user_addon_manager())
        self.character_button = self.task(layout, "Meine Charaktere", "Charaktere auswählen, RP-Profile, Hintergrundgeschichte und Bezugspersonen pflegen.",
                                         "Charaktere verwalten", studio.open_characters)
        self.texts_button = self.task(layout, "Meine RP-Texte", "Eigene RP-Texte nach AddOn, Sprache und Bereich durchsuchen, anlegen, bearbeiten und ihre Priorität festlegen.",
                                     "RP-Texte öffnen", studio.open_personal_texts)
        self.workshop_button = self.task(layout, "KI-Textwerkstatt", "Eigene RP-Texte erstellen, fehlende Pools ergänzen, Varianten hinzufügen oder bestehende Zeilen verbessern.",
                                         "KI-Textwerkstatt öffnen", studio.open_ai_workshop)
        self.translations_button = self.task(layout, "Übersetzungen", "Persönliche Textbestände in Deutsch, Englisch und Französisch vergleichen und fehlende Übersetzungen vorbereiten.",
                                             "Übersetzungen öffnen", studio.open_user_translations)
        self.simulator_button = self.task(layout, "RP-Simulator", "Persönliche und lokale Standardtexte mit Beispielnamen, Sprache und Testpriorität außerhalb von WoW ausprobieren.",
                                          "RP-Simulator öffnen", studio.open_simulator)
        self.backup_button = self.task(layout, "Sichern und übertragen", "Charakterpakete und Textsammlungen exportieren, importieren oder lokale Textsicherungen wiederherstellen.",
                                       "Sichern und übertragen", studio.open_backup)
        self.installation_button = self.task(layout, "WoW-Installation", "Wähle die Installation, in der du deine Charaktere verwaltest.",
                                             "Installation auswählen…", studio.choose_user_installation)
        self.ai_button = self.task(layout, "KI-Einstellungen", "OpenAI oder lokales Ollama konfigurieren und Kostenwarnungen festlegen. Keine KI-Anfrage beim bloßen Öffnen.",
                                   "KI-Einstellungen öffnen…", lambda: studio.open_ai_settings())
        self.settings_button = self.task(layout, "Einstellungen und Hilfe",
                                         "Updates, Handbuch, Diagnose, Feedback und freiwillige Projektunterstützung zentral erreichen.",
                                         "Einstellungen und Hilfe öffnen", studio.open_user_settings)
        layout.addStretch(1)

    @staticmethod
    def task(layout, title, description, action_text, callback):
        frame = QFrame()
        frame.setFrameShape(QFrame.StyledPanel)
        grid = QGridLayout(frame)
        grid.setContentsMargins(16, 12, 16, 12)
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(4)
        grid.addWidget(label(title, heading=True), 0, 0)
        grid.addWidget(label(description), 1, 0)
        action = button(action_text, callback)
        grid.addWidget(action, 0, 1, 2, 1, Qt.AlignVCenter)
        grid.setColumnStretch(0, 1)
        layout.addWidget(frame)
        return action

    def refresh_context(self, panel, dirty):
        if panel is None:
            self.context.setText("Noch keine WoW-Installation für persönliche Texte ausgewählt.")
        else:
            count = len(panel.characters)
            selection = panel.character.currentText() or "Kein Charakter ausgewählt"
            self.context.setText(f"WoW-Installation: {panel.client_root} · {count} Charakter(e) · {selection}")
        self.drafts.setText("Ungespeicherte Änderungen im Experteneditor vorhanden. Beim Ansichtswechsel bleiben sie erhalten.")
        self.drafts.setVisible(bool(dirty))
