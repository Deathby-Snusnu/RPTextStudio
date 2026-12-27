"""Cryptographic regressions with freshly generated, test-only Ed25519 keys."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from update_trust import (InstallerManifest, UpdateTrustError, installer_name,
                          manifest_bytes, trust_configured, verify_installer, verify_manifest)

VERSION = "2.6.2"
COMMIT = "a" * 40
EXE = b"MZ-original-test-executable-bytes"


class TrustTests(unittest.TestCase):
    def setUp(self):
        self.key = Ed25519PrivateKey.generate()
        self.public = self.key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()
        self.keys = (self.public,)
        self.manifest = InstallerManifest(VERSION, COMMIT, len(EXE), hashlib.sha256(EXE).hexdigest())
        self.raw = manifest_bytes(self.manifest)
        self.sig = self.key.sign(self.raw)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / self.manifest.name
        self.path.write_bytes(EXE)

    def verify(self, raw=None, sig=None, **kw):
        args = {"expected_version": VERSION, "expected_commit": COMMIT,
                "installed_version": "2.6.1", "keys_hex": self.keys}
        args.update(kw)
        return verify_manifest(self.raw if raw is None else raw, self.sig if sig is None else sig, **args)

    def test_valid_independent_signature_and_installer(self):
        self.assertEqual(self.verify(), self.manifest)
        verify_installer(self.path, self.manifest)

    def test_missing_trust_root_rejects_all(self):
        with self.assertRaises(UpdateTrustError):
            self.verify(keys_hex=())
        # The repository intentionally ships no production public key yet.
        from unittest.mock import patch
        with patch("update_trust.TRUSTED_PUBLIC_KEYS_HEX", ()):
            self.assertFalse(trust_configured())

    def test_production_public_key_configuration_is_well_formed_or_empty(self):
        from trusted_update_keys import TRUSTED_PUBLIC_KEYS_HEX
        self.assertIsInstance(TRUSTED_PUBLIC_KEYS_HEX, tuple)
        if TRUSTED_PUBLIC_KEYS_HEX:
            self.assertTrue(trust_configured())

    def test_wrong_and_malformed_public_key_rejected(self):
        another = Ed25519PrivateKey.generate().public_key().public_bytes_raw().hex()
        for keys in ((another,), ("malformed",), (self.public, self.public)):
            with self.subTest(keys=keys):
                with self.assertRaises(UpdateTrustError):
                    self.verify(keys_hex=keys)
        self.assertEqual(self.verify(keys_hex=(another, self.public)), self.manifest)

    def test_manifest_tamper_and_invalid_signature(self):
        for raw, sig in ((self.raw.replace(b"2.6.2", b"2.6.3"), self.sig),
                         (self.raw, b"x" * 64), (self.raw, self.sig[:-1]),
                         (self.raw + b"\n", self.sig)):
            with self.subTest(raw=raw):
                with self.assertRaises(UpdateTrustError):
                    self.verify(raw, sig)

    def test_even_correctly_signed_wrong_metadata_rejected(self):
        for mutation in ({"repository": "Other/Repo"}, {"version": "2.6.3"},
                         {"commit": "b" * 40}, {"schema": True},
                         {"installer": {"name": "../Setup.exe", "size": len(EXE), "sha256": self.manifest.sha256}},
                         {"installer": {"name": self.manifest.name, "size": True, "sha256": self.manifest.sha256}},
                         {"installer": {"name": self.manifest.name, "size": len(EXE), "sha256": "z"*64}},
                         {"extra": "unexpected"}):
            data = json.loads(self.raw)
            data.update(mutation)
            raw = (json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode()
            with self.subTest(mutation=mutation):
                with self.assertRaises(UpdateTrustError):
                    self.verify(raw, self.key.sign(raw))

    def test_signed_duplicate_and_noncanonical_json_rejected(self):
        for raw in (self.raw.replace(b'"schema":1', b'"schema":1,"schema":1'),
                    b" " + self.raw, b"[" * 2000, b"{}"):
            with self.subTest(raw=raw[:80]):
                with self.assertRaises(UpdateTrustError):
                    self.verify(raw, self.key.sign(raw))

    def test_wrong_release_commit_or_downgrade(self):
        for args in ({"expected_commit": "b" * 40}, {"expected_version": "2.6.3"},
                     {"installed_version": VERSION}, {"installed_version": "2.10.0"}):
            with self.subTest(args=args):
                with self.assertRaises(UpdateTrustError):
                    self.verify(**args)

    def test_installer_hash_and_size_mismatch(self):
        for content in (EXE[:-1], EXE + b"!", EXE[:-1] + b"!", b"ZZ" + EXE[2:]):
            self.path.write_bytes(content)
            with self.subTest(content=content):
                with self.assertRaises(UpdateTrustError):
                    verify_installer(self.path, self.manifest)

    def test_wrong_filename_and_links_rejected(self):
        wrong = self.path.with_name("wrong.exe")
        wrong.write_bytes(EXE)
        with self.assertRaises(UpdateTrustError):
            verify_installer(wrong, self.manifest)
        self.path.unlink()
        try:
            self.path.symlink_to(wrong)
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks not available")
        with self.assertRaises(UpdateTrustError):
            verify_installer(self.path, self.manifest)

    def test_hardlink_rejected(self):
        import os
        wrong = self.path.with_name("hardlink.exe")
        try:
            os.link(self.path, wrong)
        except (OSError, NotImplementedError):
            self.skipTest("Hardlinks not available")
        with self.assertRaises(UpdateTrustError):
            verify_installer(self.path, self.manifest)

    def test_invalid_installer_filename(self):
        for v in ("../../2.6.2", "2.6.2-beta", "2.6.2\n"):
            with self.assertRaises(UpdateTrustError):
                installer_name(v)


if __name__ == "__main__":
    unittest.main()
