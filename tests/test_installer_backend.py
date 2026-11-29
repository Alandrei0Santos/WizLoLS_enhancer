"""Tests for installer.backend and `python3 -m installer` / `installer_ui.py` CLI."""

import hashlib
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

from enhancer.constants import IMAGE_BASE
from enhancer.pe import PEBinary
from installer.backend import (
    get_install_status,
    install_mod,
    install_standalone_patch,
    restore_backup,
)

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIG_BAK = os.path.join(ROOT_DIR, "LoLS_win32.exe.bak")
INSTALLER_UI = os.path.join(ROOT_DIR, "installer_ui.py")


def _sha256(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


@unittest.skipUnless(os.path.isfile(ORIG_BAK), "LoLS_win32.exe.bak required")
class TestInstallerBackend(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.exe = os.path.join(self.tmp.name, "LoLS_win32.exe")
        shutil.copy2(ORIG_BAK, self.exe)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_mod_install_injects_import_and_preserves_orig_imports(self) -> None:
        logs = []
        self.assertTrue(install_mod(self.exe, rebuild=False, log=logs.append))
        self.assertIn("C++ Enhancement Mod", get_install_status(self.exe))
        self.assertTrue(os.path.isfile(os.path.join(self.tmp.name, "LoLS_mod.dll")))

        with open(self.exe, "rb") as f:
            pe = PEBinary(bytearray(f.read()))

        self.assertIn(".mod", pe.sections)
        dll_chars = struct.unpack_from("<H", pe.data, pe.pe_off + 24 + 70)[0]
        self.assertEqual(dll_chars & 0x0040, 0)

        imp_rva, imp_sz = struct.unpack_from("<II", pe.data, pe.pe_off + 24 + 96 + 8)
        self.assertEqual(imp_sz, 15 * 20)
        imp_off = pe.va_to_off(IMAGE_BASE + imp_rva)

        # Descriptor 13 must name LoLS_mod.dll, descriptor 14 must be all zeros
        desc13 = struct.unpack_from("<IIIII", pe.data, imp_off + 13 * 20)
        name_off = pe.va_to_off(IMAGE_BASE + desc13[3])
        self.assertTrue(pe.data[name_off : name_off + 12] == b"LoLS_mod.dll")
        desc14 = pe.data[imp_off + 14 * 20 : imp_off + 15 * 20]
        self.assertEqual(desc14, b"\x00" * 20)

    def test_switch_modes_and_restore_matches_original_hash(self) -> None:
        orig_hash = _sha256(ORIG_BAK)
        self.assertIn("Original", get_install_status(self.exe))

        self.assertTrue(install_mod(self.exe, rebuild=False, log=lambda _: None))
        self.assertTrue(os.path.isfile(os.path.join(self.tmp.name, "LoLS_mod.dll")))

        self.assertTrue(install_standalone_patch(self.exe, fps_mode="60", log=lambda _: None))
        self.assertIn("Standalone Binary Patch", get_install_status(self.exe))
        self.assertFalse(os.path.isfile(os.path.join(self.tmp.name, "LoLS_mod.dll")))

        self.assertTrue(restore_backup(self.exe, log=lambda _: None))
        self.assertEqual(_sha256(self.exe), orig_hash)
        self.assertIn("Original", get_install_status(self.exe))

    def test_missing_files_fail_gracefully(self) -> None:
        missing = os.path.join(self.tmp.name, "nonexistent.exe")
        self.assertEqual(get_install_status(missing), "Executable not found")
        self.assertFalse(install_mod(missing, rebuild=False, log=lambda _: None))
        self.assertFalse(install_standalone_patch(missing, fps_mode="60", log=lambda _: None))
        self.assertFalse(restore_backup(self.exe, log=lambda _: None))  # no .bak yet

    def test_installer_ui_cli_flags(self) -> None:
        orig_hash = _sha256(ORIG_BAK)
        subprocess.run([sys.executable, "-m", "installer", "--check"], cwd=ROOT_DIR, check=True, capture_output=True)
        subprocess.run([sys.executable, INSTALLER_UI, "--check"], check=True, capture_output=True)
        subprocess.run(
            [sys.executable, "-m", "installer", "--exe", self.exe],
            cwd=ROOT_DIR, check=True, capture_output=True,
        )
        self.assertIn("C++ Enhancement Mod", get_install_status(self.exe))
        subprocess.run(
            [sys.executable, "-m", "installer", "--exe", self.exe, "--restore"],
            cwd=ROOT_DIR, check=True, capture_output=True,
        )
        self.assertEqual(_sha256(self.exe), orig_hash)
