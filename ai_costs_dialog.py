"""Qt controls for local pricing, preview and explicit cost-risk acknowledgement."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QDialog, QDoubleSpinBox, QFormLayout,
                               QLabel, QPushButton, QSpinBox, QVBoxLayout, QHBoxLayout)

from ai_costs import CostError, CostSettings, Rates, model_id, price, read_costs, save_costs


def usage_label(layout):
    label = QLabel()
    label.setTextFormat(Qt.PlainText)
    label.setWordWrap(True)
    layout.addWidget(label)
    return label


def finish_usage(label, worker):
    tracker = getattr(worker, "usage", None)
    if tracker is not None:
        label.setText(tracker.summary())


def add_cost_preview(layout, tracker, payloads, send):
    estimate = tracker.estimate(payloads)
    label = usage_label(layout)
    label.setText(tracker.preview(estimate))
    if estimate.warnings:
        confirm = QCheckBox("Warnhinweise gelesen; diesen Lauf ausdrücklich freigeben.")
        layout.addWidget(confirm)
        send.setEnabled(False)
        confirm.toggled.connect(send.setEnabled)
    return estimate


def confirm_cost(parent, tracker, payloads, title, explanation):
    dialog = QDialog(parent)
    dialog.setWindowTitle(title)
    dialog.setMinimumWidth(550)
    layout = QVBoxLayout(dialog)
    label = QLabel(explanation)
    label.setWordWrap(True)
    layout.addWidget(label)
    buttons = QHBoxLayout()
    send = QPushButton("Anfragen senden")
    send.setAutoDefault(False)
    send.clicked.connect(dialog.accept)
    cancel = QPushButton("Abbrechen")
    cancel.setDefault(True)
    cancel.clicked.connect(dialog.reject)
    add_cost_preview(layout, tracker, payloads, send)
    buttons.addWidget(send)
    buttons.addWidget(cancel)
    layout.addLayout(buttons)
    return dialog.exec() == QDialog.Accepted


class CostDialog(QDialog):
    def __init__(self, parent, model, *, secret="", path=None):
        super().__init__(parent)
        self.model = model_id(model.strip(), secret)
        self.secret, self.path = secret, path
        self.snapshot = read_costs(path)
        self.setWindowTitle("KI-Kosten und Warnschwellen")
        self.setMinimumWidth(520)
        layout = QVBoxLayout(self)
        heading = usage_label(layout)
        heading.setText("OpenAI-Modell: " + self.model + "\nPreise selbst aus der aktuellen Anbieterpreisliste übernehmen. "
                        "USD je 1 Million Tokens; keine automatische Preisabfrage oder Abrechnung.")
        form = QFormLayout()
        old = self.snapshot.settings
        rates = old.rates(self.model)
        self.configured = QCheckBox("Preise für dieses Modell hinterlegen")
        self.configured.setChecked(rates is not None)
        form.addRow(self.configured)
        def decimal(value):
            field = QDoubleSpinBox()
            field.setDecimals(6)
            field.setRange(0, 1_000_000)
            field.setValue(float(value))
            return field
        self.input = decimal(rates.input if rates else 0)
        self.output = decimal(rates.output if rates else 0)
        self.has_cached = QCheckBox("Cache-Preis bekannt")
        self.has_cached.setChecked(rates is not None and rates.cached is not None)
        self.cached = decimal(rates.cached if rates and rates.cached is not None else 0)
        form.addRow("Eingabe", self.input)
        form.addRow("Ausgabe", self.output)
        form.addRow(self.has_cached)
        form.addRow("Cache-Eingabe", self.cached)
        self.requests = QSpinBox()
        self.requests.setRange(1, 10000)
        self.requests.setValue(old.warn_requests)
        self.tokens = QSpinBox()
        self.tokens.setRange(1, 100_000_000)
        self.tokens.setValue(old.warn_tokens)
        self.amount = decimal(old.warn_usd)
        form.addRow("Warnung ab Anfragen", self.requests)
        form.addRow("Warnung ab geschätzten Tokens", self.tokens)
        form.addRow("Warnung ab USD", self.amount)
        layout.addLayout(form)
        self.status = usage_label(layout)
        self.status.setText("Warnschwellen gelten für alle Modelle. Sie sind keine Kostenlimits. "
                            "Andere Modellpreise bleiben erhalten.")
        self.configured.toggled.connect(self.refresh)
        self.has_cached.toggled.connect(self.refresh)
        self.refresh()
        row = QHBoxLayout()
        save = QPushButton("Speichern")
        save.clicked.connect(self.save)
        cancel = QPushButton("Abbrechen")
        cancel.clicked.connect(self.reject)
        row.addWidget(save)
        row.addWidget(cancel)
        layout.addLayout(row)

    def refresh(self):
        enabled = self.configured.isChecked()
        for field in (self.input, self.output, self.has_cached):
            field.setEnabled(enabled)
        self.cached.setEnabled(enabled and self.has_cached.isChecked())

    def save(self):
        def number(field):
            return price(f"{field.value():.6f}")
        models = dict(self.snapshot.settings.models)
        if self.configured.isChecked():
            models[self.model] = Rates(number(self.input), number(self.output),
                                       number(self.cached) if self.has_cached.isChecked() else None)
        else:
            models.pop(self.model, None)
        settings = CostSettings(tuple(models.items()), self.requests.value(), self.tokens.value(), number(self.amount))
        try:
            self.snapshot = save_costs(settings, self.snapshot, self.path, secret=self.secret)
        except CostError as exc:
            self.status.setText(str(exc))
            return
        self.accept()
