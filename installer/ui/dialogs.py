"""GTK 3 modal dialogs and file choosers for the Wizardry: LoLS installer."""

import os
from typing import Optional

from installer.i18n import tr


def configure_non_minmax_dialog(Gdk, parent, dlg) -> None:
    """Configure a modal GTK dialog without maximize/minimize window controls."""
    dlg.set_transient_for(parent)
    dlg.set_modal(True)
    dlg.set_resizable(False)
    dlg.set_type_hint(Gdk.WindowTypeHint.DIALOG)
    dlg.set_skip_taskbar_hint(True)


def show_message_dialog(
    Gdk,
    Gtk,
    parent,
    title: str,
    message: str,
    is_error: bool = False,
    lang: str = "en",
) -> None:
    """Display a styled modal status or error dialog."""
    dlg = Gtk.Dialog(title=title, parent=parent, flags=Gtk.DialogFlags.MODAL)
    dlg.get_style_context().add_class("wiz-dialog")
    configure_non_minmax_dialog(Gdk, parent, dlg)
    dlg.set_default_size(400, -1)

    content = dlg.get_content_area()
    box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
    box.get_style_context().add_class("dialog-body")

    icon_lbl = Gtk.Label(label="!" if is_error else "✓")
    icon_lbl.get_style_context().add_class("dialog-icon-err" if is_error else "dialog-icon-ok")
    icon_lbl.set_valign(Gtk.Align.START)

    right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    msg_lbl = Gtk.Label(label=message)
    msg_lbl.set_line_wrap(True)
    msg_lbl.set_max_width_chars(46)
    msg_lbl.set_xalign(0.0)
    msg_lbl.get_style_context().add_class("dialog-msg")

    ok_btn = Gtk.Button(label=tr("dlg.ok", lang))
    ok_btn.get_style_context().add_class("btn-primary")
    ok_btn.set_halign(Gtk.Align.END)
    ok_btn.connect("clicked", lambda *_: dlg.response(Gtk.ResponseType.OK))

    right.pack_start(msg_lbl, True, True, 0)
    right.pack_end(ok_btn, False, False, 0)

    box.pack_start(icon_lbl, False, False, 0)
    box.pack_start(right, True, True, 0)
    content.pack_start(box, True, True, 0)

    dlg.show_all()
    ok_btn.grab_focus()
    dlg.run()
    dlg.destroy()


def choose_executable_dialog(
    Gdk, Gtk, parent, current_exe: str, lang: str = "en"
) -> Optional[str]:
    """Open a file chooser filtered to LoLS_win32.exe and return the chosen path."""
    dlg = Gtk.FileChooserDialog(
        title=tr("dlg.select_exe_title", lang),
        parent=parent,
        action=Gtk.FileChooserAction.OPEN,
    )
    dlg.add_buttons(
        Gtk.STOCK_CANCEL,
        Gtk.ResponseType.CANCEL,
        Gtk.STOCK_OPEN,
        Gtk.ResponseType.OK,
    )
    configure_non_minmax_dialog(Gdk, parent, dlg)

    flt_exe = Gtk.FileFilter()
    flt_exe.set_name(tr("dlg.filter_exe", lang))
    flt_exe.add_pattern("LoLS_win32.exe")
    flt_exe.add_pattern("*.exe")
    dlg.add_filter(flt_exe)

    flt_all = Gtk.FileFilter()
    flt_all.set_name(tr("dlg.filter_all", lang))
    flt_all.add_pattern("*")
    dlg.add_filter(flt_all)

    if current_exe and os.path.isdir(os.path.dirname(current_exe)):
        dlg.set_current_folder(os.path.dirname(current_exe))

    resp = dlg.run()
    chosen = dlg.get_filename() if resp == Gtk.ResponseType.OK else None
    dlg.destroy()
    return chosen


def choose_save_log_dialog(Gdk, Gtk, parent, lang: str = "en") -> Optional[str]:
    """Open a save dialog for exporting installer diagnostics logs."""
    dlg = Gtk.FileChooserDialog(
        title=tr("dlg.export_title", lang),
        parent=parent,
        action=Gtk.FileChooserAction.SAVE,
    )
    dlg.add_buttons(
        Gtk.STOCK_CANCEL,
        Gtk.ResponseType.CANCEL,
        Gtk.STOCK_SAVE,
        Gtk.ResponseType.OK,
    )
    dlg.set_do_overwrite_confirmation(True)
    dlg.set_current_name("wizlols_installer.log")
    configure_non_minmax_dialog(Gdk, parent, dlg)

    resp = dlg.run()
    dest = dlg.get_filename() if resp == Gtk.ResponseType.OK else None
    dlg.destroy()
    return dest
