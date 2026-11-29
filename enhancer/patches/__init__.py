"""Patch modules for Wizardry: Labyrinth of Lost Souls."""

from .fps_menu import install_fps_settings_menu
from .framerate import apply_initial_fps_patch, install_realtime_input_repeat
from .resolution import (
    expand_resolution_table,
    install_dynamic_aspect_hook,
    install_resolution_validator,
)

__all__ = [
    "apply_initial_fps_patch",
    "expand_resolution_table",
    "install_dynamic_aspect_hook",
    "install_fps_settings_menu",
    "install_realtime_input_repeat",
    "install_resolution_validator",
]
