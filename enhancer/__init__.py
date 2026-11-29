"""Wizardry: Labyrinth of Lost Souls binary enhancement package."""

import os
import shutil

from .constants import Addr
from .patches import (
    apply_initial_fps_patch,
    expand_resolution_table,
    install_dynamic_aspect_hook,
    install_fps_settings_menu,
    install_realtime_input_repeat,
    install_resolution_validator,
)
from .pe import PEBinary


def ensure_backup(filepath: str) -> str:
    bak = filepath + ".bak"
    if not os.path.exists(bak):
        shutil.copy2(filepath, bak)
        print(f"[+] Created backup: {bak}")
    else:
        print(f"[*] Backup already exists: {bak}")
    return bak


def patch_executable(exe_path: str, fps_mode: str = "60") -> bool:
    """Apply all enhancement patches cleanly from LoLS_win32.exe.bak."""
    if not os.path.exists(exe_path):
        print(f"[-] Executable not found: {exe_path}")
        return False

    bak_path = ensure_backup(exe_path)
    with open(bak_path, "rb") as f:
        pe = PEBinary(bytearray(f.read()))

    pe.add_section(".patch", Addr.PATCH_SECTION_RVA, 0x1000, 0xE0000060)

    apply_initial_fps_patch(pe, fps_mode)
    expand_resolution_table(pe)
    install_dynamic_aspect_hook(pe)
    install_fps_settings_menu(pe, fps_mode)
    install_realtime_input_repeat(pe)
    install_resolution_validator(pe)
    pe.finalize_headers()

    with open(exe_path, "wb") as f:
        f.write(pe.data)

    print(f"[+] Successfully deployed dynamic aspect engine to {exe_path}!")
    return True
