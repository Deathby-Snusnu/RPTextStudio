"""Read-only readiness for the task-oriented AI workshop.

The launchers are conveniences, not authorization: the existing generation and
collection dialogs revalidate the exact source, profile, consent and writes.
"""
from dataclasses import dataclass

from character_profiles import load_profile
from character_texts import ADDONS, LOCALES, Character, PersonalInventory
from character_workspace import checkpoint_entry, workspace_path


@dataclass(frozen=True)
class WorkshopState:
    character: Character | None
    addon: str
    profile: str
    checkpoint: str
    inventory_readable: bool
    saved_file: bool
    localized_counts: tuple[int, ...]

    def can_prepare(self, task, locale):
        if self.character is None or self.addon not in ADDONS or locale not in LOCALES:
            return False
        if task == "generate":
            return self.profile == "present"
        if task == "collection":
            return self.inventory_readable
        if not self.inventory_readable or self.checkpoint != "absent":
            return False
        if task in ("missing", "append"):
            return self.profile == "present"
        if task == "revise":
            return (self.profile != "unclear" and self.saved_file
                    and self.localized_counts[LOCALES.index(locale)] > 0)
        return False


def inspect_workshop(character: Character | None, addon: str,
                     inventory: PersonalInventory | None) -> WorkshopState:
    profile = checkpoint = "unselected"
    if character is not None:
        try:
            profile = "present" if load_profile(character).profile is not None else "absent"
        except (OSError, ValueError):
            profile = "unclear"
        if addon in ADDONS:
            try:
                # Metadata only: do not read/restore a checkpoint until its dialog opens.
                checkpoint = "present" if checkpoint_entry(workspace_path(character, addon)) else "absent"
            except (OSError, ValueError):
                checkpoint = "unclear"
    valid = character is not None and addon in ADDONS and inventory is not None
    counts = tuple(sum(p.locale == locale and bool(p.entries) for p in inventory.pools)
                   for locale in LOCALES) if valid else (0,) * len(LOCALES)
    return WorkshopState(character, addon, profile, checkpoint, valid,
                         bool(valid and inventory.present), counts)
