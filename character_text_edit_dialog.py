"""Explicit edit and exact diff approval for one localized personal text pool."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel,
    QPlainTextEdit, QVBoxLayout,
)
from character_texts import LOCALES
from character_text_edit import CONTEXTS


class PoolEditDialog(QDialog):
    def __init__(self, *, pool=None, keys=(), default_locale="deDE", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Persönlichen Textpool bearbeiten" if pool else "Persönlichen Textpool anlegen")
        self.resize(690, 480)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.locale = QComboBox()
        self.locale.addItems(LOCALES)
        self.locale.setCurrentText(pool.locale if pool else default_locale)
        self.locale.setEnabled(pool is None)
        form.addRow("Sprache:", self.locale)
        self.key = QComboBox()
        self.key.setEditable(True)
        self.key.setInsertPolicy(QComboBox.NoInsert)
        self.key.addItems(keys)
        self.key.setCurrentText(pool.key if pool else "")
        self.key.setEnabled(pool is None)
        self.key.lineEdit().setPlaceholderText("z. B. HUNTERS_MARK")
        form.addRow("RP-Schlüssel:", self.key)
        self.context = QComboBox()
        self.context.addItems(CONTEXTS)
        self.context.setCurrentText(pool.context if pool else "direkt")
        self.context.setEnabled(pool is None)
        form.addRow("Kontext:", self.context)
        layout.addLayout(form)
        hint = QLabel("Eine RP-Zeile pro Zeile. %s = Ziel, %% = Prozent, *Text* = Emote "
                      "(außer RPChatMod); %p ist nur für HexerRP bestätigt. "
                      "Gruppentexte ohne Zielnamen. Eigene Schlüssel werden syntaktisch geprüft, "
                      "ihre Erreichbarkeit im Client ist nicht garantiert.")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.entries = QPlainTextEdit()
        if pool:
            self.entries.setPlainText("\n".join(pool.entries))
        self.entries.setPlaceholderText("Beim Bart, das hat gesessen!")
        layout.addWidget(self.entries, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Änderungsvorschau…")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class PoolReviewDialog(QDialog):
    def __init__(self, plan, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Änderung der SavedVariables prüfen")
        self.resize(850, 620)
        layout = QVBoxLayout(self)
        char = plan.character
        if hasattr(plan, "review_description"):
            detail = f"{plan.addon} · {plan.review_description}"
        else:
            detail = (f"{plan.addon} · {plan.locale} · {plan.key} · {plan.context}\n"
                      f"{len(plan.before)} → {len(plan.after)} Texte")
        info = QLabel(f"{char.name} – {char.realm} ({char.account})\n"
                      f"{detail}\n"
                      f"{char.saved_variables / (plan.addon + '.lua')}")
        info.setTextFormat(Qt.PlainText)
        info.setWordWrap(True)
        layout.addWidget(info)
        if plan.placeholder_changed:
            warning = QLabel("Platzhalter wurden hinzugefügt, entfernt oder in ihrer Anzahl verändert. "
                             "Bitte die Vorschau besonders sorgfältig prüfen.")
            warning.setWordWrap(True)
            layout.addWidget(warning)
        diff = QPlainTextEdit()
        diff.setReadOnly(True)
        diff.setPlainText(plan.diff())
        layout.addWidget(diff, 1)
        hint = QLabel("Vor dem atomaren Austausch wird eine eindeutige Sicherungskopie erstellt. "
                      "Wenn sich die gespeicherte Datei seit der Vorschau geändert hat, wird abgebrochen.")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.closed = QCheckBox("Alle WoW-Clients sind vollständig beendet.")
        layout.addWidget(self.closed)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        self.save = buttons.button(QDialogButtonBox.Save)
        self.save.setText("Mit Sicherung speichern")
        self.save.setEnabled(False)
        self.closed.toggled.connect(self.save.setEnabled)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
