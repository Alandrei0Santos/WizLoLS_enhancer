"""GUI entry points with GTK 3 primary UI on Linux and Tkinter fallback for Windows."""

import sys

from installer.ui.tk_window import TkInstallerWindow, launch_tk_gui
from installer.ui.window import get_gtk_classes


def launch_gui() -> None:
    """Launch GTK 3 on Linux (when available) and Tkinter on Windows or fallback hosts."""
    if sys.platform == "win32":
        launch_tk_gui()
        return

    try:
        _gdk, _glib, Gtk, InstallerWindow = get_gtk_classes()
    except (ImportError, ValueError):
        launch_tk_gui()
        return

    win = InstallerWindow()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()


__all__ = ["TkInstallerWindow", "get_gtk_classes", "launch_gui", "launch_tk_gui"]
