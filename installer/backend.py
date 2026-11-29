"""Backend installation, detection, rebuild, and restore logic for the installer."""

import filecmp
import glob
import os
import re
import shutil
import struct
import subprocess
import sys
from typing import Callable, List

from enhancer import ensure_backup, patch_executable
from enhancer.constants import IMAGE_BASE, IMAGE_DLLCHARACTERISTICS_DYNAMIC_BASE
from enhancer.pe import PEBinary
from installer.config import MOD_BUILD_DIR, MOD_DIR, ROOT_DIR

MOD_DLL = os.path.join(MOD_BUILD_DIR, "LoLS_mod.dll")


def inject_mod_import(
    exe_path: str, dll_name: str = "LoLS_mod.dll", export_name: str = "mod_init"
) -> None:
    """Extend PE Import Directory in a new .mod section to auto-load LoLS_mod.dll."""
    bak_path = ensure_backup(exe_path)
    with open(bak_path, "rb") as f:
        pe = PEBinary(bytearray(f.read()))

    # Disable ASLR so fixed game VAs always match
    dll_chars = struct.unpack_from("<H", pe.data, pe.pe_off + 24 + 70)[0]
    struct.pack_into(
        "<H", pe.data, pe.pe_off + 24 + 70, dll_chars & ~IMAGE_DLLCHARACTERISTICS_DYNAMIC_BASE
    )

    imp_dir_off = pe.pe_off + 24 + 96 + 8
    orig_imp_rva, orig_imp_sz = struct.unpack_from("<II", pe.data, imp_dir_off)
    orig_imp_file = pe.va_to_off(IMAGE_BASE + orig_imp_rva)
    orig_entries = bytes(pe.data[orig_imp_file : orig_imp_file + orig_imp_sz - 20])

    new_rva = 0x05A48000
    base_va = pe.add_section(".mod", new_rva, 0x1000, 0xC0000040)

    ilt_rva = new_rva + 0x400
    iat_rva = new_rva + 0x410
    name_rva = new_rva + 0x420
    hint_rva = new_rva + 0x440

    new_desc = struct.pack("<IIIII", ilt_rva, 0, 0, name_rva, iat_rva)
    full_imp = orig_entries + new_desc + (b"\x00" * 20)

    pe.write_bytes(base_va, full_imp)
    pe.write_bytes(base_va + 0x400, struct.pack("<II", hint_rva, 0))
    pe.write_bytes(base_va + 0x410, struct.pack("<II", hint_rva, 0))
    pe.write_bytes(base_va + 0x420, dll_name.encode("ascii") + b"\x00")
    pe.write_bytes(base_va + 0x440, b"\x00\x00" + export_name.encode("ascii") + b"\x00")

    struct.pack_into("<II", pe.data, imp_dir_off, new_rva, len(full_imp))

    with open(exe_path, "wb") as f:
        f.write(pe.data)


def _parse_library_folders(vdf_path: str) -> List[str]:
    """Extract Steam library base directories from Steam's libraryfolders.vdf."""
    if not os.path.isfile(vdf_path):
        return []
    try:
        with open(vdf_path, "r", encoding="utf-8", errors="ignore") as f:
            text = f.read()
    except OSError:
        return []
    paths: List[str] = []
    for raw in re.findall(r'"path"\s+"([^"]+)"', text):
        cleaned = raw.replace("\\\\", "\\")
        if cleaned and cleaned not in paths:
            paths.append(cleaned)
    return paths


def _get_steam_roots() -> List[str]:
    """Return candidate Steam root directories for the active OS."""
    roots: List[str] = []
    if sys.platform == "win32":
        try:
            import winreg  # type: ignore

            for hive, subkey, value_name in (
                (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam", "InstallPath"),
            ):
                try:
                    with winreg.OpenKey(hive, subkey) as key:
                        val, _ = winreg.QueryValueEx(key, value_name)
                        if isinstance(val, str) and val:
                            roots.append(val)
                except OSError:
                    pass
        except ImportError:
            pass
        for env_var in ("ProgramFiles(x86)", "ProgramFiles"):
            base = os.environ.get(env_var)
            if base:
                roots.append(os.path.join(base, "Steam"))
        roots.extend([r"C:\Program Files (x86)\Steam", r"C:\Program Files\Steam"])
    else:
        roots.extend(
            [
                os.path.expanduser("~/.local/share/Steam"),
                os.path.expanduser("~/.steam/steam"),
            ]
        )
    deduped: List[str] = []
    for root in roots:
        norm = os.path.normpath(root)
        if norm not in deduped:
            deduped.append(norm)
    return deduped


def find_game_executables() -> List[str]:
    """Scan common Steam library paths on Linux, Steam Deck, and Windows for LoLS_win32.exe."""
    game_rel = os.path.join("steamapps", "common", "Wizardry Labyrinth of Lost Souls", "LoLS_win32.exe")
    candidates: List[str] = []

    if sys.platform != "win32":
        candidates.append(
            os.path.join("/run/media/deck/*", game_rel)
        )

    for steam_root in _get_steam_roots():
        candidates.append(os.path.join(steam_root, game_rel))
        for lib_root in _parse_library_folders(os.path.join(steam_root, "steamapps", "libraryfolders.vdf")):
            candidates.append(os.path.join(lib_root, game_rel))

    candidates.append(os.path.join(ROOT_DIR, "LoLS_win32.exe"))

    found: List[str] = []
    for pattern in candidates:
        for match in sorted(glob.glob(pattern)):
            norm = os.path.normpath(match)
            if os.path.isfile(norm) and norm not in found:
                found.append(norm)
    return found


def open_directory(folder: str) -> None:
    """Open a local folder in the OS file manager."""
    if sys.platform == "win32":
        os.startfile(folder)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", folder])
    else:
        subprocess.Popen(["xdg-open", folder])


def get_install_status_key(exe_path: str) -> str:
    """Return a language-neutral installation status key for the selected executable."""
    if not exe_path or not os.path.isfile(exe_path):
        return "missing"

    game_dir = os.path.dirname(exe_path)
    has_bak = os.path.isfile(exe_path + ".bak")
    has_dll = os.path.isfile(os.path.join(game_dir, "LoLS_mod.dll"))

    if has_dll and has_bak:
        return "installed_mod"
    if has_bak:
        if filecmp.cmp(exe_path, exe_path + ".bak", shallow=False):
            return "original_bak"
        return "installed_standalone"
    return "original"


def get_install_status(exe_path: str) -> str:
    """Return a concise English status string for the selected executable."""
    key = get_install_status_key(exe_path)
    return {
        "missing": "Executable not found",
        "installed_mod": "Installed: C++ Enhancement Mod (backup present)",
        "original_bak": "Original / Unpatched (matches .bak)",
        "installed_standalone": "Installed: Standalone Binary Patch (backup present)",
        "original": "Original / Unpatched (backup will be created on install)",
    }[key]


def rebuild_mod_dll(log: Callable[[str], None]) -> bool:
    """Rebuild LoLS_mod.dll inside the wizdecomp-mingw distrobox container."""
    global MOD_DLL
    src_dir = MOD_DIR
    build_dir = MOD_BUILD_DIR
    if not os.access(ROOT_DIR, os.W_OK):
        # Running inside a read-only AppImage mount; build into /tmp
        build_dir = "/tmp/wizlols_mod_build"
        log(f"[*] Read-only AppImage detected; configuring build in {build_dir}...")
        cfg = subprocess.run(
            [
                "distrobox", "enter", "wizdecomp-mingw", "--",
                "cmake", "-S", src_dir, "-B", build_dir, "-G", "Ninja",
                f"-DCMAKE_TOOLCHAIN_FILE={os.path.join(src_dir, 'toolchain-mingw32.cmake')}",
            ],
            capture_output=True, text=True,
        )
        if cfg.returncode != 0:
            if cfg.stderr:
                for line in cfg.stderr.strip().splitlines():
                    log(f"[-] {line}")
            return False

    log("[*] Rebuilding LoLS_mod.dll via distrobox (wizdecomp-mingw)...")
    cmd = ["distrobox", "enter", "wizdecomp-mingw", "--", "cmake", "--build", build_dir]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.stdout:
        for line in proc.stdout.strip().splitlines():
            log(f"    {line}")
    if proc.returncode != 0:
        if proc.stderr:
            for line in proc.stderr.strip().splitlines():
                log(f"[-] {line}")
        return False
    MOD_DLL = os.path.join(build_dir, "LoLS_mod.dll")
    log(f"[+] Built: {MOD_DLL}")
    return True


def install_mod(exe_path: str, rebuild: bool, log: Callable[[str], None]) -> bool:
    """Install the C++ Enhancement Mod DLL and inject its PE import loader."""
    if not os.path.isfile(exe_path):
        log(f"[-] Executable not found: {exe_path}")
        return False

    if rebuild and not rebuild_mod_dll(log):
        return False

    if not os.path.isfile(MOD_DLL):
        log(f"[-] Missing compiled DLL: {MOD_DLL}")
        return False

    game_dir = os.path.dirname(exe_path)
    dest_dll = os.path.join(game_dir, "LoLS_mod.dll")
    shutil.copy2(MOD_DLL, dest_dll)
    log(f"[+] Copied LoLS_mod.dll -> {dest_dll}")

    inject_mod_import(exe_path)
    log(f"[+] Injected LoLS_mod.dll import loader into {exe_path}")
    log("[+] C++ Enhancement Mod installation complete!")
    return True


def install_standalone_patch(exe_path: str, fps_mode: str, log: Callable[[str], None]) -> bool:
    """Install the standalone Python/PE binary patch without extra DLLs."""
    if not os.path.isfile(exe_path):
        log(f"[-] Executable not found: {exe_path}")
        return False

    game_dir = os.path.dirname(exe_path)
    stale_dll = os.path.join(game_dir, "LoLS_mod.dll")
    if os.path.isfile(stale_dll):
        os.remove(stale_dll)
        log(f"[*] Removed previous LoLS_mod.dll: {stale_dll}")

    ok = patch_executable(exe_path, fps_mode=fps_mode)
    if ok:
        log(f"[+] Standalone patch ({fps_mode} FPS) installed to {exe_path}")
    else:
        log("[-] Standalone patch failed.")
    return ok


def restore_backup(exe_path: str, log: Callable[[str], None]) -> bool:
    """Restore LoLS_win32.exe from .bak and remove LoLS_mod.dll if present."""
    bak_path = exe_path + ".bak"
    if not os.path.isfile(bak_path):
        log(f"[-] No backup file found at: {bak_path}")
        return False

    shutil.copy2(bak_path, exe_path)
    log(f"[+] Restored original executable from {bak_path}")

    stale_dll = os.path.join(os.path.dirname(exe_path), "LoLS_mod.dll")
    if os.path.isfile(stale_dll):
        os.remove(stale_dll)
        log(f"[+] Removed {stale_dll}")

    log("[+] Restore complete!")
    return True
