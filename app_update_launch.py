"""Windows-only handoff of a staged, independently signed app update.

This module never downloads updates. The GUI must obtain explicit consent and
finish its normal shutdown before the single launch entry point is called.
"""
from __future__ import annotations

from contextlib import ExitStack, contextmanager
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from app_updates import startup_check_supported
from app_update_download import StagedUpdate, verify_staged
from update_trust import (MANIFEST_NAME, SIGNATURE_NAME, UpdateTrustError,
                          check_directory, installer_name, trust_configured)

APP_MUTEX_NAME = r"Local\RPTextStudio-6BF877BA-7792-41B3-BB0B-B19CAB845B7D-Running"
STAGE_PREFIX = "RPTextStudio-update-"
SETUP_ARGS = ("/NOCLOSEAPPLICATIONS", "/NORESTARTAPPLICATIONS", "/NORESTART")
_INVALID_HANDLE = ctypes.c_void_p(-1).value


def _kernel32():
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                   ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    kernel.CreateMutexW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    kernel.SetDllDirectoryW.argtypes = [wintypes.LPCWSTR]
    kernel.SetDllDirectoryW.restype = wintypes.BOOL
    return kernel


@contextmanager
def running_app_mutex():
    """Each frozen Windows instance holds a reference until its UI exits.

    This is not a single-instance lock. Inno Setup's AppMutex checks that all
    such instances have closed; it will never be instructed to force-close them.
    """
    if not startup_check_supported():
        yield
        return
    try:
        kernel = _kernel32()
        handle = kernel.CreateMutexW(None, False, APP_MUTEX_NAME)
        if not handle:
            raise OSError("mutex")
    except (OSError, AttributeError):
        raise UpdateTrustError("Windows-Anwendungsschutz konnte nicht eingerichtet werden.") from None
    try:
        yield
    finally:
        kernel.CloseHandle(handle)


def _validated_directory(staged: StagedUpdate) -> Path:
    """Only our own unique direct child of the resolved OS temp directory."""
    try:
        root = Path(tempfile.gettempdir()).resolve(strict=True)
        directory = staged.directory
        if (not directory.is_absolute() or directory.parent != root
                or not directory.name.startswith(STAGE_PREFIX)
                or len(directory.name) <= len(STAGE_PREFIX)
                or directory.resolve(strict=True) != directory):
            raise UpdateTrustError("Update liegt nicht im vorgesehenen temporären Verzeichnis.")
        check_directory(root)
        check_directory(directory)
        return directory
    except (OSError, RuntimeError) as exc:
        if isinstance(exc, UpdateTrustError):
            raise
        raise UpdateTrustError("Temporäres Update-Verzeichnis ist nicht verfügbar.") from None


def discard_staged(staged: StagedUpdate | None) -> bool:
    """Remove only the three known files of a discarded staged package.

    No recursive deletion and no deletion through directory links. If another
    file or an OS lock prevents cleanup, leave the temp directory untouched
    beyond the known direct files. Never execute it.
    """
    if staged is None:
        return True
    try:
        directory = _validated_directory(staged)
        names = (MANIFEST_NAME, SIGNATURE_NAME, installer_name(staged.version))
        for name in names:
            (directory / name).unlink(missing_ok=True)
        directory.rmdir()
        return True
    except (OSError, UpdateTrustError):
        return False


@contextmanager
def _lock_path(path: Path, *, directory: bool = False):
    """Keep the Windows file/directory identity from being renamed or replaced.

    Files deny write and delete sharing, but allow the verifier and the Windows
    executable loader to read. Directories deny delete/rename sharing. The
    reparse-point flag opens a link itself, never its target; the subsequent
    full verification rejects links and reparse points.
    """
    kernel = _kernel32()
    GENERIC_READ = 0x80000000
    FILE_SHARE_READ = 1
    FILE_SHARE_WRITE = 2
    OPEN_EXISTING = 3
    FILE_FLAG_OPEN_REPARSE_POINT = 0x00200000
    FILE_FLAG_BACKUP_SEMANTICS = 0x02000000
    access = GENERIC_READ
    share = FILE_SHARE_READ | (FILE_SHARE_WRITE if directory else 0)
    flags = FILE_FLAG_OPEN_REPARSE_POINT | (FILE_FLAG_BACKUP_SEMANTICS if directory else 0)
    handle = kernel.CreateFileW(str(path), access, share, None, OPEN_EXISTING, flags, None)
    if handle is None or handle == _INVALID_HANDLE:
        raise UpdateTrustError("Update-Datei konnte nicht exklusiv gegen Änderungen geschützt werden.")
    try:
        yield
    finally:
        kernel.CloseHandle(handle)


@contextmanager
def _locked_staging(staged: StagedUpdate):
    directory = _validated_directory(staged)
    with ExitStack() as stack:
        stack.enter_context(_lock_path(directory.parent, directory=True))
        stack.enter_context(_lock_path(directory, directory=True))
        for name in (MANIFEST_NAME, SIGNATURE_NAME, installer_name(staged.version)):
            stack.enter_context(_lock_path(directory / name))
        # Verify the path again after acquiring all handles.
        _validated_directory(staged)
        yield


def _installer_environment() -> dict[str, str]:
    env = dict(os.environ)
    # Setup does not need application credentials or PyInstaller bootloader
    # state; let a normally started installed application read its own config.
    secrets = {"GH_TOKEN", "GITHUB_TOKEN", "OPENAI_API_KEY", "OPENAI_ORG_ID",
               "OPENAI_PROJECT_ID", "OLLAMA_API_KEY"}
    for key in list(env):
        if key.upper() in secrets or key.upper().startswith("_PYI_"):
            del env[key]
    bundle = getattr(sys, "_MEIPASS", None)
    if bundle:
        bundle = os.path.normcase(os.path.abspath(bundle))
        path_key = next((key for key in env if key.upper() == "PATH"), None)
        if path_key:
            kept = []
            for entry in env[path_key].split(os.pathsep):
                if not entry:
                    continue
                try:
                    candidate = os.path.normcase(os.path.abspath(os.path.expandvars(entry.strip('"'))))
                    inside = os.path.commonpath((bundle, candidate)) == bundle
                except ValueError:
                    inside = False
                if not inside:
                    kept.append(entry)
            env[path_key] = os.pathsep.join(kept)
    return env


@contextmanager
def _external_dll_search():
    """Restore standard Windows DLL search for the external installer."""
    kernel = _kernel32()
    if not kernel.SetDllDirectoryW(None):
        raise UpdateTrustError("Windows-DLL-Suchpfad konnte nicht für das Setup vorbereitet werden.")
    try:
        yield
    finally:
        bundle = getattr(sys, "_MEIPASS", None)
        if bundle:
            kernel.SetDllDirectoryW(str(bundle))


def launch_verified_installer(staged: StagedUpdate) -> None:
    """Call only after explicit approval and exit from the main Qt event loop.

    Reverify every staged file under Windows sharing locks, with the embedded
    public keys and actual running APP_VERSION. Hold the executable lock until
    CreateProcess has returned. No shell, overrides of the trust root, silent
    installation, forced application closure, or reboot.
    """
    if not startup_check_supported():
        raise UpdateTrustError("Installer-Start ist nur in der gebauten Windows-App verfügbar.")
    if not trust_configured():
        raise UpdateTrustError("Kein vertrauenswürdiger Update-Prüfschlüssel eingerichtet.")
    try:
        with _locked_staging(staged):
            verify_staged(staged)
            path = str(staged.installer)
            with _external_dll_search():
                subprocess.Popen([path, *SETUP_ARGS], executable=path, shell=False,
                                 cwd=str(staged.directory), env=_installer_environment(),
                                 close_fds=True)
    except UpdateTrustError:
        raise
    except (OSError, ValueError, AttributeError):
        raise UpdateTrustError("Windows-Installer konnte nicht sicher gestartet werden.") from None
