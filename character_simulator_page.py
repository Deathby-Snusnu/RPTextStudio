"""Controlled local RP preview, shared character/AddOn selection."""
from html import escape

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit,
    QPushButton, QSpinBox, QTableWidgetItem, QVBoxLayout, QWidget,
)

from workspace_layout import WorkspaceTable, fit_workspace_columns
from character_overview import plain_label
from character_pool_kinds import available_kinds, pool_kind
from character_simulator import (
    PERSONAL, STANDARD, WEIGHTED, SOURCE_LABELS, format_output, inspect_simulator, simulate,
)
from character_text_presentation import AREA_LABELS, CONTEXT_LABELS, LANGUAGE_LABELS, readable_key
from character_text_priority import minimum_version
from character_texts import ADDONS, LOCALES, CharacterDataError


class SimulatorPage(QWidget):
    def __init__(self, panel):
        super().__init__(panel)
        self.panel = panel
        self.model = None
        self.scope = None
        self.visible = []
        self.error = ""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.setAccessibleName("RP-Simulator")
        heading = plain_label("RP-Simulator")
        font = heading.font()
        font.setBold(True)
        font.setPointSizeF(max(13, font.pointSizeF() * 1.35))
        heading.setFont(font)
        layout.addWidget(heading)
        self.identity = plain_label()
        layout.addWidget(self.identity)
        layout.addWidget(plain_label(
            "Nur lokale Textvorschau eines gewählten Pools: keine Lua-Ausführung, "
            "keine echte WoW-Ausgabe, Auslöser, Kanäle oder Cooldowns. "
            "Rassen-, Sprach-, Kontext- und Altbestand-Rückfälle werden nicht nachgebildet."))
        filters = QHBoxLayout()
        filters.addWidget(QLabel("Sprache:"))
        self.language = QComboBox()
        self.language.setAccessibleName("Simulationssprache")
        for code in LOCALES:
            self.language.addItem(LANGUAGE_LABELS[code], code)
        filters.addWidget(self.language)
        filters.addWidget(QLabel("Bereich:"))
        self.kind = QComboBox()
        self.kind.setAccessibleName("Textbereich")
        filters.addWidget(self.kind)
        self.search = QLineEdit()
        self.search.setAccessibleName("RP-Pool suchen")
        self.search.setPlaceholderText("RP-Schlüssel, Kontext oder Text suchen")
        filters.addStretch(1)
        layout.addLayout(filters)
        layout.addWidget(self.search)
        self.summary = plain_label()
        layout.addWidget(self.summary)
        self.table = WorkspaceTable(0, 5)
        self.table.setHorizontalHeaderLabels(("RP-Schlüssel", "Bereich", "Kontext", "Persönlich", "Standard"))
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table, 3)

        self.selection = plain_label("Textpool auswählen.")
        layout.addWidget(self.selection)
        scenario = QHBoxLayout()
        self.target_name = QLineEdit()
        self.pet_name = QLineEdit()
        for label, field in (("Ziel (%s):", self.target_name), ("Dämon (%p):", self.pet_name)):
            scenario.addWidget(QLabel(label))
            field.setAccessibleName(label.rstrip(":"))
            field.setMaxLength(120)
            field.setPlaceholderText("Optionaler Testname")
            scenario.addWidget(field, 1)
        layout.addLayout(scenario)
        controls = QHBoxLayout()
        controls.addWidget(QLabel("Quelle:"))
        self.mode = QComboBox()
        self.mode.setAccessibleName("Vorschauquelle")
        for code, label in SOURCE_LABELS.items():
            self.mode.addItem(label, code)
        controls.addWidget(self.mode)
        self.variant = QComboBox()
        self.variant.setAccessibleName("Textvariante")
        self.variant.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.variant.setMinimumContentsLength(22)
        self.priority = QSpinBox()
        self.priority.setAccessibleName("Testpriorität")
        self.priority.setRange(0, 100)
        self.priority.setValue(100)
        self.priority.setSuffix(" %")
        controls.addWidget(QLabel("Testpriorität:"))
        controls.addWidget(self.priority)
        controls.addStretch(1)
        layout.addLayout(controls)
        variant_row = QHBoxLayout()
        variant_row.addWidget(QLabel("Variante:"))
        variant_row.addWidget(self.variant, 1)
        layout.addLayout(variant_row)
        self.priority_hint = plain_label()
        layout.addWidget(self.priority_hint)
        actions = QHBoxLayout()
        self.sample_button = QPushButton("Testausgabe erzeugen")
        self.batch_button = QPushButton("10 Zufallsausgaben testen")
        self.clear_button = QPushButton("Vorschau leeren")
        for button in (self.sample_button, self.batch_button, self.clear_button):
            actions.addWidget(button)
        actions.addStretch(1)
        layout.addLayout(actions)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setAccessibleName("Simulierte RP-Ausgaben")
        self.output.setPlaceholderText("Testausgabe erzeugen. Musikbezogene Pools werden hier ausschließlich als RP-Text angezeigt.")
        self.output.document().setMaximumBlockCount(120)
        layout.addWidget(self.output, 2)
        self.notice = plain_label()
        layout.addWidget(self.notice)
        self.language.currentIndexChanged.connect(self.refresh)
        self.kind.currentIndexChanged.connect(self.refresh_table)
        self.search.textChanged.connect(self.refresh_table)
        self.table.itemSelectionChanged.connect(self.select_pool)
        self.mode.currentIndexChanged.connect(self.refresh_variants)
        self.variant.currentIndexChanged.connect(self.variant_changed)
        self.target_name.textChanged.connect(self.clear_output)
        self.pet_name.textChanged.connect(self.clear_output)
        self.priority.valueChanged.connect(self.clear_output)
        self.sample_button.clicked.connect(lambda: self.run_samples(1))
        self.batch_button.clicked.connect(lambda: self.run_samples(10))
        self.clear_button.clicked.connect(self.clear_output)
        self.refresh_table()

    def clear_output(self, *_):
        self.output.clear()
        self.notice.clear()

    def refresh(self, *_):
        index = self.panel.character.currentIndex()
        character = self.panel.characters[index] if 0 <= index < len(self.panel.characters) else None
        addon = self.panel.addon.currentText()
        scope = (character, addon)
        if scope != self.scope:
            self.scope = scope
            self.target_name.clear()
            self.pet_name.clear()
        self.pet_name.setEnabled(addon == "HexerRP" and character is not None)
        self.target_name.setEnabled(character is not None and addon in ADDONS)
        self.model = None
        self.error = ""
        self.clear_output()
        if character is None:
            self.identity.setText("Wähle zuerst einen Charakter und danach ein RP-AddOn.")
        else:
            self.identity.setText(f"{character.name} – {character.realm} ({character.account}) · "
                                  + (addon if addon in ADDONS else "AddOn auswählen"))
        if character is not None and addon in ADDONS:
            if self.panel.inventory is None:
                self.error = "Persönliche Datei nicht sicher auswertbar. Bitte neu einlesen."
            else:
                try:
                    self.model = inspect_simulator(character, addon, self.language.currentData(), self.panel.snapshot)
                except (OSError, ValueError) as exc:
                    self.error = f"Keine sichere Vorschau: {exc}"

        previous = self.kind.currentData()
        self.kind.blockSignals(True)
        try:
            self.kind.clear()
            self.kind.addItem("Alle Bereiche", "")
            for kind in available_kinds(addon) if addon in ADDONS else ():
                self.kind.addItem(AREA_LABELS[kind], kind)
            self.kind.setCurrentIndex(max(0, self.kind.findData(previous)))
        finally:
            self.kind.blockSignals(False)
        self.priority.setValue(self.model.priority.value if self.model and self.model.priority else 100)
        self.refresh_table()

    def refresh_table(self, *_):
        self.table.clearSelection()
        self.table.setRowCount(0)
        self.visible = []
        self.clear_output()
        if self.model is not None:
            data = self.model.comparison
            needle = self.search.text().strip().casefold()
            kind = self.kind.currentData()
            for row in data.rows:
                area = pool_kind(data.addon, row.key)
                if kind and area != kind:
                    continue
                if needle and not any(needle in x.casefold() for x in (
                        row.key, readable_key(row.key), row.context, CONTEXT_LABELS[row.context], AREA_LABELS[area],
                        *(line for pool in (row.personal, row.standard) if pool for line in pool.entries))):
                    continue
                self.visible.append(row)
            self.table.setRowCount(len(self.visible))
            for i, row in enumerate(self.visible):
                values = (readable_key(row.key), AREA_LABELS[pool_kind(data.addon, row.key)],
                          CONTEXT_LABELS[row.context], str(len(row.personal.entries)) if row.personal else "–",
                          str(len(row.standard.entries)) if row.standard else "–")
                for col, value in enumerate(values):
                    item = QTableWidgetItem(value)
                    item.setToolTip(value)
                    if col == 0:
                        item.setData(Qt.UserRole, row.key)
                        item.setToolTip(row.key)
                    self.table.setItem(i, col, item)
            fit_workspace_columns(self.table)
            self.table.updateGeometry()
            qualifier = "" if data.personal_complete else " Persönlicher Teilbestand; gewichtete Auswahl gesperrt."
            message = (f"{len(self.visible)} von {len(data.rows)} lokal auswertbaren Pools. "
                       "– = keine eindeutige Variante in dieser Quelle." + qualifier)
            if data.warnings:
                message += f" {len(data.warnings)} Quellenhinweise (Tooltip)."
            self.summary.setText(message)
            self.summary.setToolTip("\n".join(data.warnings))
        else:
            self.summary.setText(self.error or "Kein Textbestand ausgewählt.")
            self.summary.setToolTip("")
        self.select_pool()

    def selected_row(self):
        index = self.table.currentRow()
        return self.visible[index] if self.table.selectedItems() and 0 <= index < len(self.visible) else None

    def select_pool(self):
        row = self.selected_row()
        self.selection.setText(f"{row.key} · {row.context} · Quelle und Variante wählen."
                               if row else "Textpool auswählen.")
        self.clear_output()
        self.refresh_variants()

    def refresh_variants(self, *_):
        row, mode = self.selected_row(), self.mode.currentData()
        self.variant.blockSignals(True)
        try:
            self.variant.clear()
            self.variant.addItem("Zufällige verwendbare Variante", None)
            pool = (row.personal if mode == PERSONAL else row.standard if mode == STANDARD else None) if row else None
            if pool:
                for i, line in enumerate(pool.entries):
                    self.variant.addItem(f"{i + 1} · {line[:85]}", i)
                    self.variant.setItemData(self.variant.count() - 1, "<qt>" + escape(line) + "</qt>", Qt.ToolTipRole)
            self.variant.setCurrentIndex(0)
        finally:
            self.variant.blockSignals(False)
        self.clear_output()
        self.update_actions()

    def variant_changed(self, *_):
        self.clear_output()
        self.update_actions()

    def update_actions(self, *_):
        row, mode = self.selected_row(), self.mode.currentData()
        model = self.model
        supported = bool(model and model.weighted_available)
        # Keep the explicit selection, never silently change requested mode.
        self.variant.setEnabled(row is not None and mode != WEIGHTED)
        self.priority.setEnabled(row is not None and mode == WEIGHTED and supported)
        if model and model.priority is not None:
            state = {"valid": "gespeichert", "default": "Standardwert", "invalid": "ungültig; Modell-Standardwert"}
            priority_text = f"Lokal: {model.priority.value} % ({state[model.priority.state]}). "
        else:
            priority_text = "Keine persönliche Priorität aus Datei belegt. "
        if supported:
            priority_text += "Testwert ändert keine Datei. Nur Quellenwahl, keine Gesamtausgabechance."
        elif model and not model.version_supported:
            priority_text += f"Gewichtung nicht verfügbar: lokale TOC-Version ab {minimum_version(model.comparison.addon)} nicht belegt."
        else:
            priority_text += "Gewichtung nur bei vollständigem persönlichem Bestand mit belegter Priorität."
        self.priority_hint.setText(priority_text)
        ready = bool(row and ((mode == PERSONAL and row.personal)
                              or (mode == STANDARD and row.standard)
                              or (mode == WEIGHTED and supported)))
        self.sample_button.setEnabled(ready)
        self.batch_button.setEnabled(ready and self.variant.currentData() is None)

    def run_samples(self, count):
        if self.panel.section != "simulator" or not self.sample_button.isEnabled() or count not in (1, 10):
            return
        model, row = self.model, self.selected_row()
        mode = self.mode.currentData()
        variant = self.variant.currentData()
        if count == 10 and variant is not None:
            return
        target, pet, priority = self.target_name.text(), self.pet_name.text(), self.priority.value()
        # Detect a changed selected source/character file before generating
        # any output, without substituting a different identity.
        try:
            freshest = inspect_simulator(model.comparison.character, model.comparison.addon,
                                         model.comparison.locale, model.comparison.snapshot)
        except (OSError, ValueError):
            freshest = None
        if freshest != model:
            self.panel.reload()
            self.notice.setText("Lokaler Bestand geändert. Bitte gewünschten Pool erneut auswählen.")
            return
        self.clear_output()
        results = []
        totals = {PERSONAL: 0, STANDARD: 0, "none": 0}
        try:
            for i in range(count):
                sample = simulate(model, row, mode, target=target, pet=pet, priority=priority,
                                  variant_index=variant)
                if sample.variant is not None:
                    totals[sample.variant.source] += 1
                    result = format_output(model.comparison.character.name, sample.variant)
                    source = f"{SOURCE_LABELS[sample.variant.source]} · Variante {sample.variant.index + 1}"
                    if mode == WEIGHTED:
                        source += f" · bevorzugt {SOURCE_LABELS[sample.preferred]}"
                        if sample.roll is not None:
                            source += f" · Testwurf {sample.roll}/100"
                        if sample.fallback:
                            source += " · Rückfall"
                    results.append(f"{i + 1}. {source}\n{result}")
                else:
                    totals["none"] += 1
                    results.append(f"{i + 1}. Keine Testausgabe · {sample.explanation}")
        except CharacterDataError as exc:
            self.notice.setText(str(exc))
            return
        self.output.setPlainText("\n\n".join(results))
        self.notice.setText(f"Test: {totals[PERSONAL]} persönlich, {totals[STANDARD]} Standard, "
                            f"{totals['none']} ohne Ausgabe. Keine Aussage über die Ingame-Ausgabequote.")
