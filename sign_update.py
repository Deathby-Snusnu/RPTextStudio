"""Maintainer-only offline signing. Never publishes a release or uploads a key."""
from __future__ import annotations

import sys

if __name__ == "__main__" and not sys.flags.isolated:
    print("Abgebrochen: Das Signierwerkzeug mit Python-Option -I starten.", file=sys.stderr)
    raise SystemExit(1)

if __name__ == "__main__":
    sys.dont_write_bytecode = True

import argparse
import getpass
import os
from pathlib import Path
import subprocess
import warnings

SOURCE_ROOT = Path(__file__).resolve().parent


def _arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    generate = sub.add_parser("generate-key")
    generate.add_argument("--private-key", type=Path, required=True)
    sign = sub.add_parser("sign")
    sign.add_argument("--private-key", type=Path, required=True)
    sign.add_argument("--package", type=Path, required=True)
    sign.add_argument("--output", type=Path, required=True)
    sign.add_argument("--version", required=True)
    sign.add_argument("--commit", required=True)
    return parser.parse_args()


def _checkout_error(commit: str | None) -> str | None:
    try:
        head = subprocess.run(["git", "-C", str(SOURCE_ROOT), "rev-parse", "HEAD"],
                              check=True, capture_output=True, text=True, timeout=15).stdout.strip()
        status = subprocess.run(["git", "-C", str(SOURCE_ROOT), "status", "--porcelain",
                                 "--untracked-files=all", "--ignored=matching"],
                                check=True, capture_output=True, text=True, timeout=15).stdout
        if (commit is not None and head != commit) or status.strip():
            return "Einen sauberen Checkout verwenden; zum Signieren den genauen Release-Commit."
    except (OSError, subprocess.SubprocessError):
        return "Git-Checkout konnte nicht überprüft werden."
    return None


if __name__ == "__main__":
    _cli_args = _arguments()
    _error = _checkout_error(_cli_args.commit if _cli_args.action == "sign" else None)
    if _error:
        print(f"Abgebrochen: {_error}", file=sys.stderr)
        raise SystemExit(1)

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

if __name__ == "__main__":
    sys.path.insert(0, str(SOURCE_ROOT))

from release_package import verify_package
from trusted_update_keys import TRUSTED_PUBLIC_KEYS_HEX
from update_trust import (InstallerManifest, MANIFEST_NAME, SIGNATURE_NAME,
                          UpdateTrustError, check_directory, installer_digest, installer_name,
                          manifest_bytes, read_regular, verify_manifest)

def _private_path(path: Path) -> Path:
    # Private keys must stay outside the source tree, even when using a linked path.
    path = path.expanduser().absolute()
    resolved = path.resolve()
    if resolved.is_relative_to(SOURCE_ROOT) or path.is_relative_to(SOURCE_ROOT):
        raise UpdateTrustError("Privaten Schlüssel außerhalb des Projektordners aufbewahren.")
    if path.is_symlink() or path != resolved:
        raise UpdateTrustError("Für den privaten Schlüssel einen direkten, unverlinkten Pfad verwenden.")
    return resolved


def public_hex(key: Ed25519PrivateKey) -> str:
    return key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()


def generate_key(path: Path, passphrase: bytes) -> str:
    path = _private_path(path)
    if not isinstance(passphrase, bytes) or not passphrase:
        raise UpdateTrustError("Ein verschlüsselter privater Schlüssel benötigt eine Passphrase.")
    key = Ed25519PrivateKey.generate()
    data = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                             serialization.BestAvailableEncryption(passphrase))
    # Refuse overwrites. Windows inherits local directory ACLs; the PEM is encrypted.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return public_hex(key)


def load_private(path: Path, passphrase: bytes) -> Ed25519PrivateKey:
    path = _private_path(path)
    if not passphrase:
        raise UpdateTrustError("Passphrase erforderlich.")
    try:
        with path.open("rb") as stream:
            data = stream.read(8193)
        if len(data) > 8192 or not data.startswith(b"-----BEGIN ENCRYPTED PRIVATE KEY-----"):
            raise ValueError
        key = serialization.load_pem_private_key(data, password=passphrase)
        if not isinstance(key, Ed25519PrivateKey):
            raise TypeError
        return key
    except (OSError, ValueError, TypeError):
        raise UpdateTrustError("Verschlüsselter Ed25519-Schlüssel konnte nicht geöffnet werden.") from None


def sign_package(package: Path, output: Path, version: str, commit: str,
                 private_key: Ed25519PrivateKey,
                 *, keys_hex: tuple[str, ...] | None = None) -> tuple[Path, Path]:
    """Sign the exact verified CI installer; output only manifest and signature."""
    keys = TRUSTED_PUBLIC_KEYS_HEX if keys_hex is None else keys_hex
    if public_hex(private_key) not in keys:
        raise UpdateTrustError("Öffentlicher Schlüssel ist nicht im RPTextStudio-Quellstand hinterlegt.")
    check_directory(package)
    # Bound small metadata reads before the existing package verifier; the
    # expected executable must also be a regular, bounded Windows file.
    read_regular(package / "build_info.json", 16 * 1024)
    read_regular(package / "SHA256SUMS.txt", 4096)
    installer_digest(package / installer_name(version))
    installer, _, checksum = verify_package(package, version, commit)
    size, digest = installer_digest(installer)
    if read_regular(checksum, 4096).decode("ascii").splitlines() != [f"{digest}  {installer.name}"]:
        raise UpdateTrustError("Installer ist nach der ersten Paketprüfung verändert worden.")
    manifest = InstallerManifest(version, commit, size, digest)
    raw = manifest_bytes(manifest)
    signature = private_key.sign(raw)
    # Self-check the signed result with the configured key and schema.
    verify_manifest(raw, signature, expected_version=version, expected_commit=commit,
                    installed_version="0.0.0", keys_hex=keys)
    # New directory only; the verified three-file CI package remains untouched.
    if output.resolve().is_relative_to(package.resolve()):
        raise UpdateTrustError("Signaturausgabe muss außerhalb des CI-Pakets liegen.")
    output.mkdir(parents=False, exist_ok=False)
    m, s = output / MANIFEST_NAME, output / SIGNATURE_NAME
    try:
        with m.open("xb") as stream:
            stream.write(raw)
        with s.open("xb") as stream:
            stream.write(signature)
    except BaseException:
        for path in (m, s):
            path.unlink(missing_ok=True)
        output.rmdir()
        raise
    return m, s


def check_signing_checkout(commit: str) -> None:
    error = _checkout_error(commit)
    if error:
        raise UpdateTrustError(error)


def _password(prompt: str) -> bytes:
    # Windows getpass uses the console even when stdin is redirected and can
    # wait indefinitely in CI. Require an interactive terminal on all platforms.
    if sys.stdin is None or not sys.stdin.isatty():
        raise UpdateTrustError("Passphrase nur in einem interaktiven Terminal eingeben.")
    # Do not silently fall back to echoing a private-key passphrase.
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        return getpass.getpass(prompt).encode("utf-8")


def main(args=None) -> int:
    if args is None:
        args = _arguments()
    try:
        if args.action == "sign":
            check_signing_checkout(args.commit)
        password = _password("Passphrase für den privaten Schlüssel: ")
        if args.action == "generate-key":
            if password != _password("Passphrase wiederholen: "):
                raise UpdateTrustError("Passphrasen stimmen nicht überein.")
            key = generate_key(args.private_key, password)
            print("Nur diesen öffentlichen Schlüssel in trusted_update_keys.py übernehmen:")
            print(key)
            print("Privater Schlüssel bleibt verschlüsselt auf deinem Rechner.")
        else:
            key = load_private(args.private_key, password)
            m, s = sign_package(args.package, args.output, args.version, args.commit, key)
            print(f"Signiert: {m.name}, {s.name}. Nur diese beiden Zusatzdateien zum Release-Entwurf hochladen.")
        return 0
    except UpdateTrustError as exc:
        print(f"Abgebrochen: {exc}", file=sys.stderr)
        return 1
    except (OSError, ValueError, getpass.GetPassWarning, KeyboardInterrupt, EOFError):
        # No raw OS/cryptography exception and no secret/path in output.
        print("Abgebrochen: Schlüssel-/Paketprüfung oder Dateizugriff fehlgeschlagen. Keine Veröffentlichung.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(_cli_args))
