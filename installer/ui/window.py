"""Main GTK 3 installer window for the Wizardry: LoLS enhancement mod."""

import os
import threading
from datetime import datetime
from typing import Callable, List, Tuple

from installer.backend import (
    find_game_executables,
    get_install_status_key,
    install_mod,
    open_directory,
    restore_backup,
)
from installer.config import APP_ICON_PATH, ROOT_DIR, format_file_size
from installer.i18n import detect_system_language, get_features, tr
from installer.styles import build_app_css
from installer.ui.dialogs import (
    choose_executable_dialog,
    choose_save_log_dialog,
    configure_non_minmax_dialog,
    show_message_dialog,
)
from installer.ui.hero_banner import make_hero_banner_class


def get_gtk_classes():
    """Lazily import GTK 3 classes and return `(Gdk, GLib, Gtk, InstallerWindow)`."""
    import gi

    gi.require_version("Gdk", "3.0")
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Pango

    HeroBanner = make_hero_banner_class(Gdk, GdkPixbuf, Gtk)

    class InstallerWindow(Gtk.Window):
        """Modern Stitch-styled GTK 3 installer window."""

        def __init__(self, lang: str = "") -> None:
            self._lang = lang or detect_system_language()
            super().__init__(title=tr("window.title", self._lang))
            self.get_style_context().add_class("main-window")
            if os.path.isfile(APP_ICON_PATH):
                try:
                    self.set_icon_from_file(APP_ICON_PATH)
                except Exception:
                    pass
            self._font_scale = 1.0
            self._layout_scale = 1.0
            win_w, win_h = 780, 640
            try:
                display = Gdk.Display.get_default()
                screen = Gdk.Screen.get_default()
                monitor = display.get_primary_monitor() if display else None
                if monitor is None and display and display.get_n_monitors() > 0:
                    monitor = display.get_monitor(0)
                if monitor:
                    wa = monitor.get_workarea()
                    dpi = screen.get_resolution() if screen else 96.0
                    dpi_font_scale = max(1.0, (dpi / 96.0) if dpi and dpi > 0 else 1.0)
                    # On large unscaled 2K/4K/8K screens (logical height >= 1350), boost both fonts & layout
                    res_scale = 1.0
                    if wa.height >= 1350:
                        res_scale = min(2.2, max(1.15, wa.height / 1200.0))
                    self._layout_scale = max(dpi_font_scale, res_scale)
                    self._font_scale = res_scale if res_scale > dpi_font_scale else 1.0
                    win_w = min(round(780 * self._layout_scale), max(620, wa.width - 48))
                    win_h = min(round(640 * self._layout_scale), max(460, wa.height - 120))
            except Exception:
                pass
            self.set_default_size(win_w, win_h)
            self.set_size_request(min(600, win_w), min(400, win_h))
            self.set_position(Gtk.WindowPosition.CENTER)

            self._busy = False
            self._action_widgets: List[Gtk.Widget] = []
            self._feature_labels: List[Tuple[Gtk.Label, Gtk.Label]] = []

            self._apply_css()
            self._setup_headerbar()

            detected = find_game_executables()
            self._build_layout(detected)
            self._apply_translations()

            self._append_log(tr("log.init", self._lang))
            if detected:
                self._append_log(
                    tr("log.detected", self._lang, count=len(detected), path=detected[0])
                )
            else:
                self._append_log(tr("log.not_detected", self._lang))

        def _apply_css(self) -> None:
            provider = Gtk.CssProvider()
            css_text = build_app_css(font_scale=self._font_scale, layout_scale=self._layout_scale)
            provider.load_from_data(css_text.encode("utf-8"))
            Gtk.StyleContext.add_provider_for_screen(
                Gdk.Screen.get_default(),
                provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )

        def _setup_headerbar(self) -> None:
            self._header = Gtk.HeaderBar()
            self._header.set_show_close_button(True)
            self._header.get_style_context().add_class("wiz-header")

            self._lang_btn = Gtk.Button(label=tr("lang.toggle", self._lang))
            self._lang_btn.get_style_context().add_class("btn-small")
            self._lang_btn.connect("clicked", lambda *_: self._toggle_language())
            self._header.pack_end(self._lang_btn)

            self.set_titlebar(self._header)

        def _build_layout(self, detected: List[str]) -> None:
            outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            self.add(outer)

            page_scroll = Gtk.ScrolledWindow()
            page_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

            body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=max(5, round(7 * self._layout_scale)))
            body.get_style_context().add_class("content-root")
            page_scroll.add(body)
            outer.pack_start(page_scroll, True, True, 0)

            self._hero = HeroBanner(
                lang=self._lang,
                height=round(82 * self._layout_scale),
                radius=round(10 * self._layout_scale),
            )
            self._hero.get_style_context().add_class("hero-frame")
            body.pack_start(self._hero, False, False, 0)

            body.pack_start(self._build_exe_panel(detected), False, False, 0)
            body.pack_start(self._build_features_panel(), False, False, 0)
            body.pack_start(self._build_actions(), False, False, 0)
            body.pack_start(self._build_log_panel(), True, True, 0)
            outer.pack_end(self._build_statusbar(), False, False, 0)

        def _build_exe_panel(self, detected: List[str]) -> Gtk.Widget:
            panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
            panel.get_style_context().add_class("glass-panel")

            top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            self._sec1_title = Gtk.Label()
            self._sec1_title.get_style_context().add_class("section-title")
            top.pack_start(self._sec1_title, False, False, 0)

            self._exe_pill = Gtk.Label()
            self._exe_pill.get_style_context().add_class("pill-warn")
            top.pack_end(self._exe_pill, False, False, 0)

            target_hint = Gtk.Label(label="LoLS_win32.exe")
            target_hint.get_style_context().add_class("section-hint")
            top.pack_end(target_hint, False, False, 6)
            panel.pack_start(top, False, False, 0)

            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            self._exe_combo = Gtk.ComboBoxText.new_with_entry()
            for item in detected:
                self._exe_combo.append_text(item)
            self._exe_entry = self._exe_combo.get_child()
            if detected:
                self._exe_entry.set_text(detected[0])
            self._exe_entry.connect("changed", lambda *_: self._refresh_status())
            row.pack_start(self._exe_combo, True, True, 0)

            self._detect_btn = Gtk.Button()
            self._detect_btn.get_style_context().add_class("btn-small")
            self._detect_btn.connect("clicked", lambda *_: self._on_autodetect())
            row.pack_start(self._detect_btn, False, False, 0)

            self._browse_btn = Gtk.Button()
            self._browse_btn.get_style_context().add_class("btn-small")
            self._browse_btn.connect("clicked", lambda *_: self._on_browse())
            row.pack_start(self._browse_btn, False, False, 0)

            self._action_widgets.extend([self._exe_combo, self._detect_btn, self._browse_btn])
            panel.pack_start(row, False, False, 0)

            info_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            self._status_label = Gtk.Label()
            self._status_label.set_xalign(0.0)
            self._status_label.set_ellipsize(Pango.EllipsizeMode.END)
            self._status_label.get_style_context().add_class("status-text")
            info_row.pack_start(self._status_label, True, True, 0)

            self._size_label = Gtk.Label()
            self._size_label.get_style_context().add_class("section-hint")
            info_row.pack_end(self._size_label, False, False, 0)
            panel.pack_start(info_row, False, False, 0)

            return panel

        def _build_features_panel(self) -> Gtk.Widget:
            panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            panel.get_style_context().add_class("glass-panel")

            hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            self._sec2_title = Gtk.Label()
            self._sec2_title.get_style_context().add_class("section-title")
            hdr.pack_start(self._sec2_title, False, False, 0)

            self._sec2_hint = Gtk.Label()
            self._sec2_hint.get_style_context().add_class("section-hint")
            hdr.pack_end(self._sec2_hint, False, False, 0)
            panel.pack_start(hdr, False, False, 0)

            grid = Gtk.Grid()
            grid.set_column_homogeneous(True)
            grid.set_column_spacing(8)
            grid.set_row_spacing(5)
            self._feature_cards: List[Gtk.Widget] = []
            self._feature_labels = []

            for idx, (feat_title, feat_desc) in enumerate(get_features(self._lang)):
                card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
                card.get_style_context().add_class("feature-card")

                title_lbl = Gtk.Label(label=f"✓ {feat_title}")
                title_lbl.set_xalign(0.0)
                title_lbl.get_style_context().add_class("feature-title")

                desc_lbl = Gtk.Label(label=feat_desc)
                desc_lbl.set_xalign(0.0)
                desc_lbl.set_line_wrap(True)
                desc_lbl.get_style_context().add_class("feature-desc")

                card.pack_start(title_lbl, False, False, 0)
                card.pack_start(desc_lbl, False, False, 0)
                grid.attach(card, idx % 2, idx // 2, 1, 1)
                self._feature_cards.append(card)
                self._feature_labels.append((title_lbl, desc_lbl))

            panel.pack_start(grid, False, False, 0)
            return panel

        def _build_actions(self) -> Gtk.Widget:
            bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)

            self._install_btn = Gtk.Button()
            self._install_btn.get_style_context().add_class("btn-primary")
            self._install_btn.connect("clicked", lambda *_: self._on_install())

            self._restore_btn = Gtk.Button()
            self._restore_btn.get_style_context().add_class("btn-secondary")
            self._restore_btn.connect("clicked", lambda *_: self._on_restore())

            self._open_dir_btn = Gtk.Button()
            self._open_dir_btn.get_style_context().add_class("btn-secondary")
            self._open_dir_btn.connect("clicked", lambda *_: self._on_open_folder())

            self._action_widgets.extend([self._install_btn, self._restore_btn, self._open_dir_btn])
            bar.pack_start(self._install_btn, True, True, 0)
            bar.pack_start(self._restore_btn, False, False, 0)
            bar.pack_start(self._open_dir_btn, False, False, 0)
            return bar

        def _build_log_panel(self) -> Gtk.Widget:
            panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            panel.get_style_context().add_class("glass-panel")

            hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            self._log_title = Gtk.Label()
            self._log_title.get_style_context().add_class("section-title")
            hdr.pack_start(self._log_title, False, False, 0)

            self._export_btn = Gtk.Button()
            self._export_btn.get_style_context().add_class("btn-small")
            self._export_btn.connect("clicked", lambda *_: self._on_export_log())
            hdr.pack_end(self._export_btn, False, False, 0)

            self._clear_btn = Gtk.Button()
            self._clear_btn.get_style_context().add_class("btn-small")
            self._clear_btn.connect("clicked", lambda *_: self._log_buffer.set_text(""))
            hdr.pack_end(self._clear_btn, False, False, 0)
            panel.pack_start(hdr, False, False, 0)

            scroll = Gtk.ScrolledWindow()
            scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
            scroll.set_min_content_height(68)
            scroll.get_style_context().add_class("terminal-frame")

            self._log_view = Gtk.TextView()
            self._log_view.set_editable(False)
            self._log_view.set_cursor_visible(False)
            self._log_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
            self._log_view.get_style_context().add_class("log-view")
            self._log_buffer = self._log_view.get_buffer()
            self._log_buffer.create_tag("info", foreground="#60a5fa")
            self._log_buffer.create_tag("ok", foreground="#34d399")
            self._log_buffer.create_tag("err", foreground="#f87171")
            self._log_buffer.create_tag("warn", foreground="#fbbf24")
            self._log_buffer.create_tag("dim", foreground="#94a3b8")

            scroll.add(self._log_view)
            panel.pack_start(scroll, True, True, 0)
            return panel

        def _build_statusbar(self) -> Gtk.Widget:
            bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            bar.get_style_context().add_class("status-bar")

            self._footer_status = Gtk.Label()
            self._footer_status.get_style_context().add_class("status-ok")
            bar.pack_start(self._footer_status, False, False, 0)

            self._footer_right = Gtk.Label()
            self._footer_right.get_style_context().add_class("section-hint")
            bar.pack_end(self._footer_right, False, False, 0)
            return bar

        def set_language(self, lang: str) -> None:
            """Switch the UI language dynamically between English ('en') and Japanese ('ja')."""
            self._lang = "ja" if lang == "ja" else "en"
            self._apply_translations()

        def _toggle_language(self) -> None:
            self.set_language("ja" if self._lang == "en" else "en")

        def _apply_translations(self) -> None:
            self.set_title(tr("window.title", self._lang))
            self._header.set_title(tr("window.title", self._lang))
            self._header.set_subtitle(tr("window.subtitle", self._lang))
            self._lang_btn.set_label(tr("lang.toggle", self._lang))
            self._hero.set_language(self._lang)

            self._sec1_title.set_text(tr("sec1.title", self._lang))
            self._exe_entry.set_placeholder_text(tr("sec1.placeholder", self._lang))
            self._detect_btn.set_label(tr("sec1.autodetect", self._lang))
            self._browse_btn.set_label(tr("sec1.browse", self._lang))

            self._sec2_title.set_text(tr("sec2.title", self._lang))
            self._sec2_hint.set_text(tr("sec2.hint", self._lang))
            for (title_lbl, desc_lbl), (ft, fd) in zip(self._feature_labels, get_features(self._lang)):
                title_lbl.set_text(f"✓ {ft}")
                desc_lbl.set_text(fd)

            self._install_btn.set_label(tr("btn.install", self._lang))
            self._restore_btn.set_label(tr("btn.restore", self._lang))
            self._open_dir_btn.set_label(tr("btn.open_folder", self._lang))

            self._log_title.set_text(tr("log.title", self._lang))
            self._clear_btn.set_label(tr("log.clear", self._lang))
            self._export_btn.set_label(tr("log.export", self._lang))

            self._footer_status.set_text(
                tr("footer.busy" if self._busy else "footer.ready", self._lang)
            )
            self._footer_right.set_text(tr("footer.right", self._lang))
            self._refresh_status()

        def _refresh_status(self) -> None:
            exe = self._exe_entry.get_text().strip()
            status_key = get_install_status_key(exe)
            status_text = tr(f"status.{status_key}", self._lang)
            self._status_label.set_text(tr("sec1.status_prefix", self._lang, status=status_text))
            self._size_label.set_text(
                tr("sec1.size_prefix", self._lang, size=format_file_size(exe))
            )

            pctx = self._exe_pill.get_style_context()
            for cls in ("pill-ok", "pill-warn", "pill-err"):
                pctx.remove_class(cls)

            if os.path.isfile(exe):
                if status_key.startswith("installed"):
                    self._exe_pill.set_text(tr("pill.patched", self._lang))
                    pctx.add_class("pill-ok")
                else:
                    self._exe_pill.set_text(tr("pill.valid", self._lang))
                    pctx.add_class("pill-warn")
            else:
                self._exe_pill.set_text(tr("pill.missing", self._lang))
                pctx.add_class("pill-err")

        def _append_log(self, msg: str) -> None:
            def _do() -> bool:
                line = f"[{datetime.now().strftime('%H:%M:%S')}] {msg}\n"
                tag = "dim"
                if any(k in msg for k in ("[-]", "ERROR", "Failed", "fail")):
                    tag = "err"
                elif any(k in msg for k in ("[+]", "SUCCESS", "Restored", "successfully")):
                    tag = "ok"
                elif any(k in msg for k in ("[INIT]", "[INFO]", "[*]")):
                    tag = "info"
                elif "[!]" in msg:
                    tag = "warn"

                end_iter = self._log_buffer.get_end_iter()
                self._log_buffer.insert_with_tags_by_name(end_iter, line, tag)
                mark = self._log_buffer.create_mark(None, self._log_buffer.get_end_iter(), False)
                self._log_view.scroll_to_mark(mark, 0.0, False, 0.0, 0.0)
                return False

            GLib.idle_add(_do)

        def _set_busy(self, busy: bool) -> None:
            def _do() -> bool:
                self._busy = busy
                for widget in self._action_widgets:
                    widget.set_sensitive(not busy)
                fctx = self._footer_status.get_style_context()
                fctx.remove_class("status-ok")
                fctx.remove_class("status-err")
                fctx.remove_class("status-text")
                if busy:
                    self._footer_status.set_text(tr("footer.busy", self._lang))
                    fctx.add_class("status-text")
                else:
                    self._footer_status.set_text(tr("footer.ready", self._lang))
                    fctx.add_class("status-ok")
                return False

            GLib.idle_add(_do)

        def _configure_non_minmax_dialog(self, dlg: Gtk.Dialog) -> None:
            configure_non_minmax_dialog(Gdk, self, dlg)

        def _show_dialog(self, title: str, message: str, is_error: bool = False) -> None:
            show_message_dialog(Gdk, Gtk, self, title, message, is_error=is_error, lang=self._lang)

        def _on_autodetect(self) -> None:
            detected = find_game_executables()
            self._exe_combo.remove_all()
            for item in detected:
                self._exe_combo.append_text(item)
            if detected:
                self._exe_entry.set_text(detected[0])
                self._append_log(
                    tr("log.detected", self._lang, count=len(detected), path=detected[0])
                )
            else:
                self._append_log(tr("log.not_detected", self._lang))
            self._refresh_status()

        def _on_browse(self) -> None:
            chosen = choose_executable_dialog(
                Gdk, Gtk, self, self._exe_entry.get_text().strip(), lang=self._lang
            )
            if chosen:
                self._exe_entry.set_text(chosen)
                self._append_log(tr("log.selected", self._lang, path=chosen))

        def _on_open_folder(self) -> None:
            exe = self._exe_entry.get_text().strip()
            folder = os.path.dirname(exe) if exe and os.path.isdir(os.path.dirname(exe)) else ROOT_DIR
            try:
                open_directory(folder)
                self._append_log(tr("log.opened_folder", self._lang, path=folder))
            except Exception as exc:
                self._append_log(tr("log.open_folder_err", self._lang, err=exc))

        def _on_export_log(self) -> None:
            dest = choose_save_log_dialog(Gdk, Gtk, self, lang=self._lang)
            if dest:
                start, end = self._log_buffer.get_bounds()
                text = self._log_buffer.get_text(start, end, False)
                with open(dest, "w", encoding="utf-8") as f:
                    f.write(text)
                self._append_log(tr("log.exported", self._lang, path=dest))

        def _run_async(self, fn: Callable[[], bool]) -> None:
            if self._busy:
                return
            self._set_busy(True)

            def worker() -> None:
                try:
                    ok = fn()
                    GLib.idle_add(self._refresh_status)
                    if ok:
                        GLib.idle_add(
                            self._show_dialog,
                            tr("dlg.done_title", self._lang),
                            tr("dlg.done_msg", self._lang),
                            False,
                        )
                    else:
                        GLib.idle_add(
                            self._show_dialog,
                            tr("dlg.error_title", self._lang),
                            tr("dlg.error_msg", self._lang),
                            True,
                        )
                except Exception as exc:
                    self._append_log(f"[-] Exception: {exc}")
                    GLib.idle_add(
                        self._show_dialog,
                        tr("dlg.error_title", self._lang),
                        str(exc),
                        True,
                    )
                finally:
                    self._set_busy(False)

            threading.Thread(target=worker, daemon=True).start()

        def _on_install(self) -> None:
            exe = self._exe_entry.get_text().strip()
            if not exe:
                self._show_dialog(
                    tr("dlg.missing_title", self._lang),
                    tr("dlg.missing_msg", self._lang),
                    is_error=True,
                )
                return
            self._run_async(lambda: install_mod(exe, rebuild=False, log=self._append_log))

        def _on_restore(self) -> None:
            exe = self._exe_entry.get_text().strip()
            if not exe:
                self._show_dialog(
                    tr("dlg.missing_title", self._lang),
                    tr("dlg.missing_msg", self._lang),
                    is_error=True,
                )
                return
            self._run_async(lambda: restore_backup(exe, log=self._append_log))

    return Gdk, GLib, Gtk, InstallerWindow
