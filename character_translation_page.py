"""DE/EN/FR personal-language inventory and explicit translation preparation."""
from collections import Counter

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit,
    QPushButton, QSplitter, QTableWidgetItem, QVBoxLayout, QWidget,
)

from workspace_layout import WorkspaceTable, fit_workspace_columns
from character_overview import plain_label
from character_pool_kinds import pool_kind
from character_text_presentation import AREA_LABELS, CONTEXT_LABELS, LANGUAGE_LABELS, readable_key
from character_texts import ADDONS, LOCALES
from character_translation_overview import ELIGIBLE, STATUS_LABELS, inspect_translations
from character_workshop import inspect_workshop


class TranslationPage(QWidget):
    """Only local inspection here. All provider and write actions remain in CollectionDialog."""

    def __init__(self, panel):
        super().__init__(panel)
        self.panel = panel
        self.overview = None
        self.state = inspect_workshop(None, "", None)
        self.rows = ()
        self.visible = []
        self.error = ""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        heading = plain_label("Übersetzungen")
        font = heading.font()
        font.setBold(True)
        font.setPointSizeF(max(13, font.pointSizeF() * 1.35))
        heading.setFont(font)
        layout.addWidget(heading)
        self.target_hint = plain_label()
        layout.addWidget(self.target_hint)
        layout.addWidget(plain_label(
            "Persönliche Textpools in Deutsch, Englisch und Französisch vergleichen. "
            "Vorhandene Zieltexte werden nicht ersetzt; gleiche Zeilennummern sind keine bestätigte Zuordnung."))
        direction = QHBoxLayout()
        self.source = QComboBox()
        self.destination = QComboBox()
        for title, combo in (("Quellsprache:", self.source), ("Zielsprache:", self.destination)):
            direction.addWidget(QLabel(title))
            combo.setAccessibleName(title.rstrip(":"))
            for code in LOCALES:
                combo.addItem(LANGUAGE_LABELS[code], code)
            direction.addWidget(combo)
        self.destination.setCurrentIndex(self.destination.findData("enUS"))
        direction.addStretch(1)
        layout.addLayout(direction)
        filters = QHBoxLayout()
        self.status_filter = QComboBox()
        self.status_filter.setAccessibleName("Übersetzungsstatus filtern")
        self.status_filter.addItem("Alle Status", "")
        for code, label in STATUS_LABELS.items():
            self.status_filter.addItem(label, code)
        filters.addWidget(self.status_filter)
        self.search = QLineEdit()
        self.search.setAccessibleName("Textpool suchen")
        self.search.setPlaceholderText("RP-Schlüssel, Kontext oder Text suchen")
        filters.addWidget(self.search, 1)
        layout.addLayout(filters)
        self.summary = plain_label()
        layout.addWidget(self.summary)
        self.table = WorkspaceTable(0, 7)
        self.table.setHorizontalHeaderLabels(("RP-Schlüssel", "Bereich", "Kontext", "DE", "EN", "FR", "Zielstatus"))
        self.table.setAccessibleName("Persönliche Sprachpools")
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table, 3)

        self.selection = plain_label("Textpool für Vorschau auswählen.")
        layout.addWidget(self.selection)
        previews = QSplitter(Qt.Horizontal)
        self.preview_labels, self.previews = [], []
        for _ in range(2):
            box = QWidget()
            content = QVBoxLayout(box)
            content.setContentsMargins(0, 0, 0, 0)
            label = plain_label()
            edit = QPlainTextEdit()
            edit.setReadOnly(True)
            edit.setMinimumHeight(75)
            self.preview_labels.append(label)
            self.previews.append(edit)
            content.addWidget(label)
            content.addWidget(edit)
            previews.addWidget(box)
        previews.setChildrenCollapsible(False)
        layout.addWidget(previews, 2)

        self.checkpoint_hint = plain_label()
        self.notice = plain_label()
        layout.addWidget(self.checkpoint_hint)
        layout.addWidget(self.notice)
        actions = QHBoxLayout()
        self.prepare_button = QPushButton("Fehlende Übersetzungen vorbereiten…")
        self.prepare_button.clicked.connect(self.prepare)
        self.checkpoint_button = QPushButton("Arbeitsstand prüfen…")
        self.checkpoint_button.clicked.connect(self.open_checkpoint)
        actions.addWidget(self.prepare_button)
        actions.addWidget(self.checkpoint_button)
        actions.addStretch(1)
        layout.insertLayout(layout.indexOf(self.table), actions)
        self.source.currentIndexChanged.connect(self.rebuild_rows)
        self.destination.currentIndexChanged.connect(self.rebuild_rows)
        self.status_filter.currentIndexChanged.connect(self.refresh_table)
        self.search.textChanged.connect(self.refresh_table)
        self.table.itemSelectionChanged.connect(self.show_pool)
        self.rebuild_rows()

    def refresh(self):
        index = self.panel.character.currentIndex()
        character = self.panel.characters[index] if 0 <= index < len(self.panel.characters) else None
        addon = self.panel.addon.currentText()
        self.state = inspect_workshop(character, addon, self.panel.inventory)
        self.overview = None
        self.error = ""
        self.notice.clear()
        if character is None:
            self.target_hint.setText("Wähle zuerst einen Charakter und danach ein RP-AddOn.")
        else:
            self.target_hint.setText(f"{character.name} – {character.realm} ({character.account}) · "
                                     + (addon if addon in ADDONS else "AddOn auswählen"))
        if self.state.inventory_readable:
            try:
                self.overview = inspect_translations(character, addon, self.panel.snapshot)
            except (OSError, ValueError) as exc:
                self.error = f"Persönlicher Sprachbestand nicht vollständig prüfbar: {exc}"
        elif character is not None and addon in ADDONS:
            self.error = "Persönliche Textdatei nicht sicher auswertbar. Bitte neu einlesen."
        self.rebuild_rows()

    def direction(self):
        return self.source.currentData(), self.destination.currentData()

    def rebuild_rows(self, *_):
        self.notice.clear()
        source, target = self.direction()
        self.rows = ()
        if self.overview is not None and source != target:
            self.rows = self.overview.rows(source, target)
        self.refresh_table()

    def refresh_table(self, *_):
        self.table.clearSelection()
        self.table.setRowCount(0)
        self.visible = []
        status = self.status_filter.currentData()
        needle = self.search.text().strip().casefold()
        for row in self.rows:
            if status and row.status != status:
                continue
            area = AREA_LABELS[pool_kind(self.state.addon, row.key)]
            if needle and not any(needle in value.casefold() for value in (
                    row.key, readable_key(row.key), row.context, CONTEXT_LABELS[row.context], area,
                    STATUS_LABELS[row.status], *(text for p in row.pools if p for text in p.entries))):
                continue
            self.visible.append(row)
        self.table.setRowCount(len(self.visible))
        for index, row in enumerate(self.visible):
            area = AREA_LABELS[pool_kind(self.state.addon, row.key)]
            values = (readable_key(row.key), area, CONTEXT_LABELS[row.context],
                      *(str(len(p.entries)) if p else "–" for p in row.pools), STATUS_LABELS[row.status])
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                if col == 0:
                    item.setData(Qt.UserRole, row.key)
                    item.setToolTip(row.key)
                elif col in (3, 4, 5):
                    item.setTextAlignment(Qt.AlignCenter)
                    item.setToolTip("Anzahl persönlicher Varianten; – = kein persönlicher Pool mit Texten")
                self.table.setItem(index, col, item)
        fit_workspace_columns(self.table)
        self.table.updateGeometry()
        source, target = self.direction()
        counts = Counter(row.status for row in self.rows)
        if self.error:
            message = self.error
        elif source == target:
            message = "Bitte unterschiedliche Quell- und Zielsprachen auswählen."
        elif self.overview is None:
            message = "Noch kein Sprachbestand ausgewählt."
        elif not self.overview.collection.pools:
            message = "Keine lokalisierten persönlichen Quelltexte vorhanden. Standard- und Alttexte werden nicht übersetzt."
        else:
            message = (f"{len(self.visible)} von {len(self.rows)} persönlichen Pool-Identitäten · "
                       f"{counts[ELIGIBLE]} fehlende, übersetzbare Zielpools in dieser Richtung. "
                       "DE/EN/FR = Anzahl persönlicher Varianten; – = kein Pool mit Texten.")
        warnings = self.overview.catalog.warnings if self.overview is not None else ()
        if warnings:
            message += f" {len(warnings)} lokale Quellenhinweise (Tooltip)."
        self.summary.setText(message)
        self.summary.setToolTip("\n".join(warnings))
        self.show_pool()
        self.update_actions()

    def show_pool(self):
        index = self.table.currentRow()
        row = self.visible[index] if self.table.selectedItems() and 0 <= index < len(self.visible) else None
        source, target = self.direction()
        self.selection.setText(f"{row.key} · {row.context} · {STATUS_LABELS[row.status]}"
                               if row else "Textpool für Vorschau auswählen.")
        for locale, label, edit, name in zip((source, target), self.preview_labels, self.previews,
                                            ("Quelle", "Ziel")):
            title = f"{name}: {LANGUAGE_LABELS[locale]}"
            label.setText(title)
            edit.setAccessibleName(title)
            pool = row.pool(locale) if row is not None else None
            edit.setPlainText("\n".join(pool.entries) if pool else "")
            edit.setPlaceholderText("Kein persönlicher Pool mit Texten" if row else "Textpool auswählen")

    def update_actions(self):
        if self.state.checkpoint in ("present", "unclear"):
            self.checkpoint_hint.setText("Lokaler Arbeitsstand vorhanden oder unklar. "
                                         "Zuerst in der Sammlungswerkstatt prüfen; kein neuer Übersetzungslauf.")
        elif self.state.profile == "unclear":
            self.checkpoint_hint.setText("Charakterprofil nicht sicher lesbar. Bitte zuerst unter Meine Charaktere prüfen.")
        else:
            self.checkpoint_hint.setText("Ein Profil ist für Übersetzungen optional. "
                                         "Die Listenfilter dienen der Ansicht. Poolauswahl, Anfrage- und "
                                         "Kostenfreigabe erfolgen im Sammlungsdialog.")
        can_open = self.overview is not None and self.state.profile != "unclear"
        # Filters here inspect the inventory, not the outgoing request. The
        # collection dialog will show the direction and start with no approvals.
        self.prepare_button.setEnabled(bool(can_open and self.state.checkpoint == "absent"
                                            and any(r.status == ELIGIBLE for r in self.rows)))
        self.checkpoint_button.setVisible(self.state.checkpoint in ("present", "unclear"))
        self.checkpoint_button.setEnabled(can_open)

    def prepare(self):
        if self.panel.section != "translations" or not self.prepare_button.isEnabled():
            return
        before = self.overview
        direction = self.direction()
        self.panel.load_inventory()
        if self.overview != before or self.direction() != direction or not self.prepare_button.isEnabled():
            self.notice.setText("Lokaler Bestand oder Arbeitsstand geändert. Bitte erneut prüfen.")
            return
        source, target = direction
        self.panel.open_collection_workshop(initial_mode="translate", initial_locale=target,
                                            initial_source_locale=source)

    def open_checkpoint(self):
        if self.panel.section != "translations" or self.state.checkpoint not in ("present", "unclear"):
            return
        before = self.overview
        self.panel.load_inventory()
        if (self.overview != before or self.overview is None
                or self.state.checkpoint not in ("present", "unclear")
                or not self.checkpoint_button.isEnabled()):
            self.notice.setText("Lokaler Bestand oder Arbeitsstand geändert. Bitte erneut prüfen.")
            return
        self.panel.open_collection_workshop()
