"""German Qt-owned UI labels, independent of RP text and Windows languages."""
from pathlib import Path
import shutil
import sys

from PySide6.QtCore import QCoreApplication, QLibraryInfo, Qt, QTranslator
from PySide6.QtWidgets import QApplication


CATALOG_NAME = "qtbase_de.qm"


def german_catalog_path():
    if getattr(sys, "frozen", False):
        # The one-file build explicitly embeds this catalog.
        return Path(__file__).resolve().parent / "translations" / CATALOG_NAME
    return Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)) / CATALOG_NAME


def stage_german_qt_catalog():
    """Copy the matching Qt catalog into the Windows build inputs."""
    source = german_catalog_path()
    translator = QTranslator()
    if not translator.load(str(source)):
        raise RuntimeError(f"Deutsche Qt-Sprachdatei fehlt oder ist unlesbar: {source}")
    destination = Path(__file__).resolve().parent / "build" / CATALOG_NAME
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)
    return destination


def create_qt_application(argv):
    # Use Qt-owned file/folder and other dialogs instead of OS-native ones,
    # whose labels follow the operating-system language.
    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_DontUseNativeDialogs, True)
    return QApplication(argv)


def install_german_dialog_translator(app):
    """Install once, before creating widgets; keep the translator alive."""
    existing = getattr(app, "_rptextstudio_qt_translator", None)
    if existing is not None:
        return existing
    translator = QTranslator(app)
    path = german_catalog_path()
    if not translator.load(str(path)) or not app.installTranslator(translator):
        raise RuntimeError(f"Deutsche Qt-Sprachdatei konnte nicht geladen werden: {path}")
    app._rptextstudio_qt_translator = translator
    return translator
