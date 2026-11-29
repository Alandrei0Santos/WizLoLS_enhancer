"""Configuration, paths, and feature catalog for the Wizardry: LoLS installer."""

import os
import sys
from typing import List, Tuple

INSTALLER_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = getattr(sys, "_MEIPASS", os.path.dirname(INSTALLER_DIR))

ASSETS_DIR = os.path.join(INSTALLER_DIR, "assets")
HERO_IMAGE_PATH = os.path.join(ASSETS_DIR, "hero.jpg")
HERO_TK_IMAGE_PATH = os.path.join(ASSETS_DIR, "hero_tk.png")
APP_ICON_PATH = os.path.join(ASSETS_DIR, "app_icon.png")

MOD_DIR = os.path.join(ROOT_DIR, "mod")
MOD_BUILD_DIR = os.path.join(MOD_DIR, "build")
MOD_DLL = os.path.join(MOD_BUILD_DIR, "LoLS_mod.dll")

from installer.i18n import MOD_FEATURES_I18N

MOD_FEATURES: List[Tuple[str, str]] = MOD_FEATURES_I18N["en"]


def format_file_size(path: str) -> str:
    """Return a compact human-readable file size, or em-dash when missing."""
    try:
        size = os.path.getsize(path)
    except OSError:
        return "—"
    if size >= 1024 * 1024:
        return f"{size / (1024 * 1024):.2f} MB"
    return f"{size / 1024:.0f} KB"
