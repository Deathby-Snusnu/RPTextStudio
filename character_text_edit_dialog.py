"""Explicit edit and exact diff approval for one localized personal text pool."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel,
    QAbstractItemView, QHeaderView, QHBoxLayout, QPlainTextEdit, QTabWidget,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QMessageBox, QWidget,
)
from character_texts import LOCALES, CharacterDataError
from character_text_edit import CONTEXTS, validate_key, validate_entries
from character_text_transfer import TransferPlan
from character_text_presentation import LANGUAGE_LABELS, AREA_LABELS, CONTEXT_LABELS
from character_pool_kinds import (
    ORDINARY, AMBIENT, MUSIC, KIND_LABELS, available_kinds, ambient_keys,
    pool_kind, key_options, editor_key,
)


class PoolEditDialog(QDialog):
    def __init__(self, *, pool=None, keys=(), registry_keys=(), addon="RPChatMod",
                 default_kind=ORDINARY, default_locale="deDE", parent=None, friendly=False, target=""):
        super().__init__(parent)
        self.setWindowTitle("Persönlichen Textpool bearbeiten" if pool else "Persönlichen Textpool anlegen")
        self.resize(730, 510)
        self.pool = pool
        self.addon = addon
        self.friendly = friendly
        self.keys = tuple(keys)
        self.registry_keys = tuple(registry_keys)
        layout = QVBoxLayout(self)
        if target:
            identity = QLabel(target)
            identity.setTextFormat(Qt.PlainText)
            identity.setWordWrap(True)
            layout.addWidget(identity)
        form = QFormLayout()
        self.locale = QComboBox()
        self.locale.addItems(LOCALES)
        self.locale.setCurrentText(pool.locale if pool else default_locale)
        self.locale.setEnabled(pool is None)
        if friendly:
            for i, lang in enumerate(LOCALES):
                self.locale.setItemData(i, LANGUAGE_LABELS[lang], Qt.ToolTipRole)
            self.locale.setToolTip("deDE = Deutsch · enUS = Englisch · frFR = Französisch")
        form.addRow("Sprache:", self.locale)
        self.kind = QComboBox()
        for kind in available_kinds(addon):
            self.kind.addItem(AREA_LABELS[kind] if friendly else KIND_LABELS[kind], kind)
        initial = pool_kind(addon, pool.key) if pool else default_kind
        self.kind.setCurrentIndex(max(0, self.kind.findData(initial)))
        self.kind.setEnabled(pool is None)
        form.addRow("Bereich:", self.kind)
        self.key = QComboBox()
        self.key.setInsertPolicy(QComboBox.NoInsert)
        self.key.setEnabled(pool is None)
        form.addRow("RP-Schlüssel:", self.key)
        self.context = QComboBox()
        self.context.addItems(CONTEXTS)
        self.context.setCurrentText(pool.context if pool else "direkt")
        self.context.setEnabled(pool is None)
        if friendly:
            for i, context in enumerate(CONTEXTS):
                self.context.setItemData(i, CONTEXT_LABELS.get(context, context), Qt.ToolTipRole)
            self.context.setToolTip("Direkt = ohne Zielkontext · Ziel = auf ein Ziel bezogen · Gruppe = Gruppen-RP")
        form.addRow("Kontext:", self.context)
        layout.addLayout(form)
        self.hint = QLabel()
        self.hint.setTextFormat(Qt.PlainText)
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        self.kind.currentIndexChanged.connect(self.configure_kind)
        self.configure_kind()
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

    def configure_kind(self, *_):
        kind = self.kind.currentData()
        self.key.clear()
        if self.pool:
            self.key.setEditable(False)
            self.key.addItem(self.pool.key)
        else:
            self.key.setEditable(kind != AMBIENT)
            self.key.addItems(key_options(self.addon, kind, self.keys, self.registry_keys))
            if kind != AMBIENT:
                # A choice is explicit; do not silently create the first suggestion.
                self.key.setCurrentIndex(-1)
                self.key.setEditText("")
                self.key.lineEdit().setPlaceholderText(
                    "z. B. FIREBALL oder MUSIC_FIREBALL" if kind == MUSIC else "z. B. HUNTERS_MARK")
        common = ("Eine RP-Zeile pro Zeile. %% = Prozent; *Text* = Emote "
                  "(außer RPChatMod). Gruppentexte ohne Zielnamen.")
        if kind == AMBIENT:
            specific = ("Nur Texte ohne %s; AMBIENT_DEFAULT gilt allgemein, Kategorien haben Vorrang. "
                        "Es gelten weiterhin Ambient-Einstellungen und der vorhandene Ausgabeweg.")
            if self.addon == "HexerRP":
                specific += (" %p = verfügbarer Dämon. Dämonische Kategorien nur explizit; "
                             "DEMONIC_WHISPER als *…* schreiben.")
            if self.pool and self.pool.key not in ambient_keys(self.addon):
                specific += " Vorhandener individueller Schlüssel; Ambient-Erreichbarkeit nicht bestätigt."
        elif kind == MUSIC:
            specific = ("Schlüssel aus der lokalen Zauberregistrierung oder manuell eingeben; "
                        "MUSIC_ wird bei Bedarf ergänzt. MusicRP muss aktiviert sein und die "
                        "Zufallsauswahl erfolgreich sein. Die persönliche Textpriorität steuert die Quellenwahl.")
            if self.addon == "HexerRP":
                specific += " %s = Ziel, %p = Dämon, sofern verfügbar."
            else:
                specific += " Diese MusicRP-Texte funktionieren ohne Zielplatzhalter %s."
            if not self.registry_keys and not self.pool:
                specific += " Lokale Zauberregistrierung fehlt oder enthält keine Schlüssel für dieses AddOn."
        else:
            specific = ("%s = Ziel; %p nur für HexerRP. Eigene Schlüssel sind syntaktisch prüfbar, "
                        "ihre Erreichbarkeit im Client ist nicht garantiert.")
        self.hint.setText(common + "\n" + specific)

    def selected_key(self):
        if self.pool:
            return self.pool.key
        return editor_key(self.addon, self.kind.currentData(), self.key.currentText())

    def accept(self):
        try:
            key = self.selected_key()
            validate_key(key)
            kind = self.kind.currentData()
            if not self.pool:
                if pool_kind(self.addon, key) != kind:
                    raise CharacterDataError("Bitte den passenden Bereich für diesen RP-Schlüssel auswählen.")
                if kind == AMBIENT and key not in ambient_keys(self.addon):
                    raise CharacterDataError("Bitte eine unterstützte Ambient-Kategorie auswählen.")
                if kind == MUSIC:
                    validate_key(key.removeprefix("MUSIC_"))
            entries = tuple(self.entries.toPlainText().splitlines())
            if not entries:
                raise CharacterDataError("Bitte mindestens einen Text eingeben.")
            validate_entries(self.addon, self.context.currentText(), entries, key=key)
        except CharacterDataError as exc:
            QMessageBox.warning(self, "Persönliche RP-Texte", str(exc))
            return
        super().accept()


class TransferComparison(QWidget):
    """Readable before/after view of the same immutable plan as the raw diff."""
    def __init__(self, plan, parent=None):
        super().__init__(parent)
        self.changes = plan.pool_changes
        layout = QVBoxLayout(self)
        hint = QLabel("Geänderte persönliche Textpools auswählen und vergleichen. "
                      "Unveränderte Pools sind nicht aufgeführt; der technische Diff bleibt verfügbar.")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.table = QTableWidget(len(self.changes), 4, self)
        self.table.setHorizontalHeaderLabels(("Sprache", "RP-Schlüssel", "Kontext", "Änderung"))
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().hide()
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for row, change in enumerate(self.changes):
            values = (LANGUAGE_LABELS.get(change.locale, change.locale), change.key,
                      CONTEXT_LABELS.get(change.context, change.context), change.status)
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                self.table.setItem(row, column, item)
        layout.addWidget(self.table, 1)
        row = QHBoxLayout()
        self.before_label, self.after_label = QLabel("Vorher"), QLabel("Nachher")
        self.before_text, self.after_text = QPlainTextEdit(), QPlainTextEdit()
        for label, editor in ((self.before_label, self.before_text), (self.after_label, self.after_text)):
            column = QVBoxLayout()
            editor.setReadOnly(True)
            editor.setAccessibleName(label.text())
            column.addWidget(label)
            column.addWidget(editor, 1)
            row.addLayout(column, 1)
        layout.addLayout(row, 2)
        self.table.currentCellChanged.connect(self.show_pool)
        if self.changes:
            self.table.setCurrentCell(0, 0)
            self.show_pool(0)
        else:
            self.show_pool(-1)

    def show_pool(self, row, *_):
        selected = self.changes[row] if 0 <= row < len(self.changes) else None
        for title, label, editor, values in (
                ("Vorher", self.before_label, self.before_text, selected.before if selected else None),
                ("Nachher", self.after_label, self.after_text, selected.after if selected else None)):
            if selected is None:
                label.setText(title)
                editor.setPlaceholderText("Kein geänderter Textpool ausgewählt.")
            elif values is None:
                label.setText(f"{title} · kein Textpool")
                editor.setPlaceholderText("Nicht vorhanden")
            else:
                count = len(values)
                unit = "Text" if count == 1 else "Texte"
                label.setText(f"{title} · {count} {unit}")
                editor.setPlaceholderText("")
            editor.setPlainText("\n".join(values) if values is not None else "")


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
        self.diff_view = QPlainTextEdit()
        self.diff_view.setReadOnly(True)
        self.diff_view.setPlainText(plan.diff())
        if isinstance(plan, TransferPlan):
            self.review_tabs = QTabWidget()
            self.transfer_comparison = TransferComparison(plan, self.review_tabs)
            self.review_tabs.addTab(self.transfer_comparison, "Textvergleich")
            self.review_tabs.addTab(self.diff_view, "Lua-Diff (technisch)")
            layout.addWidget(self.review_tabs, 1)
        else:
            layout.addWidget(self.diff_view, 1)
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
