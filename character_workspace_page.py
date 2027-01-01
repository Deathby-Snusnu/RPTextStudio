"""Main-window entry point for the existing reviewed character-text workflows."""
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QLabel, QMessageBox, QPushButton, QWidget

from workspace_layout import scroll_body
from wow_detection import inspect_client
from wow_detection_dialog import WoWDetectionDialog


class CharacterWorkspacePage(QWidget):
    texts_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.panel = None
        self.section = "texts"
        self.user_mode = False
        self.scroll, self.body, self.layout_root = scroll_body(self)
        self.choose_button = QPushButton("WoW-Installation auswählen…")
        self.choose_button.clicked.connect(self.choose_installation)
        self.layout_root.addWidget(self.choose_button, alignment=Qt.AlignLeft)
        self.empty_hint = QLabel("Wähle die WoW-Installation deiner Charaktere. "
                                 "Ein AddOn-Projekt muss dafür nicht geöffnet sein.")
        self.empty_hint.setWordWrap(True)
        self.layout_root.addWidget(self.empty_hint)
        self.layout_root.addStretch(1)

    def choose_installation(self):
        dialog = WoWDetectionDialog(self)
        try:
            if dialog.exec() and dialog.selected_path is not None:
                self.open_client(Path(dialog.selected_path))
        finally:
            dialog.deleteLater()

    def open_client(self, path: Path):
        """Revalidate the explicitly chosen client; no game data is written."""
        candidate = inspect_client(path, "Charakter-Arbeitsbereich")
        if candidate is None:
            QMessageBox.warning(self, "WoW-Installation",
                                "Der ausgewählte WoW-Client ist nicht mehr verfügbar oder nicht plausibel.")
            return False
        if self.panel is not None and self.panel.client_root == candidate.client_root:
            self.refresh()
            return True

        # Reuse the exact same inventory, confirmation and backup paths as the
        # existing AddOn-manager dialog. No copy of the editing backend.
        from character_texts_dialog import CharacterTextsPanel
        panel = CharacterTextsPanel(candidate.client_root, self.body, section=self.section, user_mode=self.user_mode)
        panel.overview.texts_requested.connect(lambda: self.texts_requested.emit())
        if self.panel is not None:
            self.layout_root.removeWidget(self.panel)
            self.panel.hide()
            self.panel.deleteLater()
        else:
            self.layout_root.takeAt(self.layout_root.count() - 1)  # initial stretch
            self.empty_hint.hide()
        self.panel = panel
        self.layout_root.addWidget(panel, 1)
        self.choose_button.setText("WoW-Installation wechseln…")
        return True

    def set_user_mode(self, user_mode, *, refresh=True):
        self.user_mode = bool(user_mode)
        if self.panel is not None:
            self.panel.set_user_mode(self.user_mode, refresh=refresh)

    def set_section(self, section, *, refresh=True):
        self.section = section if section in ("characters", "ai", "translations", "simulator", "backup") else "texts"
        if self.panel is not None:
            self.panel.set_section(self.section, refresh=refresh)

    def refresh(self):
        if self.panel is not None:
            self.panel.reload()
