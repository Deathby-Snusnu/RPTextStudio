"""Maintainer key generation and package signing: no production keys or network."""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app_build_info import APP_VERSION
from sign_update import (generate_key, load_private, public_hex, sign_package, SOURCE_ROOT,
                         check_signing_checkout, _password)
from update_trust import MANIFEST_NAME, SIGNATURE_NAME, UpdateTrustError, verify_manifest, verify_installer

COMMIT = "a" * 40
PASSWORD = b"test-only-passphrase"
CONTENT = b"MZ-example-installer"


class SigningTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.package = self.root / "package"
        self.package.mkdir()
        self.installer = self.package / f"RPTextStudio-Setup-{APP_VERSION}.exe"
        self.installer.write_bytes(CONTENT)
        (self.package / "build_info.json").write_text(json.dumps({"version": APP_VERSION, "commit": COMMIT}))
        (self.package / "SHA256SUMS.txt").write_text(f"{hashlib.sha256(CONTENT).hexdigest()}  {self.installer.name}\n")
        self.output = self.root / "signed"
        self.key = Ed25519PrivateKey.generate()
        self.keys = (public_hex(self.key),)

    def test_encrypted_key_roundtrip_and_no_overwrite(self):
        path = self.root / "key.pem"
        pub = generate_key(path, PASSWORD)
        original = path.read_bytes()
        self.assertTrue(original.startswith(b"-----BEGIN ENCRYPTED PRIVATE KEY-----"))
        self.assertEqual(public_hex(load_private(path, PASSWORD)), pub)
        with self.assertRaises(UpdateTrustError):
            load_private(path, b"wrong")
        with self.assertRaises(FileExistsError):
            generate_key(path, PASSWORD)
        self.assertEqual(path.read_bytes(), original)

    def test_private_key_cannot_be_written_to_project(self):
        with self.assertRaises(UpdateTrustError):
            generate_key(SOURCE_ROOT / "do-not-create.pem", PASSWORD)
        self.assertFalse((SOURCE_ROOT / "do-not-create.pem").exists())
        with self.assertRaises(UpdateTrustError):
            generate_key(self.root / "empty.pem", b"")

    def test_signing_preserves_verified_ci_package(self):
        m, s = sign_package(self.package, self.output, APP_VERSION, COMMIT, self.key, keys_hex=self.keys)
        result = verify_manifest(m.read_bytes(), s.read_bytes(), expected_version=APP_VERSION,
                                 expected_commit=COMMIT, installed_version="0.0.0", keys_hex=self.keys)
        verify_installer(self.installer, result)
        self.assertEqual({p.name for p in self.output.iterdir()}, {MANIFEST_NAME, SIGNATURE_NAME})
        self.assertEqual(len(list(self.package.iterdir())), 3)
        with self.assertRaises(FileExistsError):
            sign_package(self.package, self.output, APP_VERSION, COMMIT, self.key, keys_hex=self.keys)

    def test_unpinned_key_or_tampered_ci_package_fails_before_output(self):
        with self.assertRaises(UpdateTrustError):
            sign_package(self.package, self.output, APP_VERSION, COMMIT, self.key, keys_hex=())
        self.installer.write_bytes(CONTENT + b"!")
        with self.assertRaises((ValueError, UpdateTrustError)):
            sign_package(self.package, self.output, APP_VERSION, COMMIT, self.key, keys_hex=self.keys)
        self.assertFalse(self.output.exists())

    def test_checkout_must_match_and_be_clean(self):
        from types import SimpleNamespace
        for head, dirty, ok in ((COMMIT, "", True), ("b" * 40, "", False),
                                (COMMIT, " M main.py", False), (COMMIT, "?? cryptography/__init__.py", False)):
            with self.subTest(head=head, dirty=dirty), patch("sign_update.subprocess.run", side_effect=[
                    SimpleNamespace(stdout=head + "\n"), SimpleNamespace(stdout=dirty)]):
                if ok:
                    check_signing_checkout(COMMIT)
                else:
                    with self.assertRaises(UpdateTrustError):
                        check_signing_checkout(COMMIT)

    def test_password_never_reads_from_noninteractive_stdin(self):
        for stdin in (None, Mock(isatty=Mock(return_value=False))):
            with self.subTest(stdin=stdin), patch("sign_update.sys.stdin", stdin), \
                    patch("sign_update.getpass.getpass") as read_password:
                with self.assertRaisesRegex(UpdateTrustError, "interaktiven Terminal"):
                    _password("Passphrase: ")
                read_password.assert_not_called()

    def test_password_reads_hidden_input_in_interactive_terminal(self):
        with patch("sign_update.sys.stdin", Mock(isatty=Mock(return_value=True))), \
                patch("sign_update.getpass.getpass", return_value="test-only-passphrase") as read_password:
            self.assertEqual(_password("Passphrase: "), PASSWORD)
            read_password.assert_called_once_with("Passphrase: ")

    @unittest.skipUnless(shutil.which("git"), "git is required")
    def test_cli_checks_checkout_before_importing_untracked_code(self):
        repo = self.root / "checkout"
        repo.mkdir()
        for path in SOURCE_ROOT.glob("*.py"):
            shutil.copy2(path, repo / path.name)
        shutil.copy2(SOURCE_ROOT / ".gitignore", repo / ".gitignore")

        def git(*args):
            return subprocess.run(["git", "-C", str(repo), *args], check=True,
                                  capture_output=True, text=True, timeout=30).stdout.strip()

        git("init")
        git("add", "*.py", ".gitignore")
        git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
            "commit", "-m", "test checkout")
        commit = git("rev-parse", "HEAD")
        marker = self.root / "imported"
        fake = repo / "cryptography"
        fake.mkdir()
        (fake / "__init__.py").write_text(f"open({str(marker)!r}, 'w').close()\n")
        commands = [
            [sys.executable, "-I", str(repo / "sign_update.py"), "sign",
             "--private-key", str(self.root / "key"), "--package", str(self.package),
             "--output", str(self.output), "--version", APP_VERSION, "--commit", commit],
            [sys.executable, "-I", str(repo / "sign_update.py"), "generate-key",
             "--private-key", str(self.root / "key")],
        ]

        def assert_blocked():
            for command in commands:
                with self.subTest(action=command[3]):
                    result = subprocess.run(command, input="", capture_output=True, text=True,
                                            cwd=repo, timeout=60)
                    self.assertEqual(result.returncode, 1)
                    self.assertIn("sauberen Checkout", result.stderr)
                    self.assertFalse(marker.exists())
                    self.assertFalse((self.root / "key").exists())

        assert_blocked()

        shutil.rmtree(fake)
        with (repo / "release_package.py").open("a") as stream:
            stream.write(f"\nopen({str(marker)!r}, 'w').close()\n")
        assert_blocked()
        git("checkout", "--", "release_package.py")

        fake.mkdir()
        (fake / "__init__.py").write_text(f"open({str(marker)!r}, 'w').close()\n")
        (repo / ".git" / "info" / "exclude").write_text("cryptography/\n")
        assert_blocked()

        shutil.rmtree(fake)
        cache = repo / "__pycache__"
        cache.mkdir()
        (cache / "release_package.cpython-312.pyc").write_bytes(b"unverified cache")
        assert_blocked()
        shutil.rmtree(cache)

        for command in commands:
            with self.subTest(action=command[3], clean=True):
                result = subprocess.run(command, input="", capture_output=True, text=True,
                                            cwd=repo, timeout=60)
                self.assertEqual(result.returncode, 1)
                self.assertNotIn("sauberen Checkout", result.stderr)
                self.assertIn("interaktiven Terminal", result.stderr)
                self.assertFalse(cache.exists())
                self.assertFalse(marker.exists())
                self.assertFalse((self.root / "key").exists())
                self.assertFalse(self.output.exists())

        result = subprocess.run([sys.executable, str(repo / "sign_update.py"), "sign"],
                                capture_output=True, text=True, cwd=repo, timeout=60)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Option -I", result.stderr)
        self.assertFalse(marker.exists())

    def test_wrong_commit_rejected(self):
        with self.assertRaises(ValueError):
            sign_package(self.package, self.output, APP_VERSION, "b" * 40, self.key, keys_hex=self.keys)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
