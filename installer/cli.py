"""Headless CLI handler for the Wizardry: LoLS mod installer."""

import argparse
import sys
from typing import List, Optional

from installer.backend import find_game_executables, install_mod, restore_backup


def run_cli(argv: Optional[List[str]] = None) -> bool:
    """Handle optional headless flags; return True if handled without launching GUI."""
    parser = argparse.ArgumentParser(description="Wizardry LoLS Installer (UI & optional CLI)")
    parser.add_argument("--check", action="store_true", help="Print detected installs and exit")
    parser.add_argument("--exe", help="Path to LoLS_win32.exe for headless install/restore")
    parser.add_argument("--rebuild", action="store_true", help="Rebuild LoLS_mod.dll before installing")
    parser.add_argument("--restore", action="store_true", help="Restore original LoLS_win32.exe.bak")
    args = parser.parse_args(argv)

    if args.check:
        print("OK", find_game_executables())
        return True
    if args.exe:
        if args.restore:
            ok = restore_backup(args.exe, log=print)
        else:
            ok = install_mod(args.exe, rebuild=args.rebuild, log=print)
        sys.exit(0 if ok else 1)
    return False
