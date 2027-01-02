"""Offscreen Qt review, CSV export and editor navigation."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
try:
    from PySide6.QtWidgets import QApplication, QDialog
    from text_quality_dialog import QualityDialog
except ImportError:
    QApplication = None

from lua_text import parse_pools
from text_quality import build_quality_report, filter_findings


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class QualityDialogTests(unittest.TestCase):
    def test_filter_preview_export_and_source_selection(self):
        app = QApplication.instance() or QApplication([])
        path = Path("JaegerRP/locales/enUS/Ambient.lua")
        files = {path:parse_pools('addon.localeData.enUS.ambient={CAMP={"Camp","Camp"}}')}
        dialog = QualityDialog(build_quality_report(files))
        try:
            self.assertEqual(dialog.tree.topLevelItemCount(),2)
            dialog.kind.setCurrentIndex(dialog.kind.findData("within_pool"))
            dialog.language.setCurrentIndex(dialog.language.findData("enUS"))
            dialog.addon.setCurrentIndex(dialog.addon.findData("JaegerRP"))
            dialog.search.setText("CAMP")
            self.assertEqual(dialog.tree.topLevelItemCount(),1)
            dialog.tree.setCurrentItem(dialog.tree.topLevelItem(0))
            self.assertIn("Camp",dialog.preview.toPlainText())
            self.assertEqual(dialog.source.count(),2)
            with TemporaryDirectory() as tmp:
                target = Path(tmp)/"filtered.csv"
                with patch("text_quality_dialog.QFileDialog.getSaveFileName",
                           return_value=(str(target),"CSV-Datei (*.csv)")):
                    dialog.save_csv()
                csv = target.read_text(encoding="utf-8-sig")
                self.assertIn("Camp",csv)
                self.assertNotIn("Sprachquellen nicht geladen",csv)
            dialog.source.setCurrentIndex(1)
            dialog.open_source.click()
            self.assertEqual(dialog.result(),QDialog.DialogCode.Accepted)
            self.assertEqual(dialog.chosen_source.path,path)
            self.assertEqual(dialog.chosen_source.index,1)
        finally:
            dialog.close()
            app.processEvents()

    def test_editor_navigation_does_not_change_source(self):
        # Run against real Qt controls, not mocked selector behavior.
        from main import Studio
        from view_mode import EXPERT
        app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root/"JaegerRP"/"locales"/"enUS"/"Ambient.lua"
            path.parent.mkdir(parents=True)
            content = 'addon.localeData.enUS.ambient={CAMP={"Camp","Camp"}}'
            path.write_text(content,encoding="utf-8")
            studio = Studio()
            try:
                studio.set_view_mode(EXPERT, persist=False)
                studio.load(root)
                self.assertEqual(studio.language.currentText(),"deDE")
                report = build_quality_report(studio.files)
                location = filter_findings(report,kind="within_pool")[0].locations[1]
                studio.search.setText("absent")
                studio.open_quality_source(location)
                self.assertEqual(studio.current,(path.resolve(),location.key))
                self.assertEqual(studio.language.currentText(),"enUS")
                self.assertEqual(studio.list.currentRow(),1)
                self.assertEqual(studio.editor.toPlainText(),"Camp")
                self.assertFalse(studio.changes)
                self.assertEqual(path.read_text(encoding="utf-8"),content)
            finally:
                studio.close()
                app.processEvents()
