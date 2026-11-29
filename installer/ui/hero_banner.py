"""Hero artwork banner widget for the Wizardry: LoLS installer window."""

import os
from typing import Optional

from installer.config import HERO_IMAGE_PATH
from installer.i18n import tr


def make_hero_banner_class(Gdk, GdkPixbuf, Gtk):
    """Build and return the `HeroBanner` GTK Overlay widget class."""

    class HeroBanner(Gtk.Overlay):
        """Dark dungeon hero banner with left-to-right gradient scrim and badges."""

        def __init__(self, lang: str = "en", height: int = 82, radius: float = 10.0) -> None:
            super().__init__()
            self._radius = radius
            self.set_size_request(-1, height)
            self._pixbuf: Optional[GdkPixbuf.Pixbuf] = None
            if os.path.isfile(HERO_IMAGE_PATH):
                try:
                    self._pixbuf = GdkPixbuf.Pixbuf.new_from_file(HERO_IMAGE_PATH)
                except Exception:
                    self._pixbuf = None

            canvas = Gtk.DrawingArea()
            canvas.set_size_request(-1, height)
            canvas.connect("draw", self._on_draw)
            self.add(canvas)

            text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            text_box.set_valign(Gtk.Align.CENTER)
            text_box.set_halign(Gtk.Align.START)
            text_box.set_margin_start(18)
            text_box.set_margin_end(18)

            badge_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            self._b1 = Gtk.Label()
            self._b1.get_style_context().add_class("badge-red")
            self._b2 = Gtk.Label()
            self._b2.get_style_context().add_class("badge-blue")
            self._b3 = Gtk.Label()
            self._b3.get_style_context().add_class("badge-gold")
            badge_row.pack_start(self._b1, False, False, 0)
            badge_row.pack_start(self._b2, False, False, 0)
            badge_row.pack_start(self._b3, False, False, 4)

            self._title = Gtk.Label()
            self._title.set_xalign(0.0)
            self._title.get_style_context().add_class("hero-title")

            self._subtitle = Gtk.Label()
            self._subtitle.set_xalign(0.0)
            self._subtitle.get_style_context().add_class("hero-subtitle")

            text_box.pack_start(badge_row, False, False, 0)
            text_box.pack_start(self._title, False, False, 0)
            text_box.pack_start(self._subtitle, False, False, 0)
            self.add_overlay(text_box)

            self.set_language(lang)

        def set_language(self, lang: str) -> None:
            """Update banner badges and typography for the active language."""
            self._b1.set_text(tr("hero.badge_unofficial", lang))
            self._b2.set_text(tr("hero.badge_enhancement", lang))
            self._b3.set_text(tr("hero.badge_gold", lang))
            self._title.set_text(tr("hero.title", lang))
            self._subtitle.set_text(tr("hero.subtitle", lang))

        def _on_draw(self, widget, cr) -> bool:
            alloc = widget.get_allocation()
            w, h = max(1, alloc.width), max(1, alloc.height)

            r = self._radius
            cr.new_sub_path()
            cr.arc(w - r, r, r, -1.5708, 0)
            cr.arc(w - r, h - r, r, 0, 1.5708)
            cr.arc(r, h - r, r, 1.5708, 3.14159)
            cr.arc(r, r, r, 3.14159, 4.71239)
            cr.close_path()
            cr.clip()

            cr.set_source_rgb(0.016, 0.020, 0.035)
            cr.paint()

            if self._pixbuf is not None:
                cw, ch = self._pixbuf.get_width(), self._pixbuf.get_height()
                scale = min((w * 0.52) / cw, h / ch)
                sw, sh = max(1, int(cw * scale)), max(1, int(ch * scale))
                scaled = self._pixbuf.scale_simple(sw, sh, GdkPixbuf.InterpType.BILINEAR)
                ox = max(w * 0.48, w - sw)
                oy = (h - sh) / 2.0
                Gdk.cairo_set_source_pixbuf(cr, scaled, ox, oy)
                cr.paint_with_alpha(0.95)

            import cairo

            grad = cairo.LinearGradient(0, 0, w, 0)
            grad.add_color_stop_rgba(0.0, 0.016, 0.020, 0.035, 1.0)
            grad.add_color_stop_rgba(0.52, 0.016, 0.020, 0.035, 0.88)
            grad.add_color_stop_rgba(0.68, 0.0, 0.0, 0.0, 0.15)
            grad.add_color_stop_rgba(1.0, 0.0, 0.0, 0.0, 0.10)
            cr.set_source(grad)
            cr.paint()

            vgrad = cairo.LinearGradient(0, 0, 0, h)
            vgrad.add_color_stop_rgba(0.0, 0.016, 0.020, 0.035, 0.20)
            vgrad.add_color_stop_rgba(1.0, 0.016, 0.020, 0.035, 0.35)
            cr.set_source(vgrad)
            cr.paint()

            cr.set_source_rgba(0.137, 0.165, 0.231, 1.0)
            cr.set_line_width(1.5)
            cr.new_sub_path()
            cr.arc(w - r, r, r, -1.5708, 0)
            cr.arc(w - r, h - r, r, 0, 1.5708)
            cr.arc(r, h - r, r, 1.5708, 3.14159)
            cr.arc(r, r, r, 3.14159, 4.71239)
            cr.close_path()
            cr.stroke()
            return False

    return HeroBanner
