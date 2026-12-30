"""Local AI workshop readiness: no request, restore, or file creation."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from character_profiles import CharacterProfile, load_profile, save_profile
from character_texts import Character, PersonalInventory, PersonalPool, LEGACY
from character_workshop import inspect_workshop
from character_workspace import workspace_path


class WorkshopReadinessTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.character = Character(self.root / "client", "Account", "Realm", "Alda")
        self.profiles = self.root / "profiles"
        self.checkpoint_dir = self.root / "character_workspaces"
        for target, result in (("character_profiles.profile_directory", self.profiles),
                               ("character_workspace.settings_path", self.root / "settings.json")):
            mock = patch(target, return_value=result)
            mock.start()
            self.addCleanup(mock.stop)
        self.inventory = PersonalInventory((
            PersonalPool("deDE", "HELLO", "gruppe", ("Hallo",)),
            PersonalPool("enUS", "HELLO", "gruppe", ()),
            PersonalPool(LEGACY, "HELLO", "gruppe", ("Alt",)),
        ), (), True)
        self.addon = "RPChatMod"

    def state(self, inventory=None):
        return inspect_workshop(self.character, self.addon, inventory)

    def save_profile(self):
        save_profile(self.character, CharacterProfile("Privater RP-Name"),
                     load_profile(self.character))

    def test_no_selection_is_read_only_and_blocks_all_tasks(self):
        with patch("character_workshop.load_profile") as profile, \
                patch("character_workshop.checkpoint_entry") as checkpoint:
            state = inspect_workshop(None, self.addon, self.inventory)
        profile.assert_not_called()
        checkpoint.assert_not_called()
        for task in ("generate", "missing", "append", "revise", "collection"):
            self.assertFalse(state.can_prepare(task, "deDE"))
        self.assertFalse(list(self.root.iterdir()))

    def test_missing_profile_allows_only_existing_revision_and_collection(self):
        state = self.state(self.inventory)
        self.assertEqual(state.profile, "absent")
        self.assertEqual(state.localized_counts, (1, 0, 0))
        self.assertTrue(state.can_prepare("revise", "deDE"))
        self.assertFalse(state.can_prepare("revise", "enUS"))
        self.assertFalse(state.can_prepare("revise", LEGACY))
        self.assertTrue(state.can_prepare("collection", "deDE"))
        for task in ("generate", "missing", "append"):
            self.assertFalse(state.can_prepare(task, "deDE"))
        self.assertFalse(list(self.root.iterdir()))

    def test_saved_profile_and_missing_file_allow_export_only_workshops(self):
        self.save_profile()
        state = self.state(PersonalInventory((), (), False))
        self.assertTrue(state.can_prepare("generate", "frFR"))
        self.assertTrue(state.can_prepare("missing", "frFR"))
        self.assertTrue(state.can_prepare("append", "frFR"))
        self.assertTrue(state.can_prepare("collection", "frFR"))
        self.assertFalse(state.saved_file)
        self.assertFalse(state.can_prepare("revise", "frFR"))
        self.assertFalse(self.character.saved_variables.exists())
        self.assertFalse(self.checkpoint_dir.exists())
        unreadable = self.state()
        self.assertTrue(unreadable.can_prepare("generate", "deDE"))
        self.assertFalse(unreadable.can_prepare("collection", "deDE"))

    def test_checkpoint_metadata_blocks_new_batch_but_never_restores_or_writes(self):
        self.save_profile()
        path = workspace_path(self.character, self.addon)
        path.parent.mkdir()
        path.write_bytes(b"not yet validated")
        state = self.state(self.inventory)
        self.assertEqual(state.checkpoint, "present")
        for task in ("missing", "append", "revise"):
            self.assertFalse(state.can_prepare(task, "deDE"))
        self.assertTrue(state.can_prepare("collection", "deDE"))
        self.assertTrue(state.can_prepare("generate", "deDE"))
        self.assertEqual(path.read_bytes(), b"not yet validated")
        other = Character(self.character.client_root, "Other", "Realm", "Alda")
        self.assertEqual(inspect_workshop(other, self.addon, self.inventory).checkpoint, "absent")

    def test_unclear_profile_and_checkpoint_never_enable_new_requests(self):
        with patch("character_workshop.load_profile", side_effect=ValueError("invalid")), \
                patch("character_workshop.checkpoint_entry", side_effect=OSError("invalid")):
            state = self.state(self.inventory)
        self.assertEqual((state.profile, state.checkpoint), ("unclear", "unclear"))
        for task in ("generate", "missing", "append", "revise"):
            self.assertFalse(state.can_prepare(task, "deDE"))
        self.assertTrue(state.can_prepare("collection", "deDE"))
