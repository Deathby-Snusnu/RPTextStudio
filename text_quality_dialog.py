"""Read-only, filterable Qt review of source-quality findings."""
from collections import Counter
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFileDialog,
                               QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                               QPlainTextEdit, QPushButton, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout)
from text_quality import KINDS, export_quality_csv, filter_findings
from spell_registry_import import LANGS


class QualityDialog(QDialog):
    def __init__(self, report, parent=None, read_errors=0):
        super().__init__(parent)
        self.report = report
        self.chosen_source = None
        self.setWindowTitle("Textqualität – Sprachparität und Dubletten")
        self.resize(1250, 780)
        layout = QVBoxLayout(self)
        note = QLabel(f"{report.pool_count} erkannte Quellpools · {report.text_count} Texteinträge · "
                      f"{len(report.addons)} AddOns · Lesefehler beim Öffnen: {read_errors}. "
                      "Ungespeicherte Änderungen sind berücksichtigt. Nur Literalquellen; "
                      "keine Lua-Ausführung, keine automatische Korrektur.")
        note.setWordWrap(True)
        layout.addWidget(note)

        hint = QLabel("Sprachpools werden anhand von Dateiname und Quellpfad verglichen. "
                      "Nicht sichtbare Pools und unterschiedliche Anzahlen sind Prüfhinweise, "
                      "keine Übersetzungsfehler. Dubletten: Unicode-NFC und Leerraum; "
                      "Großschreibung, Satzzeichen, Emote-Sterne und Platzhalter bleiben erhalten. "
                      "Pool- und AddOn-übergreifende Wiederverwendung kann gewollt sein. "
                      "Befundgruppen können sich überschneiden.")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        # A filter per diagnostic category; totals are groups rather than
        # numbers of uniquely affected texts.
        totals = Counter(finding.kind for finding in report.findings)
        self.addon = QComboBox()
        self.addon.addItem("Alle AddOns", "")
        for name in report.addons:
            self.addon.addItem(name, name)
        self.language = QComboBox()
        self.language.addItem("Alle Sprachen", "")
        for lang in LANGS:
            self.language.addItem(lang, lang)
        self.kind = QComboBox()
        self.kind.addItem(f"Alle Befunde ({len(report.findings)})", "")
        for code, label in KINDS.items():
            self.kind.addItem(f"{label} ({totals[code]})", code)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Poolpfad, RP-Schlüssel oder Text suchen")
        filters = QHBoxLayout()
        filters.addWidget(self.addon)
        filters.addWidget(self.language)
        filters.addWidget(self.kind)
        filters.addWidget(self.search, 1)
        layout.addLayout(filters)

        self.tree = QTreeWidget()
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(True)
        self.tree.setUniformRowHeights(True)
        self.tree.setHeaderLabels(["Befund", "AddOn(s)", "Sprache(n)", "Pool / Text", "Fundstellen"])
        self.tree.setColumnWidth(0, 255)
        self.tree.setColumnWidth(1, 150)
        self.tree.setColumnWidth(2, 110)
        self.tree.setColumnWidth(3, 500)
        layout.addWidget(self.tree, 2)
        self.status = QLabel()
        layout.addWidget(self.status)

        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setPlaceholderText("Befund auswählen, um Details und Originaltexte zu sehen.")
        layout.addWidget(self.preview, 1)
        sources = QHBoxLayout()
        sources.addWidget(QLabel("Fundstelle:"))
        self.source = QComboBox()
        self.source.setMinimumContentsLength(32)
        self.source.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        sources.addWidget(self.source, 1)
        self.open_source = QPushButton("Quelle im Editor öffnen")
        self.open_source.setEnabled(False)
        self.open_source.clicked.connect(self.choose_source)
        sources.addWidget(self.open_source)
        layout.addLayout(sources)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        export = QPushButton("Gefilterte Befunde als CSV…")
        export.clicked.connect(self.save_csv)
        buttons.addButton(export, QDialogButtonBox.ButtonRole.ActionRole)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.addon.currentIndexChanged.connect(self.refresh)
        self.language.currentIndexChanged.connect(self.refresh)
        self.kind.currentIndexChanged.connect(self.refresh)
        self.search.textChanged.connect(self.refresh)
        self.tree.itemSelectionChanged.connect(self.show_finding)
        self.source.currentIndexChanged.connect(lambda _: self.open_source.setEnabled(self.source.currentIndex() >= 0))
        self.refresh()

    def refresh(self, *_):
        self.rows = filter_findings(self.report, self.addon.currentData(),
                                    self.language.currentData(), self.kind.currentData(),
                                    self.search.text())
        self.tree.clear()
        for index, finding in enumerate(self.rows):
            item = QTreeWidgetItem([finding.label, ", ".join(finding.addons),
                                    ", ".join(finding.languages), finding.subject,
                                    str(len(finding.locations))])
            item.setData(0, Qt.ItemDataRole.UserRole, index)
            item.setToolTip(3, finding.subject)
            self.tree.addTopLevelItem(item)
        self.status.setText(f"{len(self.rows)} von {len(self.report.findings)} Befundgruppen")
        self.show_finding()

    def show_finding(self):
        item = self.tree.currentItem()
        self.source.clear()
        self.open_source.setEnabled(False)
        self.current_finding = None
        if not item:
            self.preview.clear()
            return
        index = item.data(0, Qt.ItemDataRole.UserRole)
        if index is None or not 0 <= index < len(self.rows):
            self.preview.clear()
            return
        finding = self.rows[index]
        self.current_finding = finding
        parts = [finding.label, finding.subject, finding.detail]
        for loc in finding.locations:
            self.source.addItem(loc.description)
            parts.append(loc.description + (f"\n{loc.text}" if loc.index is not None else ""))
        self.preview.setPlainText("\n\n".join(parts))
        self.open_source.setEnabled(bool(finding.locations))

    def choose_source(self):
        if self.current_finding is None:
            return
        i = self.source.currentIndex()
        if 0 <= i < len(self.current_finding.locations):
            self.chosen_source = self.current_finding.locations[i]
            self.accept()

    def save_csv(self):
        name, _ = QFileDialog.getSaveFileName(self, "Qualitätsprüfung exportieren",
                                            "RP-Textqualitaet.csv", "CSV-Datei (*.csv)")
        if not name:
            return
        try:
            Path(name).write_text(export_quality_csv(self.rows), encoding="utf-8-sig", newline="")
        except OSError as exc:
            QMessageBox.warning(self, "Export nicht möglich", str(exc))
