"""Tests verifying compiled LoLS_mod.dll PE structure and embedded binary patches."""

import os
import struct
import unittest

from enhancer.pe import PEBinary

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOD_DLL = os.path.join(ROOT_DIR, "mod", "build", "LoLS_mod.dll")
ORIG_BAK = os.path.join(ROOT_DIR, "LoLS_win32.exe.bak")


class TestModArtifacts(unittest.TestCase):
    @unittest.skipUnless(os.path.isfile(MOD_DLL), "LoLS_mod.dll not built")
    def test_mod_dll_is_valid_pe32_with_export(self) -> None:
        with open(MOD_DLL, "rb") as f:
            data = f.read()
        self.assertEqual(data[:2], b"MZ")
        pe_off = struct.unpack_from("<I", data, 0x3C)[0]
        self.assertEqual(data[pe_off : pe_off + 4], b"PE\x00\x00")
        machine = struct.unpack_from("<H", data, pe_off + 4)[0]
        self.assertEqual(machine, 0x014C, "LoLS_mod.dll must be 32-bit x86 (i386)")
        chars = struct.unpack_from("<H", data, pe_off + 22)[0]
        self.assertTrue(chars & 0x2000, "IMAGE_FILE_DLL flag must be set")
        self.assertIn(b"mod_init\x00", data)

    @unittest.skipUnless(
        os.path.isfile(MOD_DLL) and os.path.isfile(ORIG_BAK),
        "LoLS_mod.dll and LoLS_win32.exe.bak required",
    )
    def test_16_10_renderer_hook_constants_and_prologue(self) -> None:
        with open(ORIG_BAK, "rb") as f:
            pe = PEBinary(bytearray(f.read()))
        # DrawSpriteRect (0x55F580) must begin with the 7-byte prologue overwritten by the detour
        prologue_off = pe.va_to_off(0x0055F580)
        self.assertEqual(
            bytes(pe.data[prologue_off : prologue_off + 7]),
            bytes.fromhex("558bec837d1800"),
        )
        # DrawLoadingBg (0x524BF0) must begin with the 9-byte prologue overwritten by the detour
        loading_off = pe.va_to_off(0x00524BF0)
        self.assertEqual(
            bytes(pe.data[loading_off : loading_off + 9]),
            bytes.fromhex("558bec8b0db833b005"),
        )
        # 2D HUD centering hooks: 0x0059D082 (store g_yOffset) & 0x004D62B5 (3D glViewport y)
        yoff_store_off = pe.va_to_off(0x0059D082)
        self.assertEqual(bytes(pe.data[yoff_store_off : yoff_store_off + 5]), bytes.fromhex("a3b8ccc805"))
        vp_y_off = pe.va_to_off(0x004D62B5)
        self.assertEqual(bytes(pe.data[vp_y_off : vp_y_off + 6]), bytes.fromhex("8b15b8ccc805"))
        # Standing NPC bustup DrawSpriteRect call site (0x0054B0E8)
        npc_call_off = pe.va_to_off(0x0054B0E8)
        self.assertEqual(bytes(pe.data[npc_call_off : npc_call_off + 5]), bytes.fromhex("e893440100"))
        # cmd 0x1293 quad draw jump site (0x00560581 -> jmp 0x5601bb)
        quad_jmp_off = pe.va_to_off(0x00560581)
        self.assertEqual(bytes(pe.data[quad_jmp_off : quad_jmp_off + 5]), bytes.fromhex("e935fcffff"))

        with open(MOD_DLL, "rb") as f:
            dll_data = f.read()
        # DLL references DRAW_SPRITE_RECT, DRAW_NPC_BUSTUP_CALL, CMD_1293_DRAW_JMP, GLSL bicubic scaler,
        # DRAW_LOADING_BG, CMD_WRITE_PTR, g_yOffset/g_viewScale, and 16:10 bounds (1216, 760)
        self.assertIn(struct.pack("<I", 0x0055F580), dll_data)
        self.assertIn(struct.pack("<I", 0x0054B0E8), dll_data)
        self.assertIn(struct.pack("<I", 0x00560581), dll_data)
        self.assertIn(b"uTexSize\x00", dll_data)
        self.assertIn(struct.pack("<I", 0x00524BF0), dll_data)
        self.assertIn(struct.pack("<I", 0x05B033B8), dll_data)
        self.assertIn(struct.pack("<I", 0x05C8CCB8), dll_data)
        self.assertIn(struct.pack("<I", 0x05C8CCC0), dll_data)
        self.assertIn(struct.pack("<i", 1216), dll_data)
        self.assertIn(struct.pack("<i", 760), dll_data)

    @unittest.skipUnless(
        os.path.isfile(MOD_DLL) and os.path.isfile(ORIG_BAK),
        "LoLS_mod.dll and LoLS_win32.exe.bak required",
    )
    def test_settings_confirm_style_hook_and_pad_table(self) -> None:
        with open(ORIG_BAK, "rb") as f:
            pe = PEBinary(bytearray(f.read()))
        # Gamepad profile [0] & [1] Confirm/Cancel entries at 0x00608570 + 16 must default to (0, 1)
        for profile in (0, 1):
            off = pe.va_to_off(0x00608570 + profile * 64 + 16)
            self.assertEqual(struct.unpack_from("<II", pe.data, off), (0, 1))
        # Shifted Settings row Y positions (text, hitbox, and cursor arrows) in LoLS_win32.exe.bak
        self.assertEqual(struct.unpack_from("<I", pe.data, pe.va_to_off(0x0056E021))[0], 0x1E0)
        self.assertEqual(struct.unpack_from("<I", pe.data, pe.va_to_off(0x0056E06B))[0], 0x1E0)
        self.assertEqual(struct.unpack_from("<I", pe.data, pe.va_to_off(0x0056E126))[0], 0x208)
        self.assertEqual(struct.unpack_from("<I", pe.data, pe.va_to_off(0x0056E170))[0], 0x208)

        with open(MOD_DLL, "rb") as f:
            dll_data = f.read()
        self.assertIn(struct.pack("<I", 0x00608570 + 16), dll_data)
        self.assertIn(struct.pack("<I", 0x05C9572C), dll_data)
        self.assertIn(struct.pack("<I", 0x05C8A3B8), dll_data)
        self.assertIn(struct.pack("<I", 0x0059CAC8), dll_data)
        # stub_save_settings must write confirm byte to 0x55(%esp) (buffer +0x35), not 0x51(%esp)
        self.assertIn(bytes.fromhex("88442455"), dll_data)
        self.assertIn(b"WLMC", dll_data)
        self.assertIn(b"/LoLS_mod.cfg\x00", dll_data)
        self.assertIn(b"Confirm\x00", dll_data)
        self.assertIn(b"Western\x00", dll_data)
        self.assertIn(b"Japanese\x00", dll_data)
        self.assertIn("決定ボタン".encode("utf-8") + b"\x00", dll_data)
        self.assertIn("欧米式".encode("utf-8") + b"\x00", dll_data)
        self.assertIn("日本式".encode("utf-8") + b"\x00", dll_data)
        self.assertIn("無制限".encode("utf-8") + b"\x00", dll_data)

    @unittest.skipUnless(
        os.path.isfile(MOD_DLL) and os.path.isfile(ORIG_BAK),
        "LoLS_mod.dll and LoLS_win32.exe.bak required",
    )
    def test_voice_loudness_normalizer_hooks(self) -> None:
        with open(ORIG_BAK, "rb") as f:
            pe = PEBinary(bytearray(f.read()))
        # Verify original voice open, mix decode, and free call instructions in LoLS_win32.exe.bak
        self.assertEqual(bytes(pe.data[pe.va_to_off(0x0059AC7B) : pe.va_to_off(0x0059AC7B) + 5]), bytes.fromhex("e840fdffff"))
        self.assertEqual(bytes(pe.data[pe.va_to_off(0x0059AD92) : pe.va_to_off(0x0059AD92) + 5]), bytes.fromhex("e829fcffff"))
        self.assertEqual(bytes(pe.data[pe.va_to_off(0x0059A676) : pe.va_to_off(0x0059A676) + 5]), bytes.fromhex("e8f5fcffff"))
        self.assertEqual(bytes(pe.data[pe.va_to_off(0x0059A7D3) : pe.va_to_off(0x0059A7D3) + 10]), bytes.fromhex("57ff1520325c0083c404"))
        self.assertEqual(bytes(pe.data[pe.va_to_off(0x0059A835) : pe.va_to_off(0x0059A835) + 6]), bytes.fromhex("d9442428d906"))
        self.assertEqual(bytes(pe.data[pe.va_to_off(0x0059A92A) : pe.va_to_off(0x0059A92A) + 6]), bytes.fromhex("d945f88945fc"))
        self.assertEqual(struct.unpack_from("<I", pe.data, pe.va_to_off(0x0059AFB7))[0], 0x0059A880)

        with open(MOD_DLL, "rb") as f:
            dll_data = f.read()
        for addr in (
            0x0059A260,
            0x0059A370,
            0x00599240,
            0x0059A9C0,
            0x05C8C0A8,
            0x0059A676,
            0x0059A7D3,
            0x0059A835,
            0x0059A880,
            0x0059A92A,
            0x0059AFB7,
            0x0059AC7B,
            0x0059AD92,
        ):
            self.assertIn(struct.pack("<I", addr), dll_data)

    @unittest.skipUnless(
        os.path.isfile(MOD_DLL) and os.path.isfile(ORIG_BAK),
        "LoLS_mod.dll and LoLS_win32.exe.bak required",
    )
    def test_live_borderless_toggle_hooks(self) -> None:
        with open(ORIG_BAK, "rb") as f:
            pe = PEBinary(bytearray(f.read()))
        # Borderless toggle case (0x0056B6E1), Settings exit epilogue (0x0056BCBB), APPLY_RESOLUTION end (0x0059CFC6)
        self.assertEqual(
            bytes(pe.data[pe.va_to_off(0x0056B6E1) : pe.va_to_off(0x0056B6E1) + 7]),
            bytes.fromhex("803dff1c2a0100"),
        )
        self.assertEqual(
            bytes(pe.data[pe.va_to_off(0x0056BCBB) : pe.va_to_off(0x0056BCBB) + 9]),
            bytes.fromhex("5f5e33c05b8be55dc3"),
        )
        self.assertEqual(
            bytes(pe.data[pe.va_to_off(0x0059CFC6) : pe.va_to_off(0x0059CFC6) + 5]),
            bytes.fromhex("e8d3c10000"),
        )

        with open(MOD_DLL, "rb") as f:
            dll_data = f.read()
        self.assertIn(b"SDL_SetWindowBordered\x00", dll_data)
        self.assertIn(b"SDL2.dll\x00", dll_data)
        for addr in (0x0056B6E1, 0x0056BCBB, 0x0059CFC6, 0x012A1CFF, 0x00608671):
            self.assertIn(struct.pack("<I", addr), dll_data)

    @unittest.skipUnless(os.path.isfile(MOD_DLL), "LoLS_mod.dll not built")
    def test_up_to_8k_resolutions_in_mod_dll(self) -> None:
        with open(MOD_DLL, "rb") as f:
            dll_data = f.read()
        expected_table = b"".join(
            struct.pack("<IIII", w, h, 0, 0)
            for w, h in (
                (0, 0),
                (1280, 720),
                (1280, 800),
                (1366, 768),
                (1600, 900),
                (1920, 1080),
                (1920, 1200),
                (2560, 1440),
                (2560, 1600),
                (3840, 2160),
                (3840, 2400),
                (5120, 2880),
                (5120, 3200),
                (7680, 4320),
                (7680, 4800),
                (0xFFFFFFFF, 0xFFFFFFFF),
            )
        )
        self.assertIn(expected_table, dll_data)
