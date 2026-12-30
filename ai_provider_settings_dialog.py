"""Explicit, character-independent provider settings. No hidden network request."""
from __future__ import annotations

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
    QInputDialog, QLineEdit, QMessageBox, QPushButton, QSpinBox, QVBoxLayout,
)

from ai_credentials import CredentialError, credentials
from ai_costs import CostError, UsageTracker
from ai_costs_dialog import CostDialog, finish_usage, usage_label
from ai_provider_settings import (
    ProviderPreferences, SettingsError, preferences, read_preferences, save_preferences,
    test_openai_access, test_openai_generation, generation_test_payload, validate_preferences, list_openai_models, RECOMMENDED_TEXT_MODEL,
)
from character_generation import GenerationError

KEY_TOOLTIP = "Dialogwert; zentral verwalteter Schlüssel oder OPENAI_API_KEY als Vorgabe."


class _AccessWorker(QThread):
    result = Signal(bool, str)

    def __init__(self, key, model, *, generate=False, usage=None):
        super().__init__()
        self._key = key
        self._model = model
        self._generate = generate
        self.usage = usage

    def run(self):
        try:
            if self._generate:
                test_openai_generation(self._key, self._model, usage=self.usage)
                self.result.emit(True, "Generierungstest bestanden: strukturierte Testantwort empfangen. "
                                       "Keine RP-Daten übermittelt.")
            else:
                test_openai_access(self._key, self._model)
                self.result.emit(True, "Modell-Metadaten erfolgreich abgerufen. Keine Textgenerierung geprüft.")
        except (CredentialError, SettingsError, GenerationError) as exc:
            self.result.emit(False, str(exc))
        except Exception:
            self.result.emit(False, "OpenAI-Zugriffsprüfung fehlgeschlagen.")
        finally:
            self._key = ""
            self._model = ""


class _CatalogWorker(QThread):
    result = Signal(object, str)

    def __init__(self, key):
        super().__init__()
        self._key = key

    def run(self):
        try:
            self.result.emit(list_openai_models(self._key), "")
        except (CredentialError, SettingsError, GenerationError) as exc:
            self.result.emit(None, str(exc))
        except Exception:
            self.result.emit(None, "OpenAI-Modellliste konnte nicht geladen werden.")
        finally:
            self._key = ""


class ProviderSettingsDialog(QDialog):
    def __init__(self, parent=None, *, service=None, path=None, initial_key=None, initial_model=None):
        super().__init__(parent)
        self.service = service if service is not None else credentials()
        self.path = path
        self.key_changed = False
        self.preferences_changed = False
        self.worker = None
        self.setWindowTitle("RPTextStudio · KI-Einstellungen")
        self.resize(720, 580)
        self.setMinimumWidth(620)
        layout = QVBoxLayout(self)

        settings = QGroupBox("Vorgaben für neue KI-Dialoge")
        form = QFormLayout(settings)
        self.kind = QComboBox()
        self.kind.addItem("OpenAI (Cloud)", "openai")
        self.kind.addItem("Ollama (lokaler Dienst)", "ollama")
        self.model = QLineEdit()
        self.local_model = QLineEdit()
        self.local_model.setPlaceholderText("Installierte Ollama-Modellkennung")
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.timeout = QSpinBox()
        self.timeout.setRange(10, 600)
        self.timeout.setSuffix(" s")
        for label, widget in (("KI-Anbieter (Charakterwerkstatt)", self.kind),
                              ("OpenAI-Modell", self.model), ("Ollama-Modell", self.local_model),
                              ("Ollama-Port (127.0.0.1)", self.port), ("Ollama-Zeitlimit", self.timeout)):
            form.addRow(label, widget)
        self.save_defaults = QPushButton("Vorgaben speichern")
        self.save_defaults.clicked.connect(self.save_defaults_clicked)
        form.addRow("", self.save_defaults)
        self.cost_button = QPushButton("KI-Kosten / Preise …")
        self.cost_button.clicked.connect(self.open_costs)
        form.addRow("", self.cost_button)
        defaults_hint = QLabel("Vorgaben ohne API-Key; Sprachvergleich und Arbeitsassistent bleiben bei OpenAI.")
        defaults_hint.setWordWrap(True)
        defaults_hint.setMinimumHeight(34)
        form.addRow(defaults_hint)
        layout.addWidget(settings)

        key_group = QGroupBox("OpenAI API-Key (alle Charaktere und KI-Dialoge)")
        key_form = QFormLayout(key_group)
        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.Password)
        self.key.setToolTip("Schlüssel eingeben oder einfügen. Speicherung nur durch ausdrücklichen Klick.")
        key_form.addRow("API-Key", self.key)
        self.key_state = QLabel()
        self.key_state.setWordWrap(True)
        self.key_state.setMinimumHeight(34)
        key_form.addRow(self.key_state)
        credentials_row = QHBoxLayout()
        self.session = QPushButton("Nur für diese Sitzung")
        self.session.clicked.connect(self.store_session)
        self.persist = QPushButton("Dauerhaft speichern…")
        self.persist.clicked.connect(self.store_persistent)
        self.forget = QPushButton("Key entfernen…")
        self.forget.clicked.connect(self.remove_key)
        for button in (self.session, self.persist, self.forget):
            credentials_row.addWidget(button)
        key_form.addRow(credentials_row)
        self.test = QPushButton("OpenAI-Zugriff testen…")
        self.test.clicked.connect(self.test_clicked)
        self.load_models = QPushButton("Verfügbare OpenAI-Modelle anzeigen…")
        self.load_models.clicked.connect(self.load_models_clicked)
        model_actions = QHBoxLayout()
        model_actions.addWidget(self.load_models)
        model_actions.addWidget(self.test)
        key_form.addRow(model_actions)
        self.test_generation = QPushButton("Testtext generieren…")
        self.test_generation.setToolTip("Separate kostenpflichtige Responses-API-Testanfrage möglich; keine RP-Daten.")
        self.test_generation.clicked.connect(self.test_generation_clicked)
        key_form.addRow("", self.test_generation)
        hint = QLabel("Dauerhaft: nur Windows-Anmeldeinformationsverwaltung, aktueller Benutzer und "
                      "Rechner. Andere Prozesse desselben Windows-Kontos können darauf zugreifen. "
                      "Kein API-Key in Einstellungen oder Profil-/Sammlungsexporten. "
                      "Ein Nur-Sitzungs-Key ersetzt einen vorhandenen dauerhaften Key nicht.")
        hint.setWordWrap(True)
        hint.setMinimumHeight(52)
        key_form.addRow(hint)
        layout.addWidget(key_group)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setMinimumHeight(38)
        layout.addWidget(self.status)
        self.usage_label = usage_label(layout)
        layout.addStretch()
        close = QPushButton("Schließen")
        close.clicked.connect(self.reject)
        layout.addWidget(close)

        try:
            p = read_preferences(self.path)
        except SettingsError as exc:
            self.status.setText(str(exc))
            p = ProviderPreferences()
        self.kind.setCurrentIndex(self.kind.findData(p.provider))
        self.model.setText(initial_model if initial_model is not None else p.openai_model)
        self.local_model.setText(p.ollama_model)
        self.port.setValue(p.ollama_port)
        self.timeout.setValue(p.ollama_timeout)
        self.refresh_key(initial_key)

    def refresh_key(self, initial=None):
        state = self.service.state()
        self.key.setText(state.key if initial is None else initial)
        source = {"session": "Nur für diese Programmsitzung", "windows": "Windows-Anmeldeinformation",
                  "environment": "Umgebungsvariable OPENAI_API_KEY", "none": "Kein zentraler API-Key"}[state.source]
        saved = ("vorhanden" if state.saved else "nicht vorhanden") if state.saved is not None else "nicht prüfbar"
        label = f"Aktive Vorgabe: {source}. Dauerhafter Windows-Eintrag: {saved}."
        if not self.service.store.available:
            label += " Dauerhafte Speicherung auf diesem System nicht verfügbar."
        if state.error:
            label += " " + state.error
        self.key_state.setText(label)
        self.persist.setEnabled(self.service.store.available and self.worker is None)

    def save_defaults_clicked(self):
        try:
            p = ProviderPreferences(self.kind.currentData(), self.model.text(), self.local_model.text(),
                                    self.port.value(), self.timeout.value())
            # Detect accidental key paste using both the editable field and
            # active central credential. Only the exact preference fields are written.
            p = validate_preferences(p, secret=self.key.text().strip())
            save_preferences(p, self.path, secret=self.service.state().key)
            self.preferences_changed = True
            self.status.setText("KI-Vorgaben gespeichert. Zugangsdaten unverändert.")
        except SettingsError as exc:
            self.status.setText(str(exc))

    def store_session(self):
        try:
            self.service.use_for_session(self.key.text())
            self.key_changed = True
            self.refresh_key()
            self.status.setText("API-Key für neue Dialoge in dieser Programmsitzung übernommen.")
        except CredentialError as exc:
            self.status.setText(str(exc))

    def store_persistent(self):
        if not self.service.store.available:
            self.status.setText("Dauerhafte Speicherung auf diesem System nicht verfügbar.")
            return
        if QMessageBox.question(self, "API-Key speichern",
                                "OpenAI-Key für dieses Windows-Benutzerkonto auf diesem Rechner "
                                "speichern und einen bestehenden RPTextStudio-Key ersetzen?") != QMessageBox.Yes:
            return
        try:
            # Never persist through preference writes, cloud calls or imports.
            self.service.persist(self.key.text())
            self.key_changed = True
            self.refresh_key()
            self.status.setText("API-Key im Windows-Anmeldedatenspeicher gespeichert und erneut gelesen.")
        except CredentialError as exc:
            self.status.setText(str(exc))

    def remove_key(self):
        if QMessageBox.question(self, "API-Key entfernen",
                                "Den RPTextStudio-Key aus Sitzung und Windows-Anmeldeinformationen "
                                "entfernen (soweit verfügbar)? OPENAI_API_KEY bleibt unverändert.") != QMessageBox.Yes:
            return
        try:
            self.service.forget()
            self.key_changed = True
            self.refresh_key()
            self.status.setText("RPTextStudio-Schlüssel entfernt. Eine gesetzte Umgebungsvariable bleibt wirksam."
                                if self.service.store.available else
                                "Sitzungsschlüssel entfernt. Kein Windows-Speicher verfügbar; Umgebungsvariable unverändert.")
        except CredentialError as exc:
            self.status.setText(str(exc))

    def test_clicked(self):
        if self.worker is not None:
            return
        if QMessageBox.question(self, "OpenAI-Zugriff testen",
                                "Einmalig Modell-Metadaten bei api.openai.com mit dem eingegebenen Key "
                                "abrufen? Keine RP-Texte, Profile oder Textgenerierung.") != QMessageBox.Yes:
            return
        self.usage_label.clear()
        self.worker = _AccessWorker(self.key.text(), self.model.text())
        self.worker.result.connect(self.test_result)
        self.worker.finished.connect(self.test_finished)
        self.start_worker("OpenAI-Modellzugriff wird geprüft …")

    def open_costs(self):
        try:
            dialog = CostDialog(self, self.model.text(), secret=self.key.text().strip())
        except CostError as exc:
            self.status.setText(str(exc))
            return
        dialog.exec()
        dialog.deleteLater()

    def test_generation_clicked(self):
        if self.worker is not None:
            return
        usage = UsageTracker("openai", self.model.text())
        estimate = usage.estimate((generation_test_payload(self.model.text()),))
        if QMessageBox.question(self, "OpenAI-Textgenerierung testen",
                                "Einmalig eine kurze synthetische JSON-Testanfrage an api.openai.com "
                                "mit dem eingegebenen Key und Modell senden (maximal 1024 Ausgabetokens)? "
                                "Die Anfrage kann Kosten verursachen. Keine RP-Texte oder Profile werden übertragen. "
                                "Keine automatische Wiederholung.\n\n" + usage.preview(estimate),
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        self.usage_label.setText("Nutzungsdaten werden erfasst.")
        self.worker = _AccessWorker(self.key.text(), self.model.text(), generate=True, usage=usage)
        self.worker.result.connect(self.test_result)
        self.worker.finished.connect(self.test_finished)
        self.start_worker("OpenAI-Textgenerierung wird geprüft …")

    def load_models_clicked(self):
        if self.worker is not None:
            return
        if QMessageBox.question(self, "OpenAI-Modelle abrufen",
                                "Einmalig die Modellliste bei api.openai.com mit dem eingegebenen Key "
                                "abrufen? Keine RP-Texte, Profile oder Textgenerierung.") != QMessageBox.Yes:
            return
        self.usage_label.clear()
        self.worker = _CatalogWorker(self.key.text())
        self.worker.result.connect(self.catalog_result)
        self.worker.finished.connect(self.test_finished)
        self.start_worker("OpenAI-Modellliste wird abgerufen …")

    def start_worker(self, status):
        for widget in (self.key, self.model, self.load_models, self.test, self.test_generation, self.session,
                       self.persist, self.forget, self.save_defaults, self.cost_button):
            widget.setEnabled(False)
        self.status.setText(status)
        self.worker.start()

    def catalog_result(self, catalog, error):
        if catalog is None:
            self.status.setText("Modellliste nicht verfügbar: " + error)
            return
        current = self.model.text().strip()
        availability = ("Bisherige Kennung in der Modellliste." if current in catalog.ids else
                        "Bisherige Kennung nicht in der Liste." if catalog.complete else
                        "Ergebnis unvollständig; bisherige Kennung nicht geprüft.")
        self.status.setText(availability + " Metadaten bestätigen keine Textgenerierung.")
        if not catalog.suggested:
            self.status.setText(self.status.text() + " Keine bekannten Textmodell-Kandidaten; manuelle Eingabe bleibt möglich.")
            return
        models = list(catalog.suggested)
        hint = "Textmodell-Kandidaten (Metadaten, keine Funktions- oder Kostengarantie). " + availability
        if RECOMMENDED_TEXT_MODEL in models:
            hint += "\nFür kostenbewusste Serien: " + RECOMMENDED_TEXT_MODEL
        choice, accepted = QInputDialog.getItem(self, "OpenAI-Modell auswählen", hint,
                                                models, models.index(current) if current in models else 0, False)
        if accepted and choice in models:
            self.model.setText(choice)
            self.status.setText("Modell ausgewählt. Erst „Vorgaben speichern“ übernimmt es in die neuen KI-Dialoge.")


    def test_result(self, ok, result):
        self.status.setText(result if ok else "Prüfung nicht bestanden: " + result)

    def test_finished(self):
        worker, self.worker = self.worker, None
        finish_usage(self.usage_label, worker)
        worker.deleteLater()
        for widget in (self.key, self.model, self.load_models, self.test, self.test_generation,
                       self.session, self.forget, self.save_defaults, self.cost_button):
            widget.setEnabled(True)
        self.persist.setEnabled(self.service.store.available)

    def reject(self):
        if self.worker is None:
            super().reject()
        else:
            self.status.setText("Bitte die laufende OpenAI-Abfrage abwarten.")

    def closeEvent(self, event):
        if self.worker is not None:
            event.ignore()
            self.status.setText("Bitte die laufende OpenAI-Abfrage abwarten.")
        else:
            super().closeEvent(event)


def open_settings_for_fields(parent, key, model):
    dialog = ProviderSettingsDialog(parent, initial_key=key.text(), initial_model=model.text())
    dialog.exec()
    if dialog.key_changed:
        key.setText(credentials().state().key)
    if dialog.preferences_changed:
        model.setText(preferences().openai_model)
    dialog.deleteLater()
