"""Tests for the installer subproject GTK 3 Stitch UI, sizing, dialogs, and assets."""

import os
import subprocess
import sys
import tempfile
import unittest

import installer.backend as installer_backend
import installer.config as installer_config
import installer.i18n as installer_i18n
import installer.styles as installer_styles
import installer.ui as installer_ui
from installer.ui.tk_window import compute_tk_scale

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERO_JPG = os.path.join(ROOT_DIR, "installer", "assets", "hero.jpg")
APP_ICON = os.path.join(ROOT_DIR, "installer", "assets", "app_icon.png")
BUILD_SCRIPT = os.path.join(ROOT_DIR, "installer", "packaging", "build_appimage.sh")
APPIMAGE = os.path.join(ROOT_DIR, "WizLoLS-Installer-x86_64.AppImage")
HAS_DISPLAY = False
try:
    _, _, _Gtk, _ = installer_ui.get_gtk_classes()
    HAS_DISPLAY = bool(_Gtk.init_check()[0])
except Exception:
    HAS_DISPLAY = False

HAS_TK_DISPLAY = False
try:
    import tkinter as _tk

    _probe = _tk.Tk()
    _probe.destroy()
    HAS_TK_DISPLAY = True
except Exception:
    HAS_TK_DISPLAY = False


class TestInstallerUICore(unittest.TestCase):
    def test_format_file_size(self) -> None:
        with tempfile.NamedTemporaryFile() as f:
            f.write(b"\x00" * 4096)
            f.flush()
            self.assertEqual(installer_config.format_file_size(f.name), "4 KB")
        self.assertEqual(installer_config.format_file_size("/nonexistent/file.exe"), "—")

    def test_cli_check_skips_gi_import_and_detects_cleanly(self) -> None:
        res = subprocess.run(
            [
                sys.executable,
                "-c",
                "import sys; from installer.cli import run_cli; "
                "assert run_cli(['--check']); assert 'gi' not in sys.modules",
            ],
            cwd=ROOT_DIR,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("OK", res.stdout)

    def test_assets_and_appimage_packaging(self) -> None:
        self.assertTrue(os.path.isfile(HERO_JPG), "Bundled hero artwork must exist")
        with open(HERO_JPG, "rb") as f:
            self.assertEqual(f.read(3), b"\xff\xd8\xff", "hero.jpg must be a valid JPEG")
        self.assertTrue(os.path.isfile(APP_ICON), "Bundled app_icon.png must exist")
        with open(APP_ICON, "rb") as f:
            hdr = f.read(24)
            self.assertEqual(hdr[:8], b"\x89PNG\r\n\x1a\n")
            w = int.from_bytes(hdr[16:20], "big")
            h = int.from_bytes(hdr[20:24], "big")
            self.assertEqual((w, h), (256, 256))
        with open(BUILD_SCRIPT, "r", encoding="utf-8") as f:
            script = f.read()
            self.assertIn("installer/assets", script)
            self.assertIn("app_icon.png", script)
        if sys.platform.startswith("linux") and os.path.isfile(APPIMAGE):
            env = dict(os.environ)
            env.setdefault("APPIMAGE_EXTRACT_AND_RUN", "1")
            res = subprocess.run([APPIMAGE, "--check"], env=env, capture_output=True, text=True, check=True)
            self.assertIn("OK", res.stdout)


@unittest.skipUnless(HAS_DISPLAY, "Graphical display required for GTK window tests")
class TestInstallerUIGtkWindow(unittest.TestCase):
    def setUp(self) -> None:
        self.Gdk, self.GLib, self.Gtk, InstallerWindow = installer_ui.get_gtk_classes()
        self.win = InstallerWindow()
        self.win.show_all()
        self._pump_events()

    def tearDown(self) -> None:
        self.win.destroy()
        self._pump_events()

    def _pump_events(self) -> None:
        while self.Gtk.events_pending():
            self.Gtk.main_iteration_do(False)

    def test_window_fits_display_without_vertical_overflow(self) -> None:
        icon = self.win.get_icon()
        self.assertIsNotNone(icon)
        self.assertEqual((icon.get_width(), icon.get_height()), (256, 256))

        w, h = self.win.get_size()
        self.assertLessEqual(w, 800)
        self.assertLessEqual(h, 660)

        outer = self.win.get_child()
        scrolled = [c for c in outer.get_children() if isinstance(c, self.Gtk.ScrolledWindow)]
        self.assertEqual(len(scrolled), 1)
        vadj = scrolled[0].get_vadjustment()
        self.assertLessEqual(
            vadj.get_upper(),
            vadj.get_page_size() + 2,
            f"Layout overflows scrolled viewport: upper={vadj.get_upper()} page={vadj.get_page_size()}",
        )

    def test_feature_list_rendered_and_dialog_is_non_minmax(self) -> None:
        self.assertEqual(len(self.win._feature_cards), len(installer_config.MOD_FEATURES))
        self.assertGreaterEqual(len(self.win._feature_cards), 4)
        self.assertFalse(hasattr(self.win, "_mode"))
        self.assertFalse(hasattr(self.win, "_rebuild_check"))
        self.assertFalse(hasattr(self.win, "_fps_combo"))

        dlg = self.Gtk.Dialog(title="Test", parent=self.win)
        self.win._configure_non_minmax_dialog(dlg)
        try:
            self.assertTrue(dlg.get_modal())
            self.assertFalse(dlg.get_resizable())
            self.assertEqual(dlg.get_type_hint(), self.Gdk.WindowTypeHint.DIALOG)
            self.assertTrue(dlg.get_skip_taskbar_hint())
            self.assertEqual(dlg.get_transient_for(), self.win)
        finally:
            dlg.destroy()

    def test_log_append_and_clear(self) -> None:
        self.win._append_log("[+] Test entry")
        self._pump_events()
        start, end = self.win._log_buffer.get_bounds()
        text = self.win._log_buffer.get_text(start, end, False)
        self.assertIn("[+] Test entry", text)
        self.win._log_buffer.set_text("")
        start, end = self.win._log_buffer.get_bounds()
        self.assertEqual(self.win._log_buffer.get_text(start, end, False), "")

    def test_gtk_window_switches_en_and_ja_without_overflow(self) -> None:
        self.win.set_language("ja")
        self._pump_events()
        self.assertEqual(self.win._install_btn.get_label(), installer_i18n.tr("btn.install", "ja"))
        self.assertEqual(self.win._hero._title.get_text(), installer_i18n.tr("hero.title", "ja"))
        outer = self.win.get_child()
        scrolled = [c for c in outer.get_children() if isinstance(c, self.Gtk.ScrolledWindow)][0]
        vadj = scrolled.get_vadjustment()
        self.assertLessEqual(
            vadj.get_upper(),
            vadj.get_page_size() + 2,
            f"Japanese layout overflows scrolled viewport: upper={vadj.get_upper()} page={vadj.get_page_size()}",
        )
        self.win.set_language("en")
        self._pump_events()
        self.assertEqual(self.win._install_btn.get_label(), installer_i18n.tr("btn.install", "en"))


class TestInstallerCrossPlatform(unittest.TestCase):
    def test_i18n_catalog_completeness_and_locale_detection(self) -> None:
        self.assertEqual(
            set(installer_i18n.TRANSLATIONS["en"].keys()),
            set(installer_i18n.TRANSLATIONS["ja"].keys()),
        )
        self.assertEqual(
            len(installer_i18n.get_features("en")),
            len(installer_i18n.get_features("ja")),
        )
        self.assertEqual(installer_i18n.normalize_lang("jp"), "ja")
        self.assertEqual(installer_i18n.normalize_lang("ja_JP.UTF-8"), "ja")
        self.assertEqual(installer_i18n.normalize_lang("en_US.UTF-8"), "en")

        old_env = os.environ.get("WIZLOLS_LANG")
        try:
            os.environ["WIZLOLS_LANG"] = "ja_JP.UTF-8"
            self.assertEqual(installer_i18n.detect_system_language(), "ja")
            os.environ["WIZLOLS_LANG"] = "en_US.UTF-8"
            self.assertEqual(installer_i18n.detect_system_language(), "en")
        finally:
            if old_env is None:
                os.environ.pop("WIZLOLS_LANG", None)
            else:
                os.environ["WIZLOLS_LANG"] = old_env

    def test_hidpi_scaling_for_2k_4k_8k_and_css(self) -> None:
        # Steam Deck / 1080p baseline stays at 1.0x
        scale_deck, boost_deck, w_deck, h_deck = compute_tk_scale(96.0, 1280, 800)
        self.assertEqual((scale_deck, boost_deck, w_deck, h_deck), (1.0, 1.0, 790, 640))

        # 2K & 4K unscaled monitors expand proportionally for readability
        scale_2k, boost_2k, w_2k, h_2k = compute_tk_scale(96.0, 2560, 1440)
        self.assertGreater(scale_2k, 1.1)
        self.assertGreater(boost_2k, 1.1)
        self.assertGreater(w_2k, 790)

        scale_4k, boost_4k, w_4k, h_4k = compute_tk_scale(96.0, 3840, 2160)
        self.assertGreater(scale_4k, scale_2k)
        self.assertLessEqual(w_4k, int(3840 * 0.92))
        self.assertLessEqual(h_4k, int(2160 * 0.88))

        # 8K with 300% OS DPI scaling scales cleanly by 3x without clipping
        scale_8k, boost_8k, w_8k, h_8k = compute_tk_scale(288.0, 7680, 4320)
        self.assertEqual(scale_8k, 3.0)
        self.assertEqual(boost_8k, 1.0)
        self.assertEqual((w_8k, h_8k), (790 * 3, 640 * 3))

        # GTK CSS scales pt fonts and px padding while keeping 1px borders and 99px pills
        scaled_css = installer_styles.build_app_css(font_scale=1.5, layout_scale=1.5)
        self.assertIn("15.0pt", scaled_css)
        self.assertIn("border: 1px", scaled_css)
        self.assertIn("border-radius: 99px", scaled_css)

    def test_parse_steam_library_folders_vdf(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            vdf_path = os.path.join(tmpdir, "libraryfolders.vdf")
            with open(vdf_path, "w", encoding="utf-8") as f:
                f.write(
                    '"libraryfolders"\n{\n  "0"\n  {\n'
                    '    "path" "C:\\\\Program Files (x86)\\\\Steam"\n'
                    '  }\n  "1"\n  {\n    "path" "D:\\\\SteamLibrary"\n  }\n}\n'
                )
            self.assertEqual(
                installer_backend._parse_library_folders(vdf_path),
                [r"C:\Program Files (x86)\Steam", r"D:\SteamLibrary"],
            )


@unittest.skipUnless(HAS_TK_DISPLAY, "Graphical display and Tkinter required for Tk fallback tests")
class TestInstallerUITkFallback(unittest.TestCase):
    def test_tk_window_renders_features_and_logs(self) -> None:
        win = installer_ui.TkInstallerWindow(lang="en")
        try:
            win.root.update()
            self.assertEqual(len(win._feature_cards), len(installer_config.MOD_FEATURES))
            self.assertTrue(os.path.isfile(installer_config.HERO_TK_IMAGE_PATH))
            self.assertLessEqual(win.root.winfo_reqheight(), 660)
            win.set_language("ja")
            win.root.update()
            self.assertEqual(win._hero_title.cget("text"), installer_i18n.tr("hero.title", "ja"))
            self.assertLessEqual(win.root.winfo_reqheight(), 660)
            win.set_language("en")
            win.root.update()
            win._append_log("[+] Tk test entry")
            win.root.update()
            self.assertIn("[+] Tk test entry", win._log_text.get("1.0", "end"))
            win._clear_log()
            self.assertEqual(win._log_text.get("1.0", "end").strip(), "")
        finally:
            win.root.destroy()
