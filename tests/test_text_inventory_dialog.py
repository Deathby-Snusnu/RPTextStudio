"""Small offscreen Qt wiring check; skipped without PySide6."""
import os
import unittest
from pathlib import Path
from unittest.mock import patch
from tempfile import TemporaryDirectory

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PySide6.QtWidgets import QApplication
    from text_inventory_dialog import InventoryDialog
except ImportError:
    QApplication = None

from lua_text import parse_pools
from spell_registry_import import parse_registry
from text_inventory import build_inventory


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class InventoryDialogTests(unittest.TestCase):
    def test_filters_and_export(self):
        app = QApplication.instance() or QApplication([])
        path = Path("KriegerRP/locales/deDE/Texts.lua")
        files = {path: parse_pools('addon.localeData.deDE.texts = {RECKLESS_SWINGS={gruppe={"a"}}, ARMOR_CHECK={gruppe={"manual"}}}')}
        registry = parse_registry('add("WARRIOR","RECKLESS_SWINGS",{1329555})\nadd("MAGE","FIREBALL",{133})')
        dialog = InventoryDialog(build_inventory(files,registry))
        try:
            self.assertEqual(dialog.tree.topLevelItemCount(),3)
            dialog.addon.setCurrentIndex(dialog.addon.findData("KriegerRP"))
            self.assertEqual(dialog.tree.topLevelItemCount(),2)
            dialog.mode.setCurrentIndex(dialog.mode.findData("registered"))
            self.assertEqual(dialog.tree.topLevelItemCount(),1)
            self.assertEqual(dialog.rows[0].key,"RECKLESS_SWINGS")
            dialog.search.setText("1329555")
            self.assertEqual(dialog.tree.topLevelItemCount(),1)
            with TemporaryDirectory() as tmp:
                target = Path(tmp)/"filtered.csv"
                with patch("text_inventory_dialog.QFileDialog.getSaveFileName",return_value=(str(target),"CSV-Datei (*.csv)")):
                    dialog.save_csv()
                csv = target.read_text(encoding="utf-8-sig")
                self.assertIn("RECKLESS_SWINGS",csv)
                self.assertNotIn("ARMOR_CHECK",csv)
                self.assertNotIn("FIREBALL",csv)
            dialog.search.setText("unexpected")
            self.assertEqual(dialog.tree.topLevelItemCount(),0)
        finally:
            dialog.close()
            app.processEvents()
