"""Shared provider defaults, dialog overrides and explicit consent presentation."""
from __future__ import annotations

import json

from ai_credentials import credentials
from ai_costs import UsageTracker
from ai_provider_settings import preferences
from ai_provider_settings_dialog import KEY_TOOLTIP, ProviderSettingsDialog

from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSpinBox, QWidget,
)

from character_generation import GenerationError
from character_generation_openai import DEFAULT_MODEL, OpenAIProvider
from character_generation_ollama import DEFAULT_PORT, DEFAULT_TIMEOUT, OllamaProvider


class ProviderControl(QWidget):
    """Default OpenAI; Ollama is an explicitly selected numeric loopback only."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.form = QFormLayout(self)
        self.form.setContentsMargins(0, 0, 0, 0)
        self.kind = QComboBox()
        self.kind.addItem("OpenAI (Cloud)", "openai")
        self.kind.addItem("Ollama (lokaler Dienst)", "ollama")
        provider_row = QWidget()
        provider_layout = QHBoxLayout(provider_row)
        provider_layout.setContentsMargins(0, 0, 0, 0)
        provider_layout.addWidget(self.kind, 1)
        self.settings_button = QPushButton("KI-Einstellungen…")
        self.settings_button.clicked.connect(self.open_settings)
        provider_layout.addWidget(self.settings_button)
        self.form.addRow("KI-Anbieter", provider_row)
        self.key = QLineEdit(credentials().state().key)
        self.key.setEchoMode(QLineEdit.Password)
        self.key.setToolTip(KEY_TOOLTIP)
        self.model = QLineEdit(DEFAULT_MODEL)
        self.form.addRow("OpenAI API-Key", self.key)
        self.form.addRow("OpenAI-Modell", self.model)
        self.local_model = QLineEdit()
        self.local_model.setPlaceholderText("Installierte Modellkennung aus ollama list")
        self.form.addRow("Ollama-Modell", self.local_model)
        self.local_settings = QWidget()
        row = QHBoxLayout(self.local_settings)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(QLabel("127.0.0.1:"))
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(DEFAULT_PORT)
        row.addWidget(self.port)
        row.addWidget(QLabel("Zeitlimit (s)"))
        self.timeout = QSpinBox()
        self.timeout.setRange(10, 600)
        self.timeout.setValue(DEFAULT_TIMEOUT)
        row.addWidget(self.timeout)
        row.addStretch()
        self.form.addRow("Lokaler Dienst", self.local_settings)
        self.cloud_disabled = QCheckBox("Ollama-Cloud deaktiviert; lokales Modell installiert")
        self.cloud_disabled.setToolTip("OLLAMA_NO_CLOUD=1 setzen und Ollama neu starten. "
                                       "RPTextStudio kann den Serverbetrieb nicht verifizieren.")
        self.form.addRow(self.cloud_disabled)
        self.local_hint = QLabel("Kein API-Key. Server vorher starten und Cloud deaktivieren "
                                 "(OLLAMA_NO_CLOUD=1).")
        self.local_hint.setWordWrap(True)
        self.form.addRow(self.local_hint)
        self.kind.currentIndexChanged.connect(self.refresh)
        self.apply_defaults()

    def apply_defaults(self):
        p = preferences()
        self.kind.setCurrentIndex(self.kind.findData(p.provider))
        self.model.setText(p.openai_model)
        self.local_model.setText(p.ollama_model)
        self.port.setValue(p.ollama_port)
        self.timeout.setValue(p.ollama_timeout)
        self.cloud_disabled.setChecked(False)
        self.refresh()

    def open_settings(self):
        dialog = ProviderSettingsDialog(self, initial_key=self.key.text(), initial_model=self.model.text())
        dialog.exec()
        if dialog.key_changed:
            self.key.setText(credentials().state().key)
        if dialog.preferences_changed:
            self.apply_defaults()
        dialog.deleteLater()

    def refresh(self):
        local = self.kind.currentData() == "ollama"
        for widget in (self.key, self.model):
            self.form.setRowVisible(widget, not local)
        for widget in (self.local_model, self.local_settings, self.cloud_disabled, self.local_hint):
            self.form.setRowVisible(widget, local)
        # Reconfirm if a user switches away and back.
        if not local:
            self.cloud_disabled.setChecked(False)

    def create(self, *, cancelled=None):
        if self.kind.currentData() == "ollama":
            if not self.cloud_disabled.isChecked():
                raise GenerationError("Bitte den lokalen Modellbetrieb und die deaktivierte Ollama-Cloud bestätigen.")
            return OllamaProvider(self.local_model.text(), self.port.value(), self.timeout.value(),
                                  cancelled=cancelled, usage=UsageTracker("ollama", self.local_model.text()))
        return OpenAIProvider(self.key.text(), self.model.text(), cancelled=cancelled,
                              usage=UsageTracker("openai", self.model.text()))


def provider_name(provider):
    return "Ollama" if isinstance(provider, OllamaProvider) else "OpenAI"


def consent_text(provider):
    if isinstance(provider, OllamaProvider):
        return (f"Ziel: {provider.endpoint} (Ollama auf diesem Rechner). Kein API-Key, keine "
                "direkte Cloud-Anfrage durch RPTextStudio. Nur ein vertrauenswürdiger, lokal "
                "konfigurierter Server mit deaktivierter Cloud darf verwendet werden; RPTextStudio "
                "kann nicht prüfen, ob der Server selbst Daten weiterleitet. "
                f"Zeitlimit je Anfrage: {provider.timeout} Sekunden. Ein lokaler Abbruch "
                "garantiert nicht, dass die Modellberechnung auf dem Server endet.")
    return (f"Ziel: {provider.endpoint} (OpenAI). API-Anfragen können Kosten verursachen. "
            f"Zeitlimit je Anfrage: {provider.timeout} Sekunden. Bereits gesendete "
            "Anfragen können auch nach einem Abbruch berechnet werden.")


def preview_payload(provider, request):
    data = provider.payload(request)
    # Reveal every model-visible datum, with nested JSON expanded for readability.
    if isinstance(provider, OllamaProvider):
        data["messages"][1]["content"] = json.loads(request.input_json)
    else:
        data["input"] = json.loads(request.input_json)
    return json.dumps(data, ensure_ascii=False, indent=2)
