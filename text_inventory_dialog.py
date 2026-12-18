"""Qt display for the read-only editor inventory."""
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFileDialog,
                               QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                               QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout)
from text_inventory import HEADERS, export_csv, filter_rows, row_values
from spell_registry_import import LANGS


class InventoryDialog(QDialog):
    def __init__(self, inventory, parent=None, read_errors=0, registry_error=""):
        super().__init__(parent)
        self.setWindowTitle("Textinventur – Klassen-AddOns")
        self.resize(1250, 760)
        self.inventory = inventory
        layout = QVBoxLayout(self)
        note = QLabel("Quelltextinventur der neun Klassen (inkl. ungespeicherter Änderungen). "
                      "Nur erkannte literale Listen; keine Lua-Ausführung, keine Live-Zauberprüfung. "
                      f"Lesefehler beim Öffnen: {read_errors}. "
                      + ("Lokale Registry geladen." if inventory.registry_loaded else
                         "Keine gültige lokale Registry; Registry-Spalten und -Filter nicht verfügbar."))
        note.setWordWrap(True)
        layout.addWidget(note)
        if registry_error:
            error = QLabel(registry_error)
            error.setTextFormat(Qt.TextFormat.PlainText)
            error.setWordWrap(True)
            layout.addWidget(error)
        summary = QTreeWidget()
        summary.setHeaderLabels(["AddOn", "DE Pools / Zeilen", "EN Pools / Zeilen",
                                 "FR Pools / Zeilen", "Registry: DE/EN/FR sichtbar / gesamt"])
        summary.setRootIsDecorated(False)
        summary.setAlternatingRowColors(True)
        for row in inventory.summaries:
            values = [row.addon, *(f"{p} / {n}" if lang in row.loaded else "nicht geladen"
                                  for lang, p, n in zip(LANGS, row.pool_counts, row.text_counts)),
                      f"{row.fully_visible} / {row.registered}" if row.registered is not None else "—"]
            summary.addTopLevelItem(QTreeWidgetItem(values))
        for column in range(5):
            summary.resizeColumnToContents(column)
        summary.setMaximumHeight(275)
        layout.addWidget(QLabel("Alle erkannten Quellen, einschließlich Ambient und Erweiterungen"))
        layout.addWidget(summary)
        self.addon = QComboBox()
        self.addon.addItem("Alle Klassen", "")
        for row in inventory.summaries:
            self.addon.addItem(row.addon, row.addon)
        self.mode = QComboBox()
        self.mode.addItem("Alle Schlüssel", "all")
        if inventory.registry_loaded:
            self.mode.addItem("Registriert", "registered")
            self.mode.addItem("Nicht registriert", "nonregistered")
            self.mode.addItem("Registry: Textlücke in geladener Sprache", "gaps")
        self.search = QLineEdit()
        self.search.setPlaceholderText("Schlüssel, Kategorie oder Zauber-ID")
        filters = QHBoxLayout()
        filters.addWidget(self.addon)
        filters.addWidget(self.mode)
        filters.addWidget(self.search, 1)
        layout.addLayout(filters)
        hint = QLabel("Schlüsselübersicht: zugeordnete Quellenzeilen (Basis, Rasse und Erweiterungen), "
                      "nicht Laufzeitvarianten. Nicht sichtbare Sprachen sind Prüfhinweise, "
                      "nicht automatisch fehlende Übersetzungen. — = nicht verfügbar.")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.tree = QTreeWidget()
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(True)
        self.tree.setHeaderLabels(list(HEADERS))
        layout.addWidget(self.tree, 1)
        self.status = QLabel()
        layout.addWidget(self.status)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        export = QPushButton("Gefilterte Schlüssel als CSV…")
        buttons.addButton(export, QDialogButtonBox.ButtonRole.ActionRole)
        export.clicked.connect(self.save_csv)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.addon.currentIndexChanged.connect(self.refresh)
        self.mode.currentIndexChanged.connect(self.refresh)
        self.search.textChanged.connect(self.refresh)
        self.refresh()

    def refresh(self, *_):
        self.rows = filter_rows(self.inventory, self.addon.currentData(),
                                self.search.text(), self.mode.currentData())
        self.tree.clear()
        for row in self.rows:
            item = QTreeWidgetItem(list(row_values(row)))
            item.setToolTip(2, row.reason)
            sources = "\n".join(f"{source.path.parent.name}/{source.path.name}: "
                                f"{'.'.join(source.key)} — {source.role}: {source.count}"
                                for source in row.sources)
            item.setToolTip(1, sources or "Keine fachlich zugeordnete Literalquelle")
            self.tree.addTopLevelItem(item)
        for column in range(len(HEADERS)):
            self.tree.resizeColumnToContents(column)
        self.status.setText(f"{len(self.rows)} von {len(self.inventory.rows)} Schlüsseln")

    def save_csv(self):
        name, _ = QFileDialog.getSaveFileName(self, "Textinventur exportieren",
                                            "RP-Textinventur.csv", "CSV-Datei (*.csv)")
        if not name:
            return
        try:
            Path(name).write_text(export_csv(self.rows), encoding="utf-8-sig", newline="")
        except OSError as exc:
            QMessageBox.warning(self, "Export nicht möglich", str(exc))
