"""One OpenAI credential per Windows user, never a project/JSON secret."""
from __future__ import annotations

import ctypes as C
import os
import re
from dataclasses import dataclass, field

TARGET = "RPTextStudio/OpenAI"
GENERIC = 1
LOCAL_MACHINE = 2
NOT_FOUND = 1168
MAX_KEY = 512


class CredentialError(ValueError):
    """Sanitized local error; never contains credential content."""

    def __init__(self, message, code=None):
        super().__init__(message)
        self.code = code


def validate_key(value: str) -> str:
    if type(value) is not str or not re.fullmatch(r"[!-~]{1,512}", value.strip()):
        raise CredentialError("Bitte einen gültigen OpenAI API-Key eingeben.")
    return value.strip()


class _FILETIME(C.Structure):
    _fields_ = [("low", C.c_uint32), ("high", C.c_uint32)]


class _CREDENTIAL(C.Structure):
    _fields_ = [
        ("Flags", C.c_uint32), ("Type", C.c_uint32),
        ("TargetName", C.c_wchar_p), ("Comment", C.c_wchar_p),
        ("LastWritten", _FILETIME), ("CredentialBlobSize", C.c_uint32),
        ("CredentialBlob", C.POINTER(C.c_ubyte)), ("Persist", C.c_uint32),
        ("AttributeCount", C.c_uint32), ("Attributes", C.c_void_p),
        ("TargetAlias", C.c_wchar_p), ("UserName", C.c_wchar_p),
    ]


_PCREDENTIAL = C.POINTER(_CREDENTIAL)


class WindowsCredentialStore:
    """Use WinCred generic credentials, local-machine persistence, current user.

    No secret-file fallback. Test injection uses a distinct target/API; normal
    application code always uses TARGET. WinCred is not isolation from other
    programs already running as the same Windows account.
    """
    def __init__(self, target=TARGET, *, api=None, last_error=None):
        self.target = target
        self.api = api
        self.last_error = last_error
        if self.api is None and os.name == "nt":
            try:
                self.api = C.WinDLL("Advapi32.dll", use_last_error=True)
                self.api.CredReadW.argtypes = [C.c_wchar_p, C.c_uint32, C.c_uint32, C.POINTER(_PCREDENTIAL)]
                self.api.CredReadW.restype = C.c_int
                self.api.CredWriteW.argtypes = [_PCREDENTIAL, C.c_uint32]
                self.api.CredWriteW.restype = C.c_int
                self.api.CredDeleteW.argtypes = [C.c_wchar_p, C.c_uint32, C.c_uint32]
                self.api.CredDeleteW.restype = C.c_int
                self.api.CredFree.argtypes = [C.c_void_p]
                self.api.CredFree.restype = None
                self.last_error = C.get_last_error
            except (OSError, AttributeError):
                self.api = None

    @property
    def available(self):
        return self.api is not None

    def _require(self):
        if not self.available:
            raise CredentialError("Windows-Anmeldeinformationsverwaltung nicht verfügbar.")

    def _error(self, verb, code):
        return CredentialError(f"Windows-Anmeldeinformationsverwaltung: {verb} fehlgeschlagen (Code {code}).", code)

    def read(self) -> str | None:
        self._require()
        result = _PCREDENTIAL()
        if not self.api.CredReadW(self.target, GENERIC, 0, C.byref(result)):
            code = self.last_error()
            if code == NOT_FOUND:
                return None
            raise self._error("Lesen", code)
        try:
            if not result:
                raise CredentialError("Windows-Anmeldeinformation ist ungültig.")
            credential = result.contents
            if (credential.Type != GENERIC or credential.Persist != LOCAL_MACHINE
                    or not 1 <= credential.CredentialBlobSize <= MAX_KEY
                    or not credential.CredentialBlob):
                raise CredentialError("Windows-Anmeldeinformation ist ungültig.")
            try:
                return validate_key(C.string_at(credential.CredentialBlob, credential.CredentialBlobSize).decode("ascii"))
            except UnicodeError:
                raise CredentialError("Windows-Anmeldeinformation ist ungültig.") from None
        finally:
            if result:
                self.api.CredFree(result)

    def write(self, key: str):
        self._require()
        data = bytearray(validate_key(key), "ascii")
        blob = (C.c_ubyte * len(data)).from_buffer(data)
        credential = _CREDENTIAL()
        credential.Type = GENERIC
        credential.TargetName = self.target
        credential.Comment = "RPTextStudio: OpenAI API-Key"
        credential.CredentialBlobSize = len(data)
        credential.CredentialBlob = C.cast(blob, C.POINTER(C.c_ubyte))
        credential.Persist = LOCAL_MACHINE
        credential.UserName = "OpenAI"
        try:
            if not self.api.CredWriteW(C.byref(credential), 0):
                raise self._error("Speichern", self.last_error())
        finally:
            # Best effort for this temporary native buffer; Python/Qt strings
            # and OS memory cannot be guaranteed to be securely erased.
            C.memset(blob, 0, len(data))

    def delete(self):
        self._require()
        if not self.api.CredDeleteW(self.target, GENERIC, 0):
            code = self.last_error()
            if code != NOT_FOUND:
                raise self._error("Löschen", code)


@dataclass(frozen=True)
class KeyState:
    key: str = field(repr=False)
    source: str = "none"
    saved: bool | None = False
    error: str = ""


class CredentialService:
    def __init__(self, store=None, env=None):
        self.store = store if store is not None else WindowsCredentialStore()
        self.env = env if env is not None else os.environ
        self._session = ""

    def state(self) -> KeyState:
        saved = None
        error = ""
        if self.store.available:
            try:
                saved = self.store.read()
            except CredentialError as exc:
                error = str(exc)
        stored = bool(saved) if self.store.available and not error else None
        if self._session:
            return KeyState(self._session, "session", stored, error)
        if saved:
            return KeyState(saved, "windows", True)
        value = self.env.get("OPENAI_API_KEY", "")
        if value:
            try:
                return KeyState(validate_key(value), "environment", stored, error)
            except CredentialError:
                error = error or "OPENAI_API_KEY enthält keinen gültigen Schlüssel."
        return KeyState("", "none", stored, error)

    def use_for_session(self, key: str):
        self._session = validate_key(key)

    def persist(self, key: str):
        key = validate_key(key)
        self.store.write(key)
        # Read-back: never assert success if the protected store did not
        # return the value just written. No fallback to a plain file.
        if self.store.read() != key:
            raise CredentialError("Speicherprüfung fehlgeschlagen; Windows-Eintrag prüfen.")
        self._session = ""

    def forget(self):
        if self.store.available:
            self.store.delete()
        self._session = ""


_service = None


def credentials() -> CredentialService:
    global _service
    if _service is None:
        _service = CredentialService()
    return _service
