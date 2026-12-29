"""User-reviewed feedback only; open GitHub's own issue composer."""
from __future__ import annotations

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout,
    QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QSplitter,
    QVBoxLayout, QWidget,
)

from feedback import (
    CATEGORIES, FeedbackError, ISSUES_URL, MAX_TITLE, build_draft,
    export_markdown, prefilled_url, template_url,
)


class FeedbackDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("RPTextStudio · Feedback geben")
        self.resize(990, 720)
        self.draft = None
        self.url = None
        layout = QVBoxLayout(self)
        intro = QLabel(
            "Beschreibe dein Anliegen. Nach deiner Freigabe öffnet RPTextStudio nur "
            "den Issue-Entwurf bei GitHub. Prüfen und veröffentlichen musst du ihn dort "
            "selbst (GitHub-Konto erforderlich).")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        splitter = QSplitter(Qt.Horizontal)
        layout.addWidget(splitter, 1)
        form_widget = QWidget()
        form = QFormLayout(form_widget)
        self.category = QComboBox()
        for key, (label, _) in CATEGORIES.items():
            self.category.addItem(label, key)
        form.addRow("Kategorie", self.category)
        self.title_edit = QLineEdit()
        self.title_edit.setMaxLength(MAX_TITLE)
        self.title_edit.setToolTip(f"Maximal {MAX_TITLE} Zeichen.")
        self.title_edit.setPlaceholderText("Kurze, aussagekräftige Zusammenfassung")
        form.addRow("Titel", self.title_edit)
        self.description = QPlainTextEdit()
        self.description.setPlaceholderText("Welche Funktion ist betroffen oder was möchtest du erreichen?")
        form.addRow("Beschreibung", self.description)
        self.steps = QPlainTextEdit()
        self.steps.setPlaceholderText("1. …\n2. …\n3. …")
        self.expected = QPlainTextEdit()
        self.actual = QPlainTextEdit()
        self.bug_fields = (self.steps, self.expected, self.actual)
        for label, widget in zip(("Schritte zur Reproduktion", "Erwartet", "Tatsächlich"), self.bug_fields):
            widget.setMaximumHeight(100)
            form.addRow(label, widget)
        self.technical = QCheckBox("App-Version, Buildkennung und Betriebssystem hinzufügen")
        self.technical.setToolTip("Keine Pfade, Account-/Realm-Daten, Protokolle oder Zugangsdaten.")
        form.addRow(self.technical)
        self.form = form
        splitter.addWidget(form_widget)

        review_widget = QWidget()
        review_layout = QVBoxLayout(review_widget)
        review_layout.addWidget(QLabel("Vorschau des GitHub-Issues (Titel und Markdown-Inhalt)"))
        self.preview_title = QLineEdit()
        self.preview_title.setReadOnly(True)
        review_layout.addWidget(self.preview_title)
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        review_layout.addWidget(self.preview, 1)
        warning = QLabel(
            "GitHub-Issues können öffentlich sein. Bitte keine API-Keys, Passwörter, "
            "persönlichen Pfade, Account-/Realm-Daten, privaten Charaktertexte oder "
            "sonstigen sensiblen Angaben einfügen. Beim vorausgefüllten Entwurf stehen "
            "Titel und Inhalt in der Browser-URL und können im Browserverlauf landen. "
            "Automatische Prüfungen erkennen nicht alle sensiblen Angaben.")
        warning.setWordWrap(True)
        review_layout.addWidget(warning)
        self.confirm = QCheckBox("Vorschau geprüft; Übermittlung an GitHub freigeben")
        review_layout.addWidget(self.confirm)
        splitter.addWidget(review_widget)
        splitter.setSizes([460, 480])
        self.status = QLabel()
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        row = QHBoxLayout()
        self.copy_title = QPushButton("Titel kopieren")
        self.copy_title.clicked.connect(self.copy_title_text)
        self.copy_body = QPushButton("Inhalt kopieren")
        self.copy_body.clicked.connect(self.copy_body_text)
        self.export = QPushButton("Markdown exportieren…")
        self.export.clicked.connect(self.export_draft)
        self.browse = QPushButton("GitHub-Entwurf öffnen…")
        self.browse.clicked.connect(self.open_draft)
        self.browse.setAutoDefault(False)
        close = QPushButton("Schließen")
        close.clicked.connect(self.reject)
        close.setDefault(True)
        for button in (self.copy_title, self.copy_body, self.export, self.browse, close):
            row.addWidget(button)
        layout.addLayout(row)
        self.issues = QPushButton("Bestehende Issues ansehen")
        self.issues.clicked.connect(self.open_issues)
        links = QHBoxLayout()
        links.addWidget(self.issues)
        self.blank = QPushButton("Vorlage ohne Texte öffnen")
        self.blank.setToolTip("Nur die GitHub-Vorlage öffnen; Titel und Inhalt bei Bedarf manuell einfügen.")
        self.blank.clicked.connect(self.open_blank_template)
        links.addWidget(self.blank)
        links.addStretch()
        layout.addLayout(links)
        self.category.currentIndexChanged.connect(self.refresh)
        self.title_edit.textChanged.connect(self.refresh)
        self.description.textChanged.connect(self.refresh)
        for widget in self.bug_fields:
            widget.textChanged.connect(self.refresh)
        self.technical.toggled.connect(self.refresh)
        self.confirm.toggled.connect(self.refresh_buttons)
        self.refresh()

    def refresh(self, *_):
        # Any edit invalidates the previous public-sharing consent.
        self.confirm.setChecked(False)
        for widget in self.bug_fields:
            self.form.setRowVisible(widget, self.category.currentData() == "bug")
        self.draft = None
        self.url = None
        self.preview_title.clear()
        self.preview.clear()
        try:
            self.draft = build_draft(
                self.category.currentData(), self.title_edit.text(), self.description.toPlainText(),
                steps=self.steps.toPlainText(), expected=self.expected.toPlainText(),
                actual=self.actual.toPlainText(), include_technical=self.technical.isChecked())
            self.url = prefilled_url(self.draft)
        except FeedbackError as exc:
            self.draft = None
            self.status.setText(str(exc))
        else:
            self.preview_title.setText(self.draft.title)
            self.preview.setPlainText(self.draft.body)
            self.status.setText("Vorschau prüfen. Kein Issue wurde veröffentlicht." if self.url else
                                "Entwurf zu lang für eine Browser-URL. Titel und Inhalt kopieren oder "
                                "exportieren, dann in die leere GitHub-Vorlage einfügen.")
        self.refresh_buttons()

    def refresh_buttons(self, *_):
        valid = self.draft is not None
        for button in (self.copy_title, self.copy_body, self.export):
            button.setEnabled(valid)
        self.confirm.setEnabled(valid)
        self.browse.setEnabled(valid and self.confirm.isChecked())
        self.browse.setText("GitHub-Entwurf öffnen…" if self.url or not valid else
                            "GitHub-Vorlage öffnen…")

    def copy_title_text(self):
        if self.draft is not None:
            QApplication.clipboard().setText(self.draft.title)
            self.status.setText("Titel kopiert. Kein Netzaufruf.")

    def copy_body_text(self):
        if self.draft is not None:
            QApplication.clipboard().setText(self.draft.body)
            self.status.setText("Inhalt kopiert. Kein Netzaufruf.")

    def export_draft(self):
        if self.draft is None:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Feedback lokal exportieren", "RPTextStudio-Feedback.md", "Markdown (*.md)",
            options=QFileDialog.Option.DontConfirmOverwrite)
        if not path:
            return
        try:
            export_markdown(path, self.draft)
        except (FeedbackError, OSError):
            self.status.setText("Export nicht möglich. Bitte eine neue lokale Markdown-Datei wählen.")
        else:
            self.status.setText("Feedback lokal exportiert. Kein Netzaufruf.")

    def open_draft(self):
        if self.draft is None or not self.confirm.isChecked():
            return
        # Consume consent for each explicit browser handoff.
        self.confirm.setChecked(False)
        url = self.url or template_url(self.draft.category)
        if not QDesktopServices.openUrl(QUrl.fromEncoded(url.encode("ascii"))):
            self.status.setText("Browser konnte nicht geöffnet werden. Bitte Titel/Inhalt kopieren oder exportieren.")
        elif self.url:
            self.status.setText("Browseröffnung angefordert. Entwurf dort prüfen und selbst veröffentlichen.")
        else:
            self.status.setText("GitHub-Vorlage angefordert (ohne deine Texte). Titel/Inhalt dort manuell einfügen.")

    def open_blank_template(self):
        url = template_url(self.category.currentData())
        if QDesktopServices.openUrl(QUrl.fromEncoded(url.encode("ascii"))):
            self.status.setText("GitHub-Vorlage angefordert (ohne deine Texte). Titel/Inhalt dort manuell einfügen.")
        else:
            self.status.setText("Browser konnte nicht geöffnet werden.")

    def open_issues(self):
        if not QDesktopServices.openUrl(QUrl(ISSUES_URL)):
            self.status.setText("GitHub-Issues konnten nicht im Browser geöffnet werden.")
