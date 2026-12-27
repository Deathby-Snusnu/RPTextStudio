"""Network-free launch policy; native Windows sharing tests never run a setup."""
from contextlib import contextmanager, nullcontext
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app_update_download import StagedUpdate
import app_update_launch as launch
from update_trust import (InstallerManifest, MANIFEST_NAME, SIGNATURE_NAME,
                          UpdateTrustError, manifest_bytes)

VERSION = "2.7.0"
COMMIT = "a" * 40
EXE = b"MZ-benign-test-file-not-a-real-application"


class LaunchTests(unittest.TestCase):
    def setUp(self):
        directory = Path(tempfile.mkdtemp(prefix=launch.STAGE_PREFIX)).resolve()
        self.addCleanup(shutil.rmtree, directory, True)
        self.staged = StagedUpdate(directory, VERSION, COMMIT)
        self.key = Ed25519PrivateKey.generate()
        self.keys = (self.key.public_key().public_bytes_raw().hex(),)
        raw = manifest_bytes(InstallerManifest(VERSION, COMMIT, len(EXE), hashlib.sha256(EXE).hexdigest()))
        (directory / MANIFEST_NAME).write_bytes(raw)
        (directory / SIGNATURE_NAME).write_bytes(self.key.sign(raw))
        self.staged.installer.write_bytes(EXE)

    def test_platform_and_unconfigured_trust_prevent_launch(self):
        with patch.object(launch, "startup_check_supported", return_value=False), \
             patch.object(launch.subprocess, "Popen") as process:
            with self.assertRaises(UpdateTrustError):
                launch.launch_verified_installer(self.staged)
            process.assert_not_called()
        with patch.object(launch, "startup_check_supported", return_value=True), \
             patch.object(launch, "trust_configured", return_value=False), \
             patch.object(launch.subprocess, "Popen") as process:
            with self.assertRaises(UpdateTrustError):
                launch.launch_verified_installer(self.staged)
            process.assert_not_called()

    def test_final_verification_inside_lock_before_createprocess(self):
        calls = []
        @contextmanager
        def lock(_stage):
            calls.append("lock")
            yield
            calls.append("unlock")

        @contextmanager
        def dll_search():
            calls.append("dll")
            yield
            calls.append("restore")

        real_verify = launch.verify_staged
        def verify(staged):
            calls.append("verify")
            return real_verify(staged, keys_hex=self.keys)

        def spawn(*args, **kwargs):
            calls.append("spawn")
            self.assertEqual(args[0], [str(self.staged.installer), *launch.SETUP_ARGS])
            self.assertEqual(kwargs["executable"], str(self.staged.installer))
            self.assertFalse(kwargs["shell"])
            self.assertEqual(kwargs["cwd"], str(self.staged.directory))
            self.assertNotIn("OPENAI_API_KEY", kwargs["env"])
            self.assertNotIn("GH_TOKEN", kwargs["env"])
            self.assertNotIn("/SILENT", args[0])
            self.assertNotIn("/VERYSILENT", args[0])

        with patch.object(launch, "startup_check_supported", return_value=True), \
             patch.object(launch, "trust_configured", return_value=True), \
             patch.object(launch, "_locked_staging", side_effect=lock), \
             patch.object(launch, "_external_dll_search", side_effect=dll_search), \
             patch.object(launch, "verify_staged", side_effect=verify), \
             patch.object(launch.subprocess, "Popen", side_effect=spawn), \
             patch.dict(os.environ, {"OPENAI_API_KEY": "test-not-secret", "GH_TOKEN": "test-not-secret"}):
            launch.launch_verified_installer(self.staged)
        self.assertEqual(calls, ["lock", "verify", "dll", "spawn", "restore", "unlock"])

    def test_tampered_staged_installer_never_executes(self):
        self.staged.installer.write_bytes(EXE[:-1] + b"!")
        with patch.object(launch, "startup_check_supported", return_value=True), \
             patch.object(launch, "trust_configured", return_value=True), \
             patch.object(launch, "_locked_staging", return_value=nullcontext()), \
             patch("update_trust.TRUSTED_PUBLIC_KEYS_HEX", self.keys), \
             patch.object(launch.subprocess, "Popen") as process:
            with self.assertRaises(UpdateTrustError):
                launch.launch_verified_installer(self.staged)
            process.assert_not_called()

    def test_process_error_sanitized_and_returned(self):
        with patch.object(launch, "startup_check_supported", return_value=True), \
             patch.object(launch, "trust_configured", return_value=True), \
             patch.object(launch, "_locked_staging", return_value=nullcontext()), \
             patch.object(launch, "_external_dll_search", return_value=nullcontext()), \
             patch("update_trust.TRUSTED_PUBLIC_KEYS_HEX", self.keys), \
             patch.object(launch.subprocess, "Popen", side_effect=OSError("private path secret")):
            with self.assertRaises(UpdateTrustError) as error:
                launch.launch_verified_installer(self.staged)
            self.assertNotIn("private path", str(error.exception))

    def test_discard_removes_only_known_files(self):
        marker = self.staged.directory / "keep"
        marker.mkdir()
        (marker / "file").write_bytes(b"keep")
        self.assertFalse(launch.discard_staged(self.staged))
        self.assertEqual((marker / "file").read_bytes(), b"keep")
        self.assertFalse(self.staged.installer.exists())

    def test_discard_complete_package(self):
        self.assertTrue(launch.discard_staged(self.staged))
        self.assertFalse(self.staged.directory.exists())

    def test_outside_temp_stage_is_not_deleted(self):
        with tempfile.TemporaryDirectory() as root:
            directory = Path(root) / "not-a-stage"
            directory.mkdir()
            staged = StagedUpdate(directory, VERSION, COMMIT)
            staged.installer.write_bytes(EXE)
            self.assertFalse(launch.discard_staged(staged))
            self.assertEqual(staged.installer.read_bytes(), EXE)
            with self.assertRaises(UpdateTrustError):
                launch._validated_directory(staged)

    def test_environment_strips_bundle_paths_and_sensitive_variables(self):
        with tempfile.TemporaryDirectory() as root:
            bundle = str(Path(root) / "bundle")
            other = str(Path(root) / "other")
            with patch.object(sys, "_MEIPASS", bundle, create=True), patch.dict(os.environ, {
                "PATH": os.pathsep.join([bundle, str(Path(bundle) / "qt"), other]),
                "_PYI_APPLICATION_HOME_DIR": bundle, "OPENAI_API_KEY": "test", "GITHUB_TOKEN": "test"
            }, clear=True):
                env = launch._installer_environment()
            self.assertEqual(env["PATH"], other)
            self.assertNotIn("_PYI_APPLICATION_HOME_DIR", env)
            self.assertNotIn("OPENAI_API_KEY", env)
            self.assertNotIn("GITHUB_TOKEN", env)

    def test_mutex_name_matches_installer_and_no_forced_closure(self):
        iss = Path(__file__).resolve().parents[1] / "installer.iss"
        text = iss.read_text(encoding="utf-8")
        self.assertIn("AppMutex=" + launch.APP_MUTEX_NAME, text)
        self.assertIn("CloseApplications=no", text)
        self.assertIn("RestartApplications=no", text)

    @unittest.skipUnless(sys.platform == "win32", "Native Windows file sharing")
    def test_native_locks_protect_file_and_staging_directory(self):
        with launch._locked_staging(self.staged):
            from app_update_download import verify_staged
            verify_staged(self.staged, keys_hex=self.keys)
            with self.assertRaises(OSError):
                self.staged.installer.write_bytes(b"tamper")
            with self.assertRaises(OSError):
                self.staged.installer.rename(self.staged.directory / "other.exe")
            with self.assertRaises(OSError):
                self.staged.directory.rename(self.staged.directory.with_name(self.staged.directory.name + "-moved"))
        self.staged.installer.write_bytes(EXE)

    @unittest.skipUnless(sys.platform == "win32", "Native Windows CreateProcess")
    def test_native_read_lock_allows_benign_executable_loader(self):
        # A local copy of Windows' own command processor, only an inert exit
        # invocation. No update, network, or installer is executed.
        probe = self.staged.directory / "probe.exe"
        shutil.copyfile(Path(os.environ["SystemRoot"]) / "System32" / "cmd.exe", probe)
        with launch._lock_path(probe):
            result = subprocess.run([str(probe), "/d", "/c", "exit", "0"],
                                    executable=str(probe), shell=False, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0)

    @unittest.skipUnless(sys.platform == "win32", "Native Windows mutex")
    def test_native_mutex_is_shared_by_multiple_handles(self):
        with patch.object(launch, "startup_check_supported", return_value=True):
            with launch.running_app_mutex():
                kernel = launch._kernel32()
                handle = kernel.CreateMutexW(None, False, launch.APP_MUTEX_NAME)
                try:
                    self.assertTrue(handle)
                    self.assertEqual(launch.ctypes.get_last_error(), 183)  # ERROR_ALREADY_EXISTS
                finally:
                    kernel.CloseHandle(handle)


if __name__ == "__main__":
    unittest.main()
