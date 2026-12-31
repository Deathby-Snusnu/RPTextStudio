"""Read-only local backup inventory; actual recovery uses prepare_restore."""
from dataclasses import dataclass

from character_text_transfer import list_backups
from character_texts import CharacterDataError, _safe_path, personal_file


@dataclass(frozen=True)
class BackupEntry:
    name: str
    size: int
    modified_ns: int
    changed_ns: int
    device: int
    inode: int


def inspect_backups(character, addon):
    """List only existing, bounded-directory, unlinked RPTextStudio backups.

    Metadata is an indication of a changed list, not a validation of backup
    contents. The existing recovery plan validates and rechecks the bytes.
    """
    folder = personal_file(character, addon).parent
    entries = []
    for name in list_backups(character, addon):
        path = folder / name
        if not _safe_path(path, directory=False):
            raise CharacterDataError("Sicherungsbestand wurde geändert. Bitte neu einlesen.")
        stat = path.stat()
        entries.append(BackupEntry(name, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns,
                                   stat.st_dev, stat.st_ino))
    return tuple(entries)
