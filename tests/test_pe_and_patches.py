"""Tests for PE32 manipulation and standalone binary patches in enhancer/."""

import hashlib
import os
import shutil
import struct
import tempfile
import unittest

from enhancer import patch_executable
from enhancer.constants import FPS_MODES, IMAGE_BASE, IMAGE_SCN_MEM_WRITE, RESOLUTIONS, Addr
from enhancer.pe import PEBinary

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIG_BAK = os.path.join(ROOT_DIR, "LoLS_win32.exe.bak")


@unittest.skipUnless(os.path.isfile(ORIG_BAK), "LoLS_win32.exe.bak required")
class TestPEAndPatches(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.exe = os.path.join(self.tmp.name, "LoLS_win32.exe")
        shutil.copy2(ORIG_BAK, self.exe)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _read_pe(self) -> PEBinary:
        with open(self.exe, "rb") as f:
            return PEBinary(bytearray(f.read()))

    def test_fps_modes_default_index_zero_is_60(self) -> None:
        self.assertEqual(FPS_MODES[0][0], "60")
        self.assertEqual([m[0] for m in FPS_MODES], ["60", "30", "120", "uncapped"])

    def test_pe_headers_aslr_disabled_and_sections_writable(self) -> None:
        self.assertTrue(patch_executable(self.exe, fps_mode="60"))
        pe = self._read_pe()

        dll_chars = struct.unpack_from("<H", pe.data, pe.pe_off + 24 + 70)[0]
        self.assertEqual(dll_chars & 0x0040, 0, "DYNAMIC_BASE (ASLR) must be disabled")

        for name in (".text", ".rdata"):
            sec = pe.sections[name]
            self.assertGreaterEqual(sec.vsize, sec.rsize, f"{name} VirtualSize < RawSize")
            self.assertTrue(sec.chars & IMAGE_SCN_MEM_WRITE, f"{name} must be writable")

        self.assertIn(".patch", pe.sections)
        patch_sec = pe.sections[".patch"]
        self.assertEqual(patch_sec.chars, 0xE0000060)
        size_of_image = struct.unpack_from("<I", pe.data, pe.pe_off + 24 + 56)[0]
        self.assertEqual(size_of_image, patch_sec.vaddr + patch_sec.vsize)

    def test_resolution_table_and_fullscreen_preserved(self) -> None:
        self.assertEqual(RESOLUTIONS[0], (0, 0), "Entry 0 must be Fullscreen (0, 0)")
        self.assertTrue(patch_executable(self.exe, fps_mode="60"))
        pe = self._read_pe()

        # Verify relocated table entries in .rdata
        table_off = pe.va_to_off(Addr.RDATA_RES_TABLE_VA)
        for i, (w, h) in enumerate(RESOLUTIONS):
            rw, rh, r0, r1 = struct.unpack_from("<IIII", pe.data, table_off + i * 16)
            self.assertEqual((rw, rh, r0, r1), (w, h, 0, 0))

        # No stale pointers to original resolution table should remain
        self.assertEqual(pe.data.find(struct.pack("<I", Addr.ORIG_RES_TABLE)), -1)
        self.assertEqual(pe.data.find(struct.pack("<I", Addr.ORIG_RES_TABLE_H)), -1)

        # Verify Settings init preserves jne 0x56aab2 (Fullscreen) and reads configured res
        self.assertEqual(pe.data[pe.va_to_off(0x0056AA92) : pe.va_to_off(0x0056AA94)], b"\x75\x1e")
        self.assertEqual(
            pe.data[pe.va_to_off(Addr.SETTINGS_OVERWRITE_RES0) : pe.va_to_off(Addr.SETTINGS_OVERWRITE_RES0) + 12],
            b"\x90" * 12,
        )

    def test_aspect_cave_preserves_esi_and_branches_cleanly(self) -> None:
        self.assertTrue(patch_executable(self.exe, fps_mode="60"))
        pe = self._read_pe()
        cave_off = pe.va_to_off(Addr.CAVE_ASPECT_VA)
        # Starts with push esi (0x56), ends with pop esi; ret (0x5e 0xc3)
        self.assertEqual(pe.data[cave_off], 0x56)
        self.assertEqual(pe.data[cave_off + 0x58 : cave_off + 0x5A], b"\x5e\xc3")
        # je/je target for 800 and 1200 must land on `mov edx, 0x40890000` at +0x38
        self.assertEqual(pe.data[cave_off + 0x26 : cave_off + 0x28], b"\x74\x10")
        self.assertEqual(pe.data[cave_off + 0x2E : cave_off + 0x30], b"\x74\x08")
        self.assertEqual(pe.data[cave_off + 0x38 : cave_off + 0x3D], b"\xba\x00\x00\x89\x40")

    def test_fps_modes_and_idempotency(self) -> None:
        self.assertTrue(patch_executable(self.exe, fps_mode="60"))
        with open(self.exe, "rb") as f:
            first_hash = hashlib.sha256(f.read()).hexdigest()

        # Running twice must produce byte-for-byte identical executable & never touch .bak
        self.assertTrue(patch_executable(self.exe, fps_mode="60"))
        with open(self.exe, "rb") as f:
            second_hash = hashlib.sha256(f.read()).hexdigest()
        self.assertEqual(first_hash, second_hash)

        with open(ORIG_BAK, "rb") as f1, open(self.exe + ".bak", "rb") as f2:
            self.assertEqual(f1.read(), f2.read())

        # Verify uncapped disables spin-wait jnp with NOPs
        self.assertTrue(patch_executable(self.exe, fps_mode="uncapped"))
        pe = self._read_pe()
        jnp_off = pe.va_to_off(Addr.FPS_SPINWAIT_JNP)
        self.assertEqual(pe.data[jnp_off : jnp_off + 2], b"\x90\x90")

        # Verify 120 FPS sets interval ~1/120 and restores jnp 7B D2
        self.assertTrue(patch_executable(self.exe, fps_mode="120"))
        pe = self._read_pe()
        self.assertEqual(pe.data[jnp_off : jnp_off + 2], b"\x7b\xd2")
        interval = struct.unpack_from("<d", pe.data, pe.va_to_off(Addr.FPS_INTERVAL_DOUBLE))[0]
        self.assertAlmostEqual(interval, 1.0 / 120.0, places=9)
