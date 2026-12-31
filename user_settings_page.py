"""U08 settings and help: one entrance to the established dialog workflows."""
from PySide6.QtWidgets import QFrame, QGridLayout, QGroupBox, QScrollArea, QVBoxLayout, QWidget

from app_build_info import APP_VERSION, build_identity
import app_update_dialog
from user_settings_status import provider_summary, update_summary
from user_workspace import button, label
from view_mode import EXPERT


class UserSettingsPage(QScrollArea):
    def __init__(self, studio):
        super().__init__(studio)
        self.studio = studio
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setAccessibleName("Einstellungen und Hilfe")
        body = QWidget()
        self.setWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)
        layout.addWidget(label("Einstellungen und Hilfe", heading=True))
        self.version = label(f"RPTextStudio {APP_VERSION} · {build_identity()}")
        layout.addWidget(self.version)

        settings = self.group(layout, "Einstellungen")
        self.installation_status = label("")
        self.installation_button = self.task(
            settings, 0, "WoW-Installation", self.installation_status,
            "Installation auswählen…", lambda: studio.choose_user_installation())
        self.provider_status = label("")
        self.ai_button = self.task(
            settings, 1, "KI-Anbieter, Modell und Kosten", self.provider_status,
            "KI-Einstellungen…", self.open_ai)
        self.expert_button = self.task(
            settings, 2, "Ansicht wechseln",
            label("Die Expertenansicht bietet die AddOn-Quelltextwerkzeuge. "
                  "Ungespeicherte Entwürfe bleiben beim Wechsel erhalten."),
            "Zur Expertenansicht", lambda: studio.set_view_mode(EXPERT))

        updates = self.group(layout, "Programm-Updates")
        self.update_status = label("")
        self.update_button = self.task(
            updates, 0, "App-Version und Updateprüfung", self.update_status,
            "Nach Updates suchen…", lambda: studio.open_app_updates())
        self.startup_status = label("")
        updates.addWidget(self.startup_status, 2, 0, 1, 2)
        updates.addWidget(label("Im Update-Dialog lässt sich die automatische Startprüfung einstellen. "
                                "Download und Installerstart erfordern separate Aktionen und Prüfungen."),
                          3, 0, 1, 2)

        help_group = self.group(layout, "Hilfe und Diagnose")
        self.manual_button = self.task(
            help_group, 0, "Bedienungsanleitung",
            label("Schritt-für-Schritt-Hilfe zu den Anwenderbereichen und zum Experteneditor."),
            "Handbuch öffnen", lambda: studio.show_help())
        self.diagnostics_button = self.task(
            help_group, 1, "Status und Diagnose",
            label("Lokale Übersicht über WoW, AddOns, KI und App-Updates; bereinigten Bericht kopieren. "
                  "Onlineprüfungen nur nach ausdrücklicher Aktion."),
            "Diagnose öffnen…", lambda: studio.open_diagnostics())

        support = self.group(layout, "Feedback und Unterstützung")
        self.feedback_button = self.task(
            support, 0, "Fehler melden und Ideen vorschlagen",
            label("GitHub-Issue-Entwurf prüfen und anschließend selbst veröffentlichen. "
                  "Keine automatisch übertragenen Charaktertexte oder Zugangsdaten."),
            "Feedback geben…", lambda: studio.open_feedback())
        self.support_button = self.task(
            support, 1, "Projekt freiwillig unterstützen",
            label("RPTextStudio bleibt kostenlos. Auch ein Dankeschön, Fehlerberichte und Ideen helfen. "
                  "Externe Unterstützungslinks öffnen sich nur auf deinen Klick im Dialog."),
            "Projekt unterstützen…", lambda: studio.open_project_support())
        self.about_button = self.task(
            support, 2, "Über RPTextStudio", label("Versionsinformation und Programmbeschreibung."),
            "Über RPTextStudio…", lambda: studio.show_about())
        layout.addStretch(1)

    @staticmethod
    def group(layout, title):
        group = QGroupBox(title)
        grid = QGridLayout(group)
        grid.setColumnStretch(0, 1)
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(8)
        layout.addWidget(group)
        return grid

    @staticmethod
    def task(grid, row, title, description, action, callback):
        title_label = label(title)
        font = title_label.font()
        font.setBold(True)
        title_label.setFont(font)
        grid.addWidget(title_label, 2 * row, 0)
        grid.addWidget(description, 2 * row + 1, 0)
        action_button = button(action, callback)
        grid.addWidget(action_button, 2 * row, 1, 2, 1)
        return action_button

    def refresh(self):
        panel = self.studio.personal_workspace.panel
        self.installation_status.setText(
            "Noch keine Installation im Charakter-Arbeitsbereich gewählt." if panel is None else
            f"Installation ausgewählt · {len(panel.characters)} zuletzt erkannte Charaktere.")
        self.refresh_provider()
        self.refresh_updates()

    def refresh_provider(self):
        self.provider_status.setText(provider_summary() + " · Zugang nicht geprüft.")

    def open_ai(self):
        self.studio.open_ai_settings()
        self.refresh_provider()

    def refresh_updates(self):
        controller = getattr(self.studio, "app_updates", None)
        if controller is None:
            return
        self.update_status.setText(update_summary(
            result=controller.result, busy=controller.busy,
            downloading=controller.downloading, staged=controller.staged is not None,
            failed=bool(controller.error)))
        self.startup_status.setText(
            ("Automatische Startprüfung: eingeschaltet." if controller.startup_enabled()
             else "Automatische Startprüfung: ausgeschaltet.")
            if app_update_dialog.startup_check_supported() else
            "Automatische Startprüfung nur in der gebauten Windows-App verfügbar.")
