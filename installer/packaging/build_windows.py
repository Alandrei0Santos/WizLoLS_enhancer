"""Build standalone WizLoLS-Installer-win64.exe using PyInstaller on Windows."""

import os
import subprocess
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main() -> None:
    """Invoke PyInstaller to package the Tkinter installer UI + LoLS_mod.dll."""
    mod_dll = os.path.join(ROOT_DIR, "mod", "build", "LoLS_mod.dll")
    if not os.path.isfile(mod_dll):
        raise FileNotFoundError(f"Compiled DLL missing: {mod_dll}")

    assets_dir = os.path.join(ROOT_DIR, "installer", "assets")
    icon_path = os.path.join(assets_dir, "app_icon.png")
    entry = os.path.join(ROOT_DIR, "installer_ui.py")
    sep = ";" if os.name == "nt" else ":"

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name",
        "WizLoLS-Installer-win64",
        "--distpath",
        ROOT_DIR,
        "--icon",
        icon_path,
        "--add-data",
        f"{assets_dir}{sep}installer/assets",
        "--add-data",
        f"{mod_dll}{sep}mod/build",
        "--collect-submodules",
        "installer",
        "--collect-submodules",
        "enhancer",
        entry,
    ]
    subprocess.run(cmd, cwd=ROOT_DIR, check=True)
    print(f"[+] Created Windows executable: {os.path.join(ROOT_DIR, 'WizLoLS-Installer-win64.exe')}")


if __name__ == "__main__":
    main()
