"""Character-specific personal RP inventory and reviewed localized edits."""
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout,
    QFileDialog, QInputDialog, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget, QStackedWidget, QCheckBox, QMenu, QSplitter,
)

from workspace_layout import ActivePageStack, WorkspaceTable, fit_workspace_columns

from character_texts import (
    ADDONS, LOCALES, LEGACY, CharacterDataError, discover_characters,
    read_personal_bytes, inventory_from_bytes,
)
from character_addon_scope import discover_addon_scope
from character_text_presentation import LANGUAGE_LABELS, AREA_LABELS, CONTEXT_LABELS, readable_key, matches_pool
from character_text_edit import prepare_edit, apply_edit, suggest_keys, KEY_PATTERN, RESERVED
from character_pool_kinds import ORDINARY, KIND_LABELS, available_kinds, pool_kind
from character_profiles import ProfileError
from character_profiles_dialog import CharacterProfileDialog
from character_generation import GenerationError
from character_comparison_dialog import ComparisonDialog
from character_inventory_dialog import CharacterInventoryDialog
from character_package_dialog import CharacterPackageDialog
from character_quality_dialog import CharacterQualityDialog
from character_generation_dialog import GenerationDialog
from character_revision_dialog import RevisionDialog
from character_collection_dialog import CollectionDialog
from character_text_edit_dialog import PoolEditDialog, PoolReviewDialog
from character_text_priority import (
    apply_priority, minimum_version, prepare_priority, read_priority, runtime_supported,
)
from character_text_transfer import (
    apply_transfer, export_bundle, list_backups, prepare_import, prepare_restore,
    read_bundle, write_bundle,
)


class _CharacterTexts:
    """Shared UI and reviewed write paths for the dialog and main-window page."""
    def setup_character_texts(self, client_root: Path, *, with_overview=False, section="texts", user_mode=False):
        self.client_root = Path(client_root)
        self.characters = ()
        self.inventory = None
        self.snapshot = None
        self.visible_pools = []
        self.overview = None
        self.workshop = None
        self.translation_page = None
        self.simulator_page = None
        self.backup_page = None
        self.user_mode = bool(user_mode and with_overview)
        self._addon_scope_initialized = False
        self.addon_scope = None
        self.section = section if with_overview else "texts"
        root_layout = QVBoxLayout(self)
        layout = root_layout
        self.intro = QLabel("Persönliche RP-Texte für den ausgewählten Charakter. "
                       "Vor dem Speichern alle WoW-Clients vollständig beenden. "
                       "Sprachunabhängiger Altbestand bleibt schreibgeschützt.")
        self.intro.setWordWrap(True)
        location = QLabel(str(self.client_root))
        location.setTextFormat(Qt.PlainText)
        location.setWordWrap(True)
        layout.addWidget(location)
        controls = QHBoxLayout()
        controls.addWidget(QLabel("Charakter:"))
        self.character = QComboBox()
        self.character.setAccessibleName("Charakter auswählen")
        self.character.setPlaceholderText("Charakter auswählen")
        self.character.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.character.setMinimumContentsLength(22)
        controls.addWidget(self.character, 2)
        self.reload_button = QPushButton("Neu einlesen")
        controls.addWidget(self.reload_button)
        layout.addLayout(controls)
        self.sections = ActivePageStack() if with_overview else QStackedWidget()
        self.texts_page = QWidget()
        self.sections.addWidget(self.texts_page)
        root_layout.addWidget(self.sections, 1)
        layout = QVBoxLayout(self.texts_page)
        layout.setContentsMargins(0, 0, 0, 0)
        self.text_heading = QLabel("Meine RP-Texte")
        font = self.text_heading.font()
        font.setBold(True)
        font.setPointSizeF(max(13, font.pointSizeF() * 1.35))
        self.text_heading.setFont(font)
        layout.addWidget(self.text_heading)
        layout.addWidget(self.intro)
        # One shared AddOn selector for personal text tasks.
        self.scope = QWidget()
        scope_layout = QVBoxLayout(self.scope)
        scope_layout.setContentsMargins(0, 0, 0, 0)
        controls = QHBoxLayout()
        self.lore_profile_button = QPushButton("Charakterprofil…")
        self.lore_profile_button.setEnabled(False)
        self.lore_profile_button.setToolTip("Lore und Sprachstil für diesen Charakter, unabhängig vom AddOn.")
        self.lore_profile_button.clicked.connect(self.open_lore_profile)
        controls.addWidget(self.lore_profile_button)
        self.character_inventory_button = QPushButton("Textinventur…")
        self.character_inventory_button.setEnabled(False)
        self.character_inventory_button.setToolTip("Alle lokal belegten AddOn-Pools dieses Charakters und fehlende persönliche Varianten.")
        self.character_inventory_button.clicked.connect(self.open_character_inventory)
        controls.addWidget(self.character_inventory_button)
        controls.addWidget(QLabel("AddOn:"))
        self.addon = QComboBox()
        self.addon.setAccessibleName("RP-AddOn auswählen")
        self.addon.setPlaceholderText("AddOn auswählen")
        self.addon.addItems(ADDONS)
        self.addon.setCurrentIndex(0)
        controls.addWidget(self.addon, 1)
        self.show_all_addons = QCheckBox("Alle unterstützten AddOns anzeigen")
        self.show_all_addons.setToolTip("Auch AddOns ohne lokal belegten Ordner oder Charakterdatei anzeigen. "
                                       "Der tatsächliche Ladezustand im Spiel ist nicht bekannt.")
        if with_overview:
            scope_layout.addLayout(controls)
            scope_layout.addWidget(self.show_all_addons)
        else:
            controls.addWidget(self.show_all_addons)
            scope_layout.addLayout(controls)
        self.addon_hint = QLabel()
        self.addon_hint.setTextFormat(Qt.PlainText)
        self.addon_hint.setWordWrap(True)
        scope_layout.addWidget(self.addon_hint)
        root_layout.insertWidget(2, self.scope)
        priority_row = QHBoxLayout()
        self.priority_label = QLabel("Persönliche Textpriorität: –")
        self.priority_label.setWordWrap(True)
        priority_row.addWidget(self.priority_label, 1)
        self.priority_button = QPushButton("Priorität ändern…")
        self.priority_button.setToolTip("0 % = nur Standard, 100 % = persönliche Texte bevorzugen; "
                                       "dazwischen gewichtete Auswahl mit Rückfall. Keine allgemeine Ausgabechance.")
        self.priority_button.setEnabled(False)
        self.priority_button.clicked.connect(self.edit_priority)
        priority_row.addWidget(self.priority_button)
        self.generate_button = QPushButton("KI-Textentwurf…")
        self.generate_button.setEnabled(False)
        self.generate_button.clicked.connect(self.open_generator)
        priority_row.addWidget(self.generate_button)
        self.collection_button = QPushButton("KI-Sammlung…")
        self.collection_button.setEnabled(False)
        self.collection_button.clicked.connect(self.open_collection_workshop)
        priority_row.addWidget(self.collection_button)
        self.ai_settings_button = QPushButton("KI-Einstellungen…")
        self.ai_settings_button.clicked.connect(self.open_ai_settings)
        priority_row.addWidget(self.ai_settings_button)
        layout.addLayout(priority_row)
        filters = QHBoxLayout()
        filters.addWidget(QLabel("Sprache:"))
        self.locale = QComboBox()
        self.locale.addItem("Alle", "")
        for locale in (*LOCALES, LEGACY):
            self.locale.addItem(locale, locale)
        filters.addWidget(self.locale)
        filters.addWidget(QLabel("Bereich:"))
        self.kind = QComboBox()
        filters.addWidget(self.kind)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Textschlüssel oder RP-Text suchen")
        if with_overview:
            filters.addStretch(1)
            layout.addLayout(filters)
            layout.addWidget(self.search)
        else:
            filters.addWidget(self.search, 1)
            layout.addLayout(filters)
        self.table = (WorkspaceTable if with_overview else QTableWidget)(0, 5)
        self.table.setHorizontalHeaderLabels(("Sprache", "Bereich", "Schlüssel", "Kontext", "Texte"))
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.pool_summary = QLabel()
        self.pool_summary.setTextFormat(Qt.PlainText)
        self.pool_summary.setWordWrap(True)
        layout.addWidget(self.pool_summary)
        self.pool_splitter = QSplitter(Qt.Vertical)
        self.pool_splitter.setChildrenCollapsible(False)
        self.pool_splitter.addWidget(self.table)
        preview_box = QWidget()
        preview_layout = QVBoxLayout(preview_box)
        preview_layout.setContentsMargins(0, 0, 0, 0)
        self.selection_hint = QLabel("Textpool auswählen.")
        self.selection_hint.setTextFormat(Qt.PlainText)
        self.selection_hint.setWordWrap(True)
        self.selection_hint.setTextInteractionFlags(Qt.TextSelectableByMouse)
        preview_layout.addWidget(self.selection_hint)
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setPlaceholderText("Textpool auswählen")
        preview_layout.addWidget(self.preview, 1)
        self.character_preview = QLabel()
        self.character_preview.setTextFormat(Qt.PlainText)
        self.character_preview.setWordWrap(True)
        self.character_preview.setToolTip("Vereinfachte Vorschau der ersten Variante; Platzhalter bleiben erhalten. Keine Simulation der AddOn-Laufzeit.")
        preview_layout.addWidget(self.character_preview)
        self.pool_splitter.addWidget(preview_box)
        self.pool_splitter.setStretchFactor(0, 3)
        self.pool_splitter.setStretchFactor(1, 2)
        if not with_overview:
            layout.addWidget(self.pool_splitter, 1)
        actions = QHBoxLayout()
        self.add_button = QPushButton("Textpool anlegen…")
        self.edit_button = QPushButton("Textpool bearbeiten…")
        self.delete_button = QPushButton("Textpool löschen…")
        self.revision_button = QPushButton("KI-Überarbeitung…")
        self.revision_button.setToolTip("Vorhandene Zeilen dieses persönlichen Pools gezielt überarbeiten.")
        self.comparison_button = QPushButton("Standardtexte vergleichen…")
        self.comparison_button.setEnabled(False)
        self.comparison_button.setToolTip("Installierte Standardtexte und persönliche Varianten vergleichen; auch leere persönliche Pools.")
        self.comparison_button.clicked.connect(self.open_comparison)
        for button in (self.add_button, self.edit_button, self.revision_button, self.delete_button):
            button.setEnabled(False)
            actions.addWidget(button)
        if with_overview:
            actions.addStretch(1)
            layout.addLayout(actions)
            actions = QHBoxLayout()
        actions.addWidget(self.comparison_button)
        self.more_button = QPushButton("Weitere Werkzeuge")
        self.more_menu = QMenu(self.more_button)
        self.more_button.setMenu(self.more_menu)
        actions.addWidget(self.more_button)
        actions.addStretch(1)
        self.add_button.clicked.connect(self.create_pool)
        self.edit_button.clicked.connect(self.edit_pool)
        self.delete_button.clicked.connect(self.delete_pool)
        self.revision_button.clicked.connect(self.open_revision)
        layout.addLayout(actions)
        if with_overview:
            layout.addWidget(self.pool_splitter, 1)
        transfer = QHBoxLayout()
        self.export_button = QPushButton("Sammlung exportieren…")
        self.import_button = QPushButton("Sammlung importieren…")
        self.restore_button = QPushButton("Sicherung wiederherstellen…")
        for button in (self.export_button, self.import_button, self.restore_button):
            button.setEnabled(False)
            transfer.addWidget(button)
        self.package_button = QPushButton("Charakterpaket…")
        self.package_button.setEnabled(False)
        self.package_button.setToolTip("Profil, Bezugspersonen und persönliche Texte aller unterstützten AddOns als Paket.")
        self.package_button.clicked.connect(lambda: self.open_package())
        transfer.addWidget(self.package_button)
        self.quality_button = QPushButton("Textqualität…")
        self.quality_button.setEnabled(False)
        self.quality_button.setToolTip("Persönliche Texte dieses AddOns in allen Sprachen lokal oder optional per KI prüfen.")
        self.quality_button.clicked.connect(self.open_quality)
        transfer.addWidget(self.quality_button)
        transfer.addStretch(1)
        self.export_button.clicked.connect(self.export_collection)
        self.import_button.clicked.connect(self.import_collection)
        self.restore_button.clicked.connect(lambda: self.restore_collection())
        layout.addLayout(transfer)
        # Reuse the exact existing buttons/handlers; expert keeps direct actions.
        self._secondary_buttons = (
            self.lore_profile_button, self.generate_button, self.collection_button,
            self.revision_button, self.ai_settings_button, self.quality_button,
            self.export_button, self.import_button, self.restore_button, self.package_button,
        )
        self._secondary_actions = []
        for button in self._secondary_buttons:
            action = self.more_menu.addAction(button.text())
            action.triggered.connect(lambda _checked=False, target=button: target.click())
            self._secondary_actions.append((action, button))
        self.more_menu.aboutToShow.connect(self._sync_more_menu)
        self.status = QLabel()
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.character.currentIndexChanged.connect(self.load_inventory)
        self.addon.currentIndexChanged.connect(self.load_inventory)
        self.locale.currentIndexChanged.connect(self.refresh_table)
        self.kind.currentIndexChanged.connect(self.refresh_table)
        self.search.textChanged.connect(self.refresh_table)
        self.table.itemSelectionChanged.connect(self.show_pool)
        self.table.cellDoubleClicked.connect(self._open_selected_on_double_click)
        self.show_all_addons.toggled.connect(self.load_inventory)
        self.reload_button.clicked.connect(self.reload)
        if with_overview:
            from character_overview import CharacterOverview
            self.overview = CharacterOverview(self)
            self.sections.addWidget(self.overview)
            from character_workshop_page import AIWorkshopPage
            self.workshop = AIWorkshopPage(self)
            self.sections.addWidget(self.workshop)
            from character_translation_page import TranslationPage
            self.translation_page = TranslationPage(self)
            self.sections.addWidget(self.translation_page)
            from character_simulator_page import SimulatorPage
            self.simulator_page = SimulatorPage(self)
            self.sections.addWidget(self.simulator_page)
            from character_backup_page import BackupPage
            self.backup_page = BackupPage(self)
            self.sections.addWidget(self.backup_page)
        self.set_user_mode(self.user_mode, refresh=False)
        self.set_section(self.section, refresh=False)
        self.reload()

    def _sync_more_menu(self):
        for action, button in self._secondary_actions:
            action.setEnabled(button.isEnabled())

    def _open_selected_on_double_click(self, *_):
        if self.user_mode and self.edit_button.isEnabled():
            self.edit_pool()

    def set_user_mode(self, user_mode, *, refresh=True):
        self.user_mode = bool(user_mode)
        self.text_heading.setVisible(self.user_mode)
        self.show_all_addons.setVisible(self.user_mode)
        self.addon_hint.setVisible(self.user_mode)
        self.pool_summary.setVisible(self.user_mode)
        self.selection_hint.setVisible(self.user_mode)
        self.more_button.setVisible(self.user_mode)
        for button in self._secondary_buttons:
            button.setVisible(not self.user_mode)
        for button, short, long in (
            (self.add_button, "Anlegen…", "Textpool anlegen…"),
            (self.edit_button, "Bearbeiten…", "Textpool bearbeiten…"),
            (self.delete_button, "Löschen…", "Textpool löschen…"),
        ):
            button.setText(short if self.user_mode else long)
        self.character_inventory_button.setText("Alle Textpools…" if self.user_mode else "Textinventur…")
        self.search.setPlaceholderText("RP-Schlüssel, Text oder Bereich suchen" if self.user_mode
                                       else "Textschlüssel oder RP-Text suchen")
        for index in range(1, self.locale.count()):
            value = self.locale.itemData(index)
            self.locale.setItemText(index, LANGUAGE_LABELS.get(value, value) if self.user_mode else value)
        for index in range(1, self.kind.count()):
            value = self.kind.itemData(index)
            self.kind.setItemText(index, AREA_LABELS[value] if self.user_mode else KIND_LABELS[value])
        self.table.setHorizontalHeaderLabels(("Sprache", "Bereich", "RP-Schlüssel", "Kontext", "Texte")
                                             if self.user_mode else
                                             ("Sprache", "Bereich", "Schlüssel", "Kontext", "Texte"))
        if refresh:
            self.load_inventory()

    def _refresh_addon_choices(self, character):
        previous = self.addon.currentText()
        initialized = self._addon_scope_initialized
        self.addon_scope = None
        warning = ""
        if self.user_mode:
            if character is not None:
                try:
                    self.addon_scope = discover_addon_scope(character)
                except (OSError, CharacterDataError) as exc:
                    warning = f"Lokale AddOns nicht sicher prüfbar: {exc}"
                else:
                    if not self.addon_scope.folder_checked:
                        warning = "AddOns-Ordner fehlt oder ist nicht lokal lesbar."
            entries = (self.addon_scope.choices(show_all=self.show_all_addons.isChecked())
                       if self.addon_scope else
                       ADDONS if character is not None and self.show_all_addons.isChecked() else ())
        else:
            entries = ADDONS

        labels = {entry.addon: entry.description for entry in self.addon_scope.entries} if self.addon_scope else {}
        self.addon.blockSignals(True)
        try:
            if tuple(self.addon.itemText(i) for i in range(self.addon.count())) != tuple(entries):
                self.addon.clear()
                self.addon.addItems(entries)
            for i, addon in enumerate(entries):
                self.addon.setItemData(i, labels.get(addon, ""), Qt.ToolTipRole)
            if previous in entries:
                self.addon.setCurrentIndex(entries.index(previous))
            elif entries and (not self.user_mode or not initialized):
                self.addon.setCurrentIndex(0)
            else:
                self.addon.setCurrentIndex(-1)
        finally:
            self.addon.blockSignals(False)
        self._addon_scope_initialized = character is not None
        self.show_all_addons.setEnabled(character is not None)
        self.addon.setEnabled(bool(entries))
        if self.user_mode:
            count = len(self.addon_scope.choices()) if self.addon_scope else 0
            status = (f"{count} lokal belegte/unklare AddOns · kein Live-Ladestatus."
                      if character is not None else "Zuerst einen Charakter auswählen.")
            description = labels.get(self.addon.currentText(), "")
            self.addon_hint.setText(" ".join(part for part in (status, warning, description) if part))

    def set_section(self, section, *, refresh=True):
        pages = {"characters": self.overview, "texts": self.texts_page, "ai": self.workshop,
                 "translations": self.translation_page, "simulator": self.simulator_page,
                 "backup": self.backup_page}
        self.section = section if pages.get(section) is not None else "texts"
        self.scope.setVisible(self.section != "characters")
        self.character_inventory_button.setVisible(self.section == "texts")
        self.sections.setCurrentWidget(pages[self.section])
        if refresh:
            self.load_inventory()

    def reload(self):
        index = self.character.currentIndex()
        previous = self.characters[index] if 0 <= index < len(self.characters) else None
        self.character.blockSignals(True)
        self.character.clear()
        try:
            self.characters = discover_characters(self.client_root)
            for character in self.characters:
                self.character.addItem(f"{character.name} – {character.realm} ({character.account})")
            if previous in self.characters:
                self.character.setCurrentIndex(self.characters.index(previous))
            elif self.section == "characters" or self.user_mode:
                # User tasks require an explicit character and never substitute a disappeared one.
                self.character.setCurrentIndex(-1)
            elif self.characters and previous is None:
                self.character.setCurrentIndex(0)
        except (OSError, CharacterDataError) as exc:
            self.characters = ()
            self.lore_profile_button.setEnabled(False)
            self.character_inventory_button.setEnabled(False)
            self.package_button.setEnabled(False)
            self.quality_button.setEnabled(False)
            self.generate_button.setEnabled(False)
            self.collection_button.setEnabled(False)
            self.inventory = None
            self.snapshot = None
            if self.section != "characters":
                self._refresh_addon_choices(None)
            self.refresh_priority()
            self.refresh_table()
            self.status.setText(f"Charaktersuche fehlgeschlagen: {exc}")
            if self.section == "characters":
                self.overview.refresh(discovery_error=f"Charaktersuche fehlgeschlagen: {exc}")
            self._refresh_task_page()
            return
        finally:
            self.character.blockSignals(False)
        self.load_inventory()

    def _refresh_task_page(self):
        if self.section == "ai" and self.workshop is not None:
            self.workshop.refresh()
        elif self.section == "translations" and self.translation_page is not None:
            self.translation_page.refresh()
        elif self.section == "simulator" and self.simulator_page is not None:
            self.simulator_page.refresh()
        elif self.section == "backup" and self.backup_page is not None:
            self.backup_page.refresh()

    def load_inventory(self, *_):
        if self.section == "characters":
            # The profile/contact page is independent of SavedVariables.
            self.inventory = None
            self.snapshot = None
            self.refresh_priority()
            self.refresh_table()
            self.overview.refresh()
            return
        index = self.character.currentIndex()
        character = self.characters[index] if 0 <= index < len(self.characters) else None
        self._refresh_addon_choices(character)
        addon = self.addon.currentText()
        # Preserve a valid filter on character changes; reset on unsupported add-ons.
        previous = self.kind.currentData()
        self.kind.blockSignals(True)
        self.kind.clear()
        self.kind.addItem("Alle", "")
        for kind in available_kinds(addon):
            self.kind.addItem(AREA_LABELS[kind] if self.user_mode else KIND_LABELS[kind], kind)
        index = self.kind.findData(previous)
        self.kind.setCurrentIndex(max(0, index))
        self.kind.blockSignals(False)
        self.inventory = None
        self.snapshot = None
        self.refresh_priority()
        self.lore_profile_button.setEnabled(character is not None)
        self.character_inventory_button.setEnabled(character is not None)
        self.package_button.setEnabled(character is not None)
        self.quality_button.setEnabled(character is not None and addon in ADDONS)
        self.generate_button.setEnabled(character is not None and addon in ADDONS)
        self.collection_button.setEnabled(False)
        if character is None or addon not in ADDONS:
            self.refresh_table()
            self.status.setText(
                ("Bitte einen Charakter auswählen." if self.characters else
                 "Keine Charakterordner mit SavedVariables in diesem Client gefunden.")
                if character is None else "Bitte ein RP-AddOn auswählen. Weitere unterstützte AddOns können eingeblendet werden.")
            self._refresh_task_page()
            return
        try:
            raw = read_personal_bytes(character, addon)
            self.inventory = inventory_from_bytes(raw, addon)
            self.snapshot = raw
        except (OSError, CharacterDataError) as exc:
            self.refresh_table()
            self.status.setText(f"Datei nicht ausgewertet: {exc}")
            self._refresh_task_page()
            return
        self.collection_button.setEnabled(True)
        self.refresh_priority()
        self.refresh_table()
        self._refresh_task_page()

    def refresh_priority(self):
        self.priority_button.setEnabled(False)
        self.priority_label.setText("Persönliche Textpriorität: –")
        if self.snapshot is None:
            return
        addon = self.addon.currentText()
        try:
            priority = read_priority(self.snapshot, addon)
        except CharacterDataError:
            return
        suffix = {"valid": "", "default": " (Standard)", "invalid": " (ungültiger Wert; Runtime nutzt 100 %)"}[priority.state]
        supported = runtime_supported(self.client_root, addon)
        if not supported:
            suffix += f" · benötigt {addon} {minimum_version(addon)} oder neuer"
        self.priority_label.setText(f"Persönliche Textpriorität: {priority.value} %{suffix}")
        if self.user_mode:
            self.priority_label.setText(self.priority_label.text() +
                                        " · 0 % Standard / 100 % persönliche Texte bevorzugen")
        self.priority_button.setEnabled(supported)

    def edit_priority(self):
        character = self.selected_character()
        if character is None or not self.priority_button.isEnabled():
            return
        addon = self.addon.currentText()
        try:
            priority = read_priority(self.snapshot, addon)
            value, ok = QInputDialog.getInt(
                self, "Persönliche Textpriorität",
                "0 = nur Standard, 100 = persönliche Texte bevorzugen;\n"
                "dazwischen gewichtete Auswahl mit Rückfall.\n"
                "Die allgemeine Text-/Ambient-/MusicRP-Chance bleibt unabhängig.",
                priority.value, 0, 100, 1)
            if not ok:
                return
            plan = prepare_priority(character, addon, self.snapshot, value)
            if not plan.changed:
                QMessageBox.information(self, "Persönliche RP-Texte", "Keine Änderung.")
                return
            review = PoolReviewDialog(plan, self)
            if not review.exec():
                return
            backup = apply_priority(plan, confirmed_closed=review.closed.isChecked())
        except (OSError, CharacterDataError) as exc:
            QMessageBox.warning(self, "Persönliche RP-Texte", str(exc))
            return
        self.load_inventory()
        QMessageBox.information(self, "Persönliche RP-Texte", f"Priorität gespeichert. Sicherung: {backup}")

    def refresh_table(self, *_):
        self.preview.clear()
        self.character_preview.clear()
        self.table.clearSelection()
        self.table.setRowCount(0)
        self.visible_pools = []
        self.pool_summary.clear()
        self.selection_hint.setText("Wähle einen Textpool zum Ansehen oder Bearbeiten.")
        available = self.snapshot is not None and self.inventory is not None
        self.add_button.setEnabled(available)
        self.comparison_button.setEnabled(self.inventory is not None and 0 <= self.character.currentIndex() < len(self.characters))
        self.export_button.setEnabled(available)
        self.import_button.setEnabled(available)
        self.restore_button.setEnabled(available)
        self.edit_button.setEnabled(False)
        self.delete_button.setEnabled(False)
        self.revision_button.setEnabled(False)
        if self.inventory is None:
            return
        if not self.inventory.present:
            self.status.setText("Keine persönliche SavedVariables-Datei dieses AddOns vorhanden."
                                + (" AddOn zuerst im Spiel verwenden und WoW vollständig beenden. "
                                   "RPTextStudio legt diese Datei nicht automatisch an." if self.user_mode else ""))
            return
        locale = self.locale.currentData()
        kind = self.kind.currentData()
        addon = self.addon.currentText()
        search = self.search.text().casefold().strip()
        self.visible_pools = [
            p for p in self.inventory.pools
            if (not locale or p.locale == locale) and
            (not kind or pool_kind(addon, p.key) == kind) and
            matches_pool(p, pool_kind(addon, p.key), search, friendly=self.user_mode)
        ]
        self.table.setRowCount(len(self.visible_pools))
        for row, pool in enumerate(self.visible_pools):
            area = pool_kind(addon, pool.key)
            values = (LANGUAGE_LABELS.get(pool.locale, pool.locale), AREA_LABELS[area],
                      readable_key(pool.key), CONTEXT_LABELS.get(pool.context, pool.context), str(len(pool.entries))
                      ) if self.user_mode else (pool.locale, KIND_LABELS[area], pool.key, pool.context, str(len(pool.entries)))
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                if self.user_mode:
                    item.setToolTip(value)
                if col == 2:
                    item.setToolTip(pool.key)
                    item.setData(Qt.UserRole, pool.key)
                self.table.setItem(row, col, item)
        if self.user_mode:
            fit_workspace_columns(self.table)
        else:
            self.table.resizeColumnsToContents()
        self.table.updateGeometry()
        total = len(self.inventory.pools)
        summary = f"{len(self.visible_pools)} von {total} persönlichen Textpools."
        if self.user_mode:
            own = tuple(p for p in self.inventory.pools if p.locale in LOCALES)
            legacy = tuple(p for p in self.inventory.pools if p.locale == LEGACY)
            qualifier = "Mindestens " if self.inventory.warnings else ""
            self.pool_summary.setText(
                f"{qualifier}{len(own)} lokalisierte Pools · {sum(len(p.entries) for p in own)} RP-Zeilen "
                f"· {len(legacy)} sprachunabhängige Alt-Pools (nur lesbar)")
        if not total and not self.inventory.warnings:
            summary += " Keine persönlichen Texte in dieser Datei gespeichert."
        elif not total:
            summary += " Keine unterstützten persönlichen Textpools auswertbar."
        if self.inventory.warnings:
            summary += f" {len(self.inventory.warnings)} Hinweise: " + "; ".join(self.inventory.warnings[:3])
        self.status.setText(summary)

    def selected_pool(self):
        row = self.table.currentRow()
        if not self.table.selectedItems() or not 0 <= row < len(self.visible_pools):
            return None
        return self.visible_pools[row]

    def show_pool(self):
        pool = self.selected_pool()
        editable = pool is not None and pool.locale in LOCALES and self.snapshot is not None
        self.edit_button.setEnabled(editable)
        self.delete_button.setEnabled(editable)
        self.revision_button.setEnabled(editable)
        if pool:
            note = " · Änderung erst nach Prüfung und Bestätigung" if editable else " · nur lesbar"
            self.selection_hint.setText(f"{pool.key} · {pool.locale} · {pool.context} · {len(pool.entries)} Texte" + note)
        else:
            self.selection_hint.setText("Wähle einen Textpool zum Ansehen oder Bearbeiten.")
        self.preview.setPlainText("\n".join(pool.entries) if pool else "")
        self.character_preview.clear()
        index = self.character.currentIndex()
        if pool and pool.entries and 0 <= index < len(self.characters):
            name = self.characters[index].name
            text = pool.entries[0]
            sample = (f"{name} {text[1:-1]}" if text.startswith("*") and text.endswith("*")
                      else f"{name} sagt: {text}")
            self.character_preview.setText("Vorschau (erste Variante): " + sample)

    def create_pool(self):
        self.open_editor(None)

    def edit_pool(self):
        pool = self.selected_pool()
        if pool is not None and pool.locale in LOCALES:
            self.open_editor(pool)

    def open_quality(self):
        index = self.character.currentIndex()
        if not 0 <= index < len(self.characters) or self.addon.currentText() not in ADDONS:
            return
        dialog = CharacterQualityDialog(self.characters[index], self.addon.currentText(), self)
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def open_package(self, *, initial=None):
        index = self.character.currentIndex()
        if not 0 <= index < len(self.characters):
            return
        dialog = CharacterPackageDialog(self.characters[index], self)
        try:
            if initial == "export":
                dialog.scan()
            elif initial == "import" and not dialog.open_package():
                return
            dialog.exec()
        finally:
            dialog.deleteLater()
            self.load_inventory()

    def open_character_inventory(self):
        index = self.character.currentIndex()
        if not 0 <= index < len(self.characters):
            return
        dialog = CharacterInventoryDialog(self.characters[index], self)
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()
            self.load_inventory()

    def open_comparison(self):
        index = self.character.currentIndex()
        if self.inventory is None or not 0 <= index < len(self.characters):
            return
        pool = self.selected_pool()
        locale = pool.locale if pool and pool.locale in LOCALES else self.locale.currentData()
        dialog = ComparisonDialog(self.characters[index], self.addon.currentText(),
                                  self.snapshot, locale=locale, selected_pool=pool, parent=self)
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()
            self.load_inventory()

    def open_revision(self):
        pool = self.selected_pool()
        index = self.character.currentIndex()
        if (pool is None or pool.locale not in LOCALES or self.snapshot is None
                or not 0 <= index < len(self.characters)):
            return
        try:
            dialog = RevisionDialog(self.characters[index], self.addon.currentText(),
                                    self.snapshot, pool, self)
            if dialog.exec() == QDialog.Accepted:
                self.load_inventory()
                QMessageBox.information(self, "KI-Überarbeitung",
                                        f"Textpool gespeichert. Sicherung: {dialog.backup}")
        except (OSError, ProfileError, CharacterDataError, GenerationError) as exc:
            warning = QMessageBox(QMessageBox.Warning, "KI-Überarbeitung",
                                  str(exc), QMessageBox.Ok, self)
            warning.setTextFormat(Qt.PlainText)
            warning.exec()

    def open_editor(self, pool):
        index = self.character.currentIndex()
        if self.snapshot is None or not 0 <= index < len(self.characters):
            return
        character = self.characters[index]
        addon = self.addon.currentText()
        registry_keys = suggest_keys(character, addon, ())
        keys = tuple(sorted(set(registry_keys) | {
            p.key for p in self.inventory.pools if KEY_PATTERN.fullmatch(p.key) and p.key not in RESERVED
        }))
        locale = self.locale.currentData()
        dialog = PoolEditDialog(pool=pool, keys=keys, registry_keys=registry_keys,
                                addon=addon, default_kind=self.kind.currentData() or ORDINARY,
                                default_locale=locale if locale in LOCALES else "deDE", parent=self,
                                friendly=self.user_mode,
                                target=f"{character.name} – {character.realm} ({character.account}) · {addon}"
                                if self.user_mode else "")
        if not dialog.exec():
            return
        entries = tuple(dialog.entries.toPlainText().splitlines())
        if not entries:
            QMessageBox.warning(self, "Persönliche RP-Texte",
                                "Bitte mindestens einen Text eingeben oder den separaten Löschvorgang nutzen.")
            return
        self.review_edit(character, addon, dialog.locale.currentText(), dialog.selected_key(),
                         dialog.context.currentText(), entries, create_only=pool is None)

    def delete_pool(self):
        pool = self.selected_pool()
        index = self.character.currentIndex()
        if pool is not None and pool.locale in LOCALES and 0 <= index < len(self.characters):
            self.review_edit(self.characters[index], self.addon.currentText(), pool.locale,
                             pool.key, pool.context, ())

    def review_edit(self, character, addon, locale, key, context, entries, *, create_only=False):
        try:
            plan = prepare_edit(character, addon, locale, key, context, self.snapshot,
                                entries, create_only=create_only)
            if not plan.changed:
                QMessageBox.information(self, "Persönliche RP-Texte", "Keine Änderung.")
                return
            review = PoolReviewDialog(plan, self)
            if not review.exec():
                return
            backup = apply_edit(plan, confirmed_closed=review.closed.isChecked())
        except (OSError, CharacterDataError) as exc:
            QMessageBox.warning(self, "Persönliche RP-Texte", str(exc))
            return
        self.load_inventory()
        QMessageBox.information(self, "Persönliche RP-Texte", f"Textpool gespeichert. Sicherung: {backup}")

    def open_ai_settings(self):
        from ai_provider_settings_dialog import ProviderSettingsDialog
        dialog = ProviderSettingsDialog(self)
        dialog.exec()
        dialog.deleteLater()

    def open_lore_profile(self):
        # A profile is independent of the selected AddOn and its SavedVariables.
        index = self.character.currentIndex()
        if not 0 <= index < len(self.characters):
            return
        try:
            CharacterProfileDialog(self.characters[index], self).exec()
        except (OSError, ProfileError) as exc:
            warning = QMessageBox(QMessageBox.Warning, "Charakterprofil",
                                  str(exc), QMessageBox.Ok, self)
            warning.setTextFormat(Qt.PlainText)
            warning.exec()

    def open_collection_workshop(self, *, initial_mode=None, initial_locale=None, initial_goal=None,
                                 initial_source_locale=None):
        index = self.character.currentIndex()
        if not 0 <= index < len(self.characters) or self.addon.currentText() not in ADDONS:
            return
        dialog = None
        try:
            options = {}
            if initial_mode is not None:
                options["initial_mode"] = initial_mode
            if initial_locale is not None:
                options["initial_locale"] = initial_locale
            if initial_goal is not None:
                options["initial_goal"] = initial_goal
            if initial_source_locale is not None:
                options["initial_source_locale"] = initial_source_locale
            dialog = CollectionDialog(self.characters[index], self.addon.currentText(), self.snapshot, self, **options)
            if dialog.exec() == QDialog.Accepted:
                self.load_inventory()
                QMessageBox.information(self, "KI-Sammlung", f"Sammlung gespeichert. Sicherung: {dialog.backup}")
            elif dialog.reloaded is True:
                self.load_inventory()
        except (OSError, ValueError) as exc:
            warning = QMessageBox(QMessageBox.Warning, "KI-Sammlung", str(exc), QMessageBox.Ok, self)
            warning.setTextFormat(Qt.PlainText)
            warning.exec()
        finally:
            if dialog is not None:
                dialog.deleteLater()
            # Even a cancelled collection dialog may have completed and saved
            # draft checkpoints without changing the character's WoW file.
            self._refresh_task_page()

    def open_generator(self, *, initial_locale=None):
        index = self.character.currentIndex()
        if not 0 <= index < len(self.characters) or self.addon.currentText() not in ADDONS:
            return
        try:
            options = {"initial_locale": initial_locale} if initial_locale is not None else {}
            dialog = GenerationDialog(self.characters[index], self.addon.currentText(), self, **options)
            try:
                dialog.exec()
            finally:
                dialog.deleteLater()
        except (OSError, ProfileError, GenerationError) as exc:
            warning = QMessageBox(QMessageBox.Warning, "Character Workshop",
                                  str(exc), QMessageBox.Ok, self)
            warning.setTextFormat(Qt.PlainText)
            warning.exec()

    def selected_character(self):
        index = self.character.currentIndex()
        if self.snapshot is None or not 0 <= index < len(self.characters):
            return None
        return self.characters[index]

    def export_collection(self):
        character = self.selected_character()
        if character is None:
            return
        addon = self.addon.currentText()
        try:
            if read_personal_bytes(character, addon) != self.snapshot:
                raise CharacterDataError("Datei wurde seit dem Einlesen geändert. Bitte neu einlesen.")
            raw = export_bundle(self.snapshot, addon)
            path, _ = QFileDialog.getSaveFileName(
                self, "Lokalisierte persönliche Sammlung exportieren",
                addon + "-personal.json", "RP-Sammlung (*.json)",
                options=QFileDialog.Option.DontConfirmOverwrite)
            if not path:
                return
            write_bundle(Path(path), raw)
        except (OSError, CharacterDataError) as exc:
            QMessageBox.warning(self, "Persönliche RP-Texte", str(exc))
            return
        QMessageBox.information(self, "Persönliche RP-Texte",
                                f"Alle lokalisierten Textpools des AddOns exportiert: {path}\n"
                                "Sprachunabhängiger Altbestand und Charakteridentität sind nicht enthalten.")

    def import_collection(self):
        character = self.selected_character()
        if character is None:
            return
        addon = self.addon.currentText()
        try:
            path, _ = QFileDialog.getOpenFileName(self, "Persönliche Sammlung importieren",
                                                   "", "RP-Sammlung (*.json)")
            if not path:
                return
            bundle = read_bundle(Path(path))
            if bundle.addon != addon:
                raise CharacterDataError("Sammlung gehört zu einem anderen AddOn.")
            modes = ("Nur fehlende Pools hinzufügen", "Passende vorhandene Pools ersetzen")
            choice, ok = QInputDialog.getItem(
                self, "Importmodus", "Vorhandene Pools im Zielcharakter:", modes, 0, False)
            if not ok:
                return
            plan = prepare_import(character, addon, self.snapshot, bundle,
                                  mode="missing" if choice == modes[0] else "replace")
            self.review_transfer(plan)
        except (OSError, CharacterDataError) as exc:
            QMessageBox.warning(self, "Persönliche RP-Texte", str(exc))

    def restore_collection(self, *, backup_name=None):
        character = self.selected_character()
        if character is None:
            return
        addon = self.addon.currentText()
        try:
            names = list_backups(character, addon)
            if not names:
                QMessageBox.information(self, "Persönliche RP-Texte",
                                        "Keine RPTextStudio-Sicherung in diesem Charakterordner gefunden.")
                return
            if backup_name is None:
                labels = {}
                for name in names:
                    modified = datetime.fromtimestamp((character.saved_variables / name).stat().st_mtime)
                    labels[f"{modified:%Y-%m-%d %H:%M:%S} · {name}"] = name
                choice, ok = QInputDialog.getItem(
                    self, "Persönliche Textpools wiederherstellen",
                    "Sicherung (nur lokalisierte persönliche Texte; neue Pools können entfernt werden):",
                    tuple(labels), 0, False)
                if not ok:
                    return
                backup_name = labels[choice]
            elif backup_name not in names:
                raise CharacterDataError("Ausgewählte Sicherung nicht mehr verfügbar. Bitte neu einlesen.")
            plan = prepare_restore(character, addon, self.snapshot, backup_name)
            self.review_transfer(plan)
        except (OSError, CharacterDataError) as exc:
            QMessageBox.warning(self, "Persönliche RP-Texte", str(exc))

    def review_transfer(self, plan):
        if not plan.changed:
            QMessageBox.information(self, "Persönliche RP-Texte",
                                    "Keine Dateiänderung.\n" + plan.review_description)
            return
        review = PoolReviewDialog(plan, self)
        if not review.exec():
            return
        backup = apply_transfer(plan, confirmed_closed=review.closed.isChecked())
        self.load_inventory()
        QMessageBox.information(self, "Persönliche RP-Texte",
                                f"Sammlung gespeichert. Neue Sicherung: {backup}")



class CharacterTextsPanel(QWidget, _CharacterTexts):
    """Character workspace embedded in the main window (no modal close button)."""
    def __init__(self, client_root: Path, parent=None, *, section="texts", user_mode=False):
        super().__init__(parent)
        self.setup_character_texts(client_root, with_overview=True, section=section, user_mode=user_mode)


class CharacterTextsDialog(QDialog, _CharacterTexts):
    """Existing modal entry point from the AddOn manager."""
    def __init__(self, client_root: Path, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Persönliche RP-Texte · Charaktere")
        self.resize(930, 650)
        self.setup_character_texts(client_root)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        self.layout().addWidget(buttons)
