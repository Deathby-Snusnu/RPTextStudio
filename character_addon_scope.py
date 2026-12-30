"""Read-only local evidence for the selected character's AddOn selector.

Directory/file metadata is not proof of installation integrity, enabled AddOns,
client compatibility, or personal text content. Never read or execute Lua here.
"""
from dataclasses import dataclass

from character_texts import ADDONS, Character, _safe_path, personal_file


LOCAL = "local"
MISSING = "missing"
UNCLEAR = "unclear"


@dataclass(frozen=True)
class AddonEvidence:
    addon: str
    folder: str
    saved_file: str

    @property
    def relevant(self) -> bool:
        # Keep uncertain individual entries discoverable, including linked
        # or unreadable files, without claiming their contents are usable.
        return self.folder != MISSING or self.saved_file != MISSING

    @property
    def description(self) -> str:
        folder = {
            LOCAL: "AddOn-Ordner lokal vorhanden",
            MISSING: "Kein lokaler AddOn-Ordner belegt",
            UNCLEAR: "AddOn-Ordner nicht sicher prüfbar",
        }[self.folder]
        saved = {
            LOCAL: "Charakterdatei lokal vorhanden",
            MISSING: "Keine Charakterdatei vorhanden",
            UNCLEAR: "Charakterdatei nicht sicher prüfbar",
        }[self.saved_file]
        return f"{folder} · {saved}"


@dataclass(frozen=True)
class AddonScope:
    entries: tuple[AddonEvidence, ...]
    folder_checked: bool

    def choices(self, *, show_all=False):
        return tuple(entry.addon for entry in self.entries if show_all or entry.relevant)


def _entry_state(path, *, directory):
    # Caller must first verify the parent. Never descend into linked paths.
    try:
        path.lstat()
    except FileNotFoundError:
        return MISSING
    except OSError:
        return UNCLEAR
    return LOCAL if _safe_path(path, directory=directory) else UNCLEAR


def discover_addon_scope(character: Character) -> AddonScope:
    """Probe only bounded, known entries beneath a validated character/client."""
    personal_file(character, ADDONS[0])  # validates the exact selected scope
    interface = character.client_root / "Interface"
    root = interface / "AddOns"
    root_state = _entry_state(interface, directory=True)
    if root_state == LOCAL:
        root_state = _entry_state(root, directory=True)
    local_root = root_state == LOCAL
    entries = []
    for addon in ADDONS:
        folder = _entry_state(root / addon, directory=True) if local_root else root_state
        saved = _entry_state(personal_file(character, addon), directory=False)
        entries.append(AddonEvidence(addon, folder, saved))
    return AddonScope(tuple(entries), local_root)
