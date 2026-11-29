"""Reusable rounded-corner Tkinter Canvas primitives matching the Stitch UI theme."""

import tkinter as tk
from typing import Callable, Optional, Tuple


def draw_rounded_rect(
    canvas: tk.Canvas,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    radius: float,
    fill: str,
    outline: str = "",
    width: int = 1,
    tag: str = "shape",
    border_tag: Optional[str] = None,
) -> None:
    """Draw a rounded rectangle using true circular corner arcs + straight borders."""
    r = max(1.0, min(radius, (x2 - x1) / 2.0, (y2 - y1) / 2.0))
    d = 2.0 * r

    if fill:
        # Four filled corner circles + two overlapping center rectangles
        for cx1, cy1, cx2, cy2 in (
            (x1, y1, x1 + d, y1 + d),
            (x2 - d, y1, x2, y1 + d),
            (x1, y2 - d, x1 + d, y2),
            (x2 - d, y2 - d, x2, y2),
        ):
            canvas.create_oval(cx1, cy1, cx2, cy2, fill=fill, outline=fill, width=0, tags=tag)
        canvas.create_rectangle(x1 + r, y1, x2 - r, y2, fill=fill, outline=fill, width=0, tags=tag)
        canvas.create_rectangle(x1, y1 + r, x2, y2 - r, fill=fill, outline=fill, width=0, tags=tag)

    btag = border_tag or tag
    if outline and width > 0:
        for ax1, ay1, ax2, ay2, start in (
            (x2 - d, y1, x2, y1 + d, 0),
            (x1, y1, x1 + d, y1 + d, 90),
            (x1, y2 - d, x1 + d, y2, 180),
            (x2 - d, y2 - d, x2, y2, 270),
        ):
            canvas.create_arc(
                ax1, ay1, ax2, ay2,
                start=start, extent=90, style=tk.ARC,
                outline=outline, width=width, tags=btag,
            )
        for lx1, ly1, lx2, ly2 in (
            (x1 + r, y1, x2 - r, y1),
            (x1 + r, y2, x2 - r, y2),
            (x1, y1 + r, x1, y2 - r),
            (x2, y1 + r, x2, y2 - r),
        ):
            canvas.create_line(lx1, ly1, lx2, ly2, fill=outline, width=width, tags=btag)


class RoundedPanel(tk.Canvas):
    """Rounded container panel hosting an embedded `inner` Tkinter Frame."""

    def __init__(
        self,
        parent: tk.Widget,
        bg_outer: str,
        bg_fill: str,
        border_color: str,
        radius: int = 10,
        padx: int = 12,
        pady: int = 8,
    ) -> None:
        super().__init__(parent, bg=bg_outer, highlightthickness=0, bd=0)
        self._bg_fill = bg_fill
        self._border_color = border_color
        self._radius = radius
        self._padx = padx
        self._pady = pady

        self.inner = tk.Frame(self, bg=bg_fill)
        self._win_id = self.create_window(padx, pady, window=self.inner, anchor="nw")
        self.bind("<Configure>", self._on_canvas_configure)
        self.inner.bind("<Configure>", self._on_inner_configure)

    def _on_inner_configure(self, _event: tk.Event) -> None:
        req_w = self.inner.winfo_reqwidth() + self._padx * 2
        req_h = self.inner.winfo_reqheight() + self._pady * 2
        self.configure(width=req_w, height=req_h)
        self._redraw(max(self.winfo_width(), req_w), max(self.winfo_height(), req_h))

    def _on_canvas_configure(self, event: tk.Event) -> None:
        inner_w = max(1, event.width - self._padx * 2)
        self.itemconfigure(self._win_id, width=inner_w)
        req_h = max(event.height, self.inner.winfo_reqheight() + self._pady * 2)
        self._redraw(event.width, req_h)

    def _redraw(self, w: int, h: int) -> None:
        if w < 6 or h < 6:
            return
        self.delete("bg_rect")
        self.delete("bg_border")
        draw_rounded_rect(
            self, 1, 1, w - 2, h - 2, self._radius,
            fill=self._bg_fill, outline=self._border_color, width=1,
            tag="bg_rect", border_tag="bg_border",
        )
        self.tag_lower("bg_rect")
        self.tag_raise("bg_border")


class RoundedButton(tk.Canvas):
    """Clickable rounded Tkinter button with hover and disabled styling."""

    def __init__(
        self,
        parent: tk.Widget,
        text: str,
        command: Callable[[], None],
        bg_outer: str,
        bg_fill: str,
        bg_hover: str,
        border_color: str,
        fg: str = "#ffffff",
        font: Tuple = ("TkDefaultFont", 9, "bold"),
        radius: int = 8,
        height: int = 34,
        padx: int = 16,
    ) -> None:
        super().__init__(parent, bg=bg_outer, height=height, highlightthickness=0, bd=0, cursor="hand2")
        self._text = text
        self._command = command
        self._bg_fill = bg_fill
        self._bg_hover = bg_hover
        self._border = border_color
        self._fg = fg
        self._font = font
        self._radius = radius
        self._height = height
        self._enabled = True
        self._hovered = False

        self.create_text(0, 0, text=text, font=font, fill=fg, tags="label")
        self._padx = padx
        self._sync_bounds()

        self.bind("<Configure>", lambda _e: self._redraw())
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonRelease-1>", self._on_click)

    def _sync_bounds(self) -> None:
        bbox = self.bbox("label")
        text_w = (bbox[2] - bbox[0]) if bbox else len(self._text) * 8
        text_h = (bbox[3] - bbox[1]) if bbox else 14
        self._effective_h = max(self._height, text_h + 10)
        self.configure(width=text_w + self._padx * 2, height=self._effective_h)

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        self.configure(cursor="hand2" if enabled else "arrow")
        self._redraw()

    def set_text(self, text: str, padx: Optional[int] = None) -> None:
        """Update button label and resize minimum width cleanly."""
        self._text = text
        if padx is not None:
            self._padx = padx
        self.itemconfigure("label", text=text)
        self._sync_bounds()
        self._redraw()

    def _on_enter(self, _e: tk.Event) -> None:
        self._hovered = True
        self._redraw()

    def _on_leave(self, _e: tk.Event) -> None:
        self._hovered = False
        self._redraw()

    def _on_click(self, event: tk.Event) -> None:
        if not self._enabled:
            return
        if 0 <= event.x <= self.winfo_width() and 0 <= event.y <= self.winfo_height():
            self._command()

    def _redraw(self) -> None:
        w = max(self.winfo_width(), self.winfo_reqwidth(), 20)
        h = max(self.winfo_height(), self._effective_h)
        self.delete("bg_rect")
        if self._enabled:
            fill = self._bg_hover if self._hovered else self._bg_fill
            border = self._border
            fg = self._fg
        else:
            fill = "#121722"
            border = "#1e293b"
            fg = "#475569"
        draw_rounded_rect(self, 1, 1, w - 2, h - 2, self._radius, fill=fill, outline=border, width=1, tag="bg_rect")
        self.tag_lower("bg_rect")
        self.coords("label", w / 2.0, h / 2.0)
        self.itemconfigure("label", fill=fg)


class RoundedPill(tk.Canvas):
    """Compact pill badge or status tag rendered with circular rounded ends."""

    def __init__(
        self,
        parent: tk.Widget,
        text: str,
        bg_outer: str,
        bg_fill: str,
        fg: str,
        border_color: Optional[str] = None,
        font: Tuple = ("TkDefaultFont", 8, "bold"),
        padx: int = 10,
        height: int = 20,
        radius: Optional[float] = None,
    ) -> None:
        super().__init__(parent, bg=bg_outer, height=height, highlightthickness=0, bd=0)
        self._bg_fill = bg_fill
        self._fg = fg
        self._border = border_color or bg_fill
        self._padx = padx
        self._height = height
        self._radius = radius
        self._font = font
        self._effective_h = height
        self.create_text(0, 0, text=text, font=font, fill=fg, tags="label")
        self.bind("<Configure>", lambda _e: self._redraw())
        self.set_state(text, bg_fill, fg, border_color)

    def set_state(self, text: str, bg_fill: str, fg: str, border_color: Optional[str] = None) -> None:
        self._bg_fill = bg_fill
        self._fg = fg
        self._border = border_color or bg_fill
        self.itemconfigure("label", text=text, fill=fg)
        bbox = self.bbox("label")
        text_w = (bbox[2] - bbox[0]) if bbox else len(text) * 7
        text_h = (bbox[3] - bbox[1]) if bbox else 12
        self._effective_h = max(self._height, text_h + 6)
        self.configure(width=text_w + self._padx * 2, height=self._effective_h)
        self._redraw()

    def _redraw(self) -> None:
        w = max(self.winfo_width(), self.winfo_reqwidth(), 20)
        h = max(self.winfo_height(), self._effective_h)
        r = self._radius if self._radius is not None else (h - 2) / 2.0
        self.delete("pill_bg")
        draw_rounded_rect(self, 1, 1, w - 2, h - 2, r, fill=self._bg_fill, outline=self._border, width=1, tag="pill_bg")
        self.tag_lower("pill_bg")
        self.coords("label", w / 2.0, h / 2.0)
