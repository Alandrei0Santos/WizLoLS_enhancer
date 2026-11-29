"""Cross-platform rounded Stitch-styled Tkinter fallback UI with HiDPI scaling."""

from datetime import datetime
import os
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Callable, List, Optional, Tuple

from installer.backend import (
    find_game_executables,
    get_install_status_key,
    install_mod,
    open_directory,
    restore_backup,
)
from installer.config import APP_ICON_PATH, HERO_TK_IMAGE_PATH, ROOT_DIR, format_file_size
from installer.i18n import detect_system_language, get_features, tr
from installer.ui.tk_widgets import RoundedButton, RoundedPanel, RoundedPill

BG_ROOT = "#0c0f17"
BG_HERO = "#090c14"
BG_PANEL = "#12161f"
BG_CARD = "#0d121c"
BG_INPUT = "#080b11"
BORDER = "#232a3b"
FG_TEXT = "#f8fafc"
FG_MUTED = "#94a3b8"
FG_BLUE = "#93c5fd"
FG_OK = "#34d399"
FG_WARN = "#fbbf24"
FG_ERR = "#f87171"

BASE_WIN_W = 790
BASE_WIN_H = 640


def _enable_windows_dpi_awareness() -> None:
    """Enable per-monitor/system DPI awareness on Windows before creating Tk root."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # type: ignore[attr-defined]
    except Exception:
        try:
            import ctypes

            ctypes.windll.user32.SetProcessDPIAware()  # type: ignore[attr-defined]
        except Exception:
            pass


def compute_tk_scale(dpi: float, screen_w: int, screen_h: int) -> Tuple[float, float, int, int]:
    """Compute `(layout_scale, font_boost, win_w, win_h)` for the active monitor DPI and size."""
    dpi_scale = max(1.0, (dpi / 96.0) if dpi > 0 else 1.0)
    res_scale = 1.0
    if screen_h >= 1350:
        res_scale = min(2.2, max(1.15, screen_h / 1200.0))

    raw_scale = max(dpi_scale, res_scale)
    max_fit = min((screen_w * 0.92) / BASE_WIN_W, (screen_h * 0.88) / BASE_WIN_H)
    scale = max(0.85, min(raw_scale, max_fit))

    font_boost = max(1.0, scale / dpi_scale)
    win_w = min(max(620, round(BASE_WIN_W * scale)), max(620, int(screen_w * 0.92)))
    win_h = min(max(460, round(BASE_WIN_H * scale)), max(460, int(screen_h * 0.88)))
    return scale, font_boost, win_w, win_h


def _scale_photo(img: tk.PhotoImage, scale: float) -> tk.PhotoImage:
    """Scale a PhotoImage cleanly with integer zoom/subsample ratios."""
    if scale < 1.18:
        return img
    num = max(1, min(12, round(scale * 4)))
    if num == 4:
        return img
    if num % 4 == 0:
        return img.zoom(num // 4, num // 4)
    if num % 2 == 0:
        return img.zoom(num // 2, num // 2).subsample(2, 2)
    return img.zoom(num, num).subsample(4, 4)


class TkInstallerWindow:
    """Rounded Stitch-themed Tkinter installer window for Windows & fallback hosts."""

    def __init__(self, root: Optional[tk.Tk] = None, lang: str = "") -> None:
        if root is None:
            _enable_windows_dpi_awareness()
            self.root = tk.Tk()
        else:
            self.root = root

        self._lang = lang or detect_system_language()
        self._init_scaling()

        self.root.title(tr("window.title", self._lang))
        self.root.configure(bg=BG_ROOT)
        self.root.geometry(f"{self._win_w}x{self._win_h}")
        self.root.minsize(min(self._win_w, self._px(680)), min(self._win_h, self._px(560)))

        self._busy = False
        self._icon_img: Optional[tk.PhotoImage] = None
        self._hero_img: Optional[tk.PhotoImage] = None
        self._action_buttons: List[RoundedButton] = []
        self._feature_cards: List[RoundedPanel] = []
        self._feature_labels: List[Tuple[tk.Label, tk.Label]] = []
        self._detected: List[str] = find_game_executables()

        if os.path.isfile(APP_ICON_PATH):
            try:
                self._icon_img = tk.PhotoImage(file=APP_ICON_PATH)
                self.root.iconphoto(True, self._icon_img)
            except tk.TclError:
                self._icon_img = None

        self._configure_ttk_theme()

        self._exe_var = tk.StringVar()
        self._status_var = tk.StringVar()
        self._size_var = tk.StringVar()
        self._footer_var = tk.StringVar()

        self._build_layout()
        self._apply_translations()
        self._exe_var.trace_add("write", lambda *_: self._refresh_status())

        self._append_log(tr("log.init", self._lang))
        if self._detected:
            self._append_log(
                tr("log.detected", self._lang, count=len(self._detected), path=self._detected[0])
            )
        else:
            self._append_log(tr("log.not_detected", self._lang))

    def _init_scaling(self) -> None:
        try:
            dpi = float(self.root.winfo_fpixels("1i"))
        except Exception:
            dpi = 96.0
        if sys.platform == "win32" and dpi > 0:
            try:
                self.root.tk.call("tk", "scaling", dpi / 72.0)
            except Exception:
                pass
        sw = max(800, self.root.winfo_screenwidth())
        sh = max(600, self.root.winfo_screenheight())
        self._scale, self._font_boost, self._win_w, self._win_h = compute_tk_scale(dpi, sw, sh)

    def _px(self, val: int) -> int:
        return max(1, round(val * self._scale))

    def _pt(self, val: int) -> int:
        return max(7, round(val * self._font_boost))

    def _configure_ttk_theme(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "Wiz.Vertical.TScrollbar",
            background="#232a3b",
            darkcolor="#12161f",
            lightcolor="#232a3b",
            troughcolor=BG_INPUT,
            bordercolor="#080b11",
            arrowcolor="#64748b",
            gripcount=0,
            borderwidth=0,
            width=self._px(10),
        )
        style.map(
            "Wiz.Vertical.TScrollbar",
            background=[("pressed", "#3b82f6"), ("active", "#334155"), ("!disabled", "#232a3b")],
            arrowcolor=[("active", "#e2e8f0"), ("!disabled", "#64748b")],
        )

    def _build_layout(self) -> None:
        self._build_statusbar()
        root_frame = tk.Frame(self.root, bg=BG_ROOT, padx=self._px(14), pady=self._px(9))
        root_frame.pack(fill=tk.BOTH, expand=True)

        self._build_hero(root_frame)
        self._build_exe_panel(root_frame)
        self._build_features_panel(root_frame)
        self._build_actions(root_frame)
        self._build_log_panel(root_frame)

    def _build_hero(self, parent: tk.Frame) -> None:
        hero = RoundedPanel(
            parent, BG_ROOT, BG_HERO, BORDER,
            radius=self._px(10), padx=self._px(14), pady=self._px(10),
        )
        hero.pack(fill=tk.X, pady=(0, self._px(7)))

        if os.path.isfile(HERO_TK_IMAGE_PATH):
            try:
                raw_hero = tk.PhotoImage(file=HERO_TK_IMAGE_PATH)
                self._hero_img = _scale_photo(raw_hero, self._scale)
                min_x = self._hero_img.width()
                art_id = hero.create_image(0, 0, image=self._hero_img, anchor="ne", tags="hero_art")
                hero.bind(
                    "<Configure>",
                    lambda e, aid=art_id, mx=min_x: (
                        hero.coords(aid, max(mx, e.width - 1), 1),
                        hero.tag_raise("hero_art"),
                        hero.tag_raise("bg_border"),
                    ),
                    add="+",
                )
            except tk.TclError:
                self._hero_img = None

        badges = tk.Frame(hero.inner, bg=BG_HERO)
        badges.pack(fill=tk.X, pady=(0, self._px(4)))

        self._b1 = RoundedPill(
            badges, "", BG_HERO, "#dc2626", "#ffffff",
            font=("TkDefaultFont", self._pt(8), "bold"),
            padx=self._px(8), height=self._px(21), radius=self._px(3),
        )
        self._b1.pack(side=tk.LEFT, padx=(0, self._px(6)))

        self._b2 = RoundedPill(
            badges, "", BG_HERO, "#182d69", FG_BLUE,
            border_color="#29569f", font=("TkDefaultFont", self._pt(8), "bold"),
            padx=self._px(8), height=self._px(21), radius=self._px(3),
        )
        self._b2.pack(side=tk.LEFT, padx=(0, self._px(8)))

        self._b3 = tk.Label(
            badges, bg=BG_HERO, fg="#fcd34d", font=("TkDefaultFont", self._pt(8), "bold"),
        )
        self._b3.pack(side=tk.LEFT)

        self._hero_title = tk.Label(
            hero.inner, bg=BG_HERO, fg="#ffffff",
            font=("TkDefaultFont", self._pt(13), "bold"), anchor="w",
        )
        self._hero_title.pack(fill=tk.X)
        self._hero_sub = tk.Label(
            hero.inner, bg=BG_HERO, fg="#cbd5e1",
            font=("TkDefaultFont", self._pt(8)), anchor="w",
        )
        self._hero_sub.pack(fill=tk.X)

    def _build_exe_panel(self, parent: tk.Frame) -> None:
        panel = RoundedPanel(
            parent, BG_ROOT, BG_PANEL, BORDER,
            radius=self._px(10), padx=self._px(12), pady=self._px(8),
        )
        panel.pack(fill=tk.X, pady=(0, self._px(7)))

        hdr = tk.Frame(panel.inner, bg=BG_PANEL)
        hdr.pack(fill=tk.X, pady=(0, self._px(5)))
        self._sec1_title = tk.Label(
            hdr, bg=BG_PANEL, fg=FG_MUTED, font=("TkDefaultFont", self._pt(8), "bold")
        )
        self._sec1_title.pack(side=tk.LEFT)

        self._exe_pill = RoundedPill(
            hdr, "", BG_PANEL, "#451a03", FG_WARN, border_color="#b45309",
            font=("TkDefaultFont", self._pt(8), "bold"),
            padx=self._px(9), height=self._px(21),
        )
        self._exe_pill.pack(side=tk.RIGHT)
        tk.Label(
            hdr, text="LoLS_win32.exe", bg=BG_PANEL, fg="#64748b",
            font=("TkDefaultFont", self._pt(8)),
        ).pack(side=tk.RIGHT, padx=(0, self._px(8)))

        row = tk.Frame(panel.inner, bg=BG_PANEL)
        row.pack(fill=tk.X, pady=(0, self._px(5)))

        entry_box = RoundedPanel(
            row, BG_PANEL, BG_INPUT, BORDER,
            radius=self._px(6), padx=self._px(8), pady=self._px(4),
        )
        entry_box.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, self._px(6)))
        self._exe_entry = tk.Entry(
            entry_box.inner,
            textvariable=self._exe_var,
            bg=BG_INPUT,
            fg="#f1f5f9",
            insertbackground="#3b82f6",
            disabledbackground=BG_INPUT,
            disabledforeground="#64748b",
            highlightthickness=0,
            bd=0,
            relief=tk.FLAT,
            font=("TkFixedFont", self._pt(9)),
        )
        self._exe_entry.pack(fill=tk.X, expand=True)
        if self._detected:
            self._exe_var.set(self._detected[0])

        self._dropdown_btn = RoundedButton(
            row, "▾", self._show_detected_menu,
            bg_outer=BG_PANEL, bg_fill="#1a2130", bg_hover="#263147", border_color=BORDER,
            fg="#cbd5e1", font=("TkDefaultFont", self._pt(9), "bold"),
            radius=self._px(6), height=self._px(28), padx=self._px(10),
        )
        self._dropdown_btn.pack(side=tk.LEFT, padx=(0, self._px(6)))

        self._detect_btn = RoundedButton(
            row, "", self._on_autodetect,
            bg_outer=BG_PANEL, bg_fill="#1a2130", bg_hover="#263147", border_color="#2d3748",
            fg="#cbd5e1", font=("TkDefaultFont", self._pt(8), "bold"),
            radius=self._px(6), height=self._px(28), padx=self._px(12),
        )
        self._detect_btn.pack(side=tk.LEFT, padx=(0, self._px(6)))

        self._browse_btn = RoundedButton(
            row, "", self._on_browse,
            bg_outer=BG_PANEL, bg_fill="#1a2130", bg_hover="#263147", border_color="#2d3748",
            fg="#cbd5e1", font=("TkDefaultFont", self._pt(8), "bold"),
            radius=self._px(6), height=self._px(28), padx=self._px(12),
        )
        self._browse_btn.pack(side=tk.LEFT)
        self._action_buttons.extend([self._dropdown_btn, self._detect_btn, self._browse_btn])

        info = tk.Frame(panel.inner, bg=BG_PANEL)
        info.pack(fill=tk.X)
        tk.Label(
            info, textvariable=self._status_var, bg=BG_PANEL, fg=FG_MUTED,
            font=("TkDefaultFont", self._pt(8)), anchor="w",
        ).pack(side=tk.LEFT, fill=tk.X, expand=True)
        tk.Label(
            info, textvariable=self._size_var, bg=BG_PANEL, fg="#64748b",
            font=("TkDefaultFont", self._pt(8)),
        ).pack(side=tk.RIGHT)

    def _build_features_panel(self, parent: tk.Frame) -> None:
        panel = RoundedPanel(
            parent, BG_ROOT, BG_PANEL, BORDER,
            radius=self._px(10), padx=self._px(12), pady=self._px(8),
        )
        panel.pack(fill=tk.X, pady=(0, self._px(7)))

        hdr = tk.Frame(panel.inner, bg=BG_PANEL)
        hdr.pack(fill=tk.X, pady=(0, self._px(5)))
        self._sec2_title = tk.Label(
            hdr, bg=BG_PANEL, fg=FG_MUTED, font=("TkDefaultFont", self._pt(8), "bold")
        )
        self._sec2_title.pack(side=tk.LEFT)
        self._sec2_hint = tk.Label(
            hdr, bg=BG_PANEL, fg="#64748b", font=("TkDefaultFont", self._pt(8))
        )
        self._sec2_hint.pack(side=tk.RIGHT)

        grid = tk.Frame(panel.inner, bg=BG_PANEL)
        grid.pack(fill=tk.X)
        grid.columnconfigure(0, weight=1, uniform="feat")
        grid.columnconfigure(1, weight=1, uniform="feat")

        self._feature_cards = []
        self._feature_labels = []
        gap = self._px(4)
        for idx, (feat_title, feat_desc) in enumerate(get_features(self._lang)):
            card = RoundedPanel(
                grid, BG_PANEL, BG_CARD, BORDER,
                radius=self._px(8), padx=self._px(9), pady=self._px(5),
            )
            card.grid(
                row=idx // 2,
                column=idx % 2,
                sticky="nsew",
                padx=(0 if idx % 2 == 0 else gap, gap if idx % 2 == 0 else 0),
                pady=self._px(2),
            )
            title_lbl = tk.Label(
                card.inner, text=f"✓ {feat_title}", bg=BG_CARD, fg=FG_BLUE,
                font=("TkDefaultFont", self._pt(8), "bold"), anchor="w",
            )
            title_lbl.pack(fill=tk.X)
            desc_lbl = tk.Label(
                card.inner, text=feat_desc, bg=BG_CARD, fg=FG_MUTED,
                font=("TkDefaultFont", self._pt(8)), anchor="w",
                wraplength=self._px(355), justify=tk.LEFT,
            )
            desc_lbl.pack(fill=tk.X)
            self._feature_cards.append(card)
            self._feature_labels.append((title_lbl, desc_lbl))

    def _build_actions(self, parent: tk.Frame) -> None:
        bar = tk.Frame(parent, bg=BG_ROOT)
        bar.pack(fill=tk.X, pady=(0, self._px(7)))

        self._install_btn = RoundedButton(
            bar, "", self._on_install,
            bg_outer=BG_ROOT, bg_fill="#2563eb", bg_hover="#3b82f6", border_color="#3b82f6",
            fg="#ffffff", font=("TkDefaultFont", self._pt(9), "bold"),
            radius=self._px(8), height=self._px(34), padx=self._px(16),
        )
        self._install_btn.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, self._px(8)))

        self._restore_btn = RoundedButton(
            bar, "", self._on_restore,
            bg_outer=BG_ROOT, bg_fill="#1b2230", bg_hover="#273246", border_color="#334155",
            fg="#e2e8f0", font=("TkDefaultFont", self._pt(9), "bold"),
            radius=self._px(8), height=self._px(34), padx=self._px(14),
        )
        self._restore_btn.pack(side=tk.LEFT, padx=(0, self._px(8)))

        self._open_dir_btn = RoundedButton(
            bar, "", self._on_open_folder,
            bg_outer=BG_ROOT, bg_fill="#1b2230", bg_hover="#273246", border_color="#334155",
            fg="#e2e8f0", font=("TkDefaultFont", self._pt(9), "bold"),
            radius=self._px(8), height=self._px(34), padx=self._px(14),
        )
        self._open_dir_btn.pack(side=tk.LEFT)
        self._action_buttons.extend([self._install_btn, self._restore_btn, self._open_dir_btn])

    def _build_log_panel(self, parent: tk.Frame) -> None:
        panel = RoundedPanel(
            parent, BG_ROOT, BG_PANEL, BORDER,
            radius=self._px(10), padx=self._px(12), pady=self._px(8),
        )
        panel.pack(fill=tk.BOTH, expand=True)

        hdr = tk.Frame(panel.inner, bg=BG_PANEL)
        hdr.pack(fill=tk.X, pady=(0, self._px(6)))
        self._log_title = tk.Label(
            hdr, bg=BG_PANEL, fg=FG_MUTED, font=("TkDefaultFont", self._pt(8), "bold")
        )
        self._log_title.pack(side=tk.LEFT)

        self._export_btn = RoundedButton(
            hdr, "", self._on_export_log,
            bg_outer=BG_PANEL, bg_fill="#1a2130", bg_hover="#263147", border_color="#2d3748",
            fg="#cbd5e1", font=("TkDefaultFont", self._pt(8), "bold"),
            radius=self._px(6), height=self._px(24), padx=self._px(10),
        )
        self._export_btn.pack(side=tk.RIGHT)

        self._clear_btn = RoundedButton(
            hdr, "", lambda: self._clear_log(),
            bg_outer=BG_PANEL, bg_fill="#1a2130", bg_hover="#263147", border_color="#2d3748",
            fg="#cbd5e1", font=("TkDefaultFont", self._pt(8), "bold"),
            radius=self._px(6), height=self._px(24), padx=self._px(10),
        )
        self._clear_btn.pack(side=tk.RIGHT, padx=(0, self._px(6)))

        term = RoundedPanel(
            panel.inner, BG_PANEL, BG_INPUT, "#1e293b",
            radius=self._px(8), padx=self._px(6), pady=self._px(6),
        )
        term.pack(fill=tk.BOTH, expand=True)

        self._log_text = tk.Text(
            term.inner, height=5, bg=BG_INPUT, fg="#cbd5e1", insertbackground="#cbd5e1",
            font=("TkFixedFont", self._pt(8)), relief=tk.FLAT, wrap=tk.WORD, state=tk.DISABLED,
            highlightthickness=0, bd=0,
        )
        scroll = ttk.Scrollbar(
            term.inner, orient=tk.VERTICAL, command=self._log_text.yview,
            style="Wiz.Vertical.TScrollbar",
        )
        self._log_text.configure(yscrollcommand=scroll.set)
        self._log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self._log_text.tag_configure("info", foreground="#60a5fa")
        self._log_text.tag_configure("ok", foreground=FG_OK)
        self._log_text.tag_configure("err", foreground=FG_ERR)
        self._log_text.tag_configure("warn", foreground=FG_WARN)
        self._log_text.tag_configure("dim", foreground=FG_MUTED)

    def _build_statusbar(self) -> None:
        bar = tk.Frame(self.root, bg="#0a0d14", padx=self._px(14), pady=self._px(4))
        bar.pack(fill=tk.X, side=tk.BOTTOM)
        self._footer_lbl = tk.Label(
            bar, textvariable=self._footer_var, bg="#0a0d14", fg=FG_OK,
            font=("TkDefaultFont", self._pt(8), "bold"),
        )
        self._footer_lbl.pack(side=tk.LEFT)

        self._lang_btn = RoundedButton(
            bar, "", self._toggle_language,
            bg_outer="#0a0d14", bg_fill="#1a2130", bg_hover="#263147", border_color="#2d3748",
            fg="#cbd5e1", font=("TkDefaultFont", self._pt(7), "bold"),
            radius=self._px(4), height=self._px(20), padx=self._px(8),
        )
        self._lang_btn.pack(side=tk.RIGHT, padx=(self._px(8), 0))

        self._footer_right = tk.Label(
            bar, bg="#0a0d14", fg="#64748b", font=("TkDefaultFont", self._pt(8))
        )
        self._footer_right.pack(side=tk.RIGHT)

    def set_language(self, lang: str) -> None:
        """Switch UI strings dynamically between English ('en') and Japanese ('ja')."""
        self._lang = "ja" if lang == "ja" else "en"
        self._apply_translations()

    def _toggle_language(self) -> None:
        self.set_language("ja" if self._lang == "en" else "en")

    def _apply_translations(self) -> None:
        self.root.title(tr("window.title", self._lang))
        self._b1.set_state(tr("hero.badge_unofficial", self._lang), "#dc2626", "#ffffff")
        self._b2.set_state(tr("hero.badge_enhancement", self._lang), "#182d69", FG_BLUE, "#29569f")
        self._b3.configure(text=tr("hero.badge_gold", self._lang))
        self._hero_title.configure(text=tr("hero.title", self._lang))
        self._hero_sub.configure(text=tr("hero.subtitle", self._lang))

        self._sec1_title.configure(text=tr("sec1.title", self._lang))
        self._detect_btn.set_text(tr("sec1.autodetect", self._lang), padx=self._px(12))
        self._browse_btn.set_text(tr("sec1.browse", self._lang), padx=self._px(12))

        self._sec2_title.configure(text=tr("sec2.title", self._lang))
        self._sec2_hint.configure(text=tr("sec2.hint", self._lang))
        for (title_lbl, desc_lbl), (ft, fd) in zip(self._feature_labels, get_features(self._lang)):
            title_lbl.configure(text=f"✓ {ft}")
            desc_lbl.configure(text=fd)

        self._install_btn.set_text(tr("btn.install", self._lang), padx=self._px(16))
        self._restore_btn.set_text(tr("btn.restore", self._lang), padx=self._px(14))
        self._open_dir_btn.set_text(tr("btn.open_folder", self._lang), padx=self._px(14))

        self._log_title.configure(text=tr("log.title", self._lang))
        self._clear_btn.set_text(tr("log.clear", self._lang), padx=self._px(10))
        self._export_btn.set_text(tr("log.export", self._lang), padx=self._px(10))

        self._footer_var.set(tr("footer.busy" if self._busy else "footer.ready", self._lang))
        self._footer_right.configure(text=tr("footer.right", self._lang))
        self._lang_btn.set_text(tr("lang.toggle", self._lang), padx=self._px(8))
        self._refresh_status()

    def _show_detected_menu(self) -> None:
        menu = tk.Menu(
            self.root, tearoff=0, bg="#0f172a", fg="#e2e8f0",
            activebackground="#2563eb", activeforeground="#ffffff", bd=1,
        )
        if self._detected:
            for path in self._detected:
                menu.add_command(label=path, command=lambda p=path: self._exe_var.set(p))
        else:
            menu.add_command(label=tr("menu.none_detected", self._lang), state=tk.DISABLED)
        bx = self._dropdown_btn.winfo_rootx()
        by = self._dropdown_btn.winfo_rooty() + self._dropdown_btn.winfo_height()
        menu.tk_popup(bx, by)

    def _clear_log(self) -> None:
        self._log_text.configure(state=tk.NORMAL)
        self._log_text.delete("1.0", tk.END)
        self._log_text.configure(state=tk.DISABLED)

    def _refresh_status(self) -> None:
        exe = self._exe_var.get().strip()
        status_key = get_install_status_key(exe)
        status_text = tr(f"status.{status_key}", self._lang)
        self._status_var.set(tr("sec1.status_prefix", self._lang, status=status_text))
        self._size_var.set(tr("sec1.size_prefix", self._lang, size=format_file_size(exe)))

        if os.path.isfile(exe):
            if status_key.startswith("installed"):
                self._exe_pill.set_state(tr("pill.patched", self._lang), "#064e3b", FG_OK, "#10b981")
            else:
                self._exe_pill.set_state(tr("pill.valid", self._lang), "#451a03", FG_WARN, "#f59e0b")
        else:
            self._exe_pill.set_state(tr("pill.missing", self._lang), "#450a0a", "#fca5a5", "#ef4444")

    def _append_log(self, msg: str) -> None:
        def _do() -> None:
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

            self._log_text.configure(state=tk.NORMAL)
            self._log_text.insert(tk.END, line, tag)
            self._log_text.see(tk.END)
            self._log_text.configure(state=tk.DISABLED)

        self.root.after(0, _do)

    def _set_busy(self, busy: bool) -> None:
        def _do() -> None:
            self._busy = busy
            self._exe_entry.configure(state=tk.DISABLED if busy else tk.NORMAL)
            for btn in self._action_buttons:
                btn.set_enabled(not busy)
            if busy:
                self._footer_var.set(tr("footer.busy", self._lang))
                self._footer_lbl.configure(fg=FG_MUTED)
            else:
                self._footer_var.set(tr("footer.ready", self._lang))
                self._footer_lbl.configure(fg=FG_OK)

        self.root.after(0, _do)

    def _run_async(self, fn: Callable[[], bool]) -> None:
        if self._busy:
            return
        self._set_busy(True)

        def worker() -> None:
            try:
                ok = fn()
                self.root.after(0, self._refresh_status)
                if ok:
                    self.root.after(
                        0,
                        lambda: messagebox.showinfo(
                            tr("dlg.done_title", self._lang),
                            tr("dlg.done_msg", self._lang),
                            parent=self.root,
                        ),
                    )
                else:
                    self.root.after(
                        0,
                        lambda: messagebox.showerror(
                            tr("dlg.error_title", self._lang),
                            tr("dlg.error_msg", self._lang),
                            parent=self.root,
                        ),
                    )
            except Exception as exc:
                self._append_log(f"[-] Exception: {exc}")
                self.root.after(
                    0,
                    lambda err=str(exc): messagebox.showerror(
                        tr("dlg.error_title", self._lang), err, parent=self.root
                    ),
                )
            finally:
                self._set_busy(False)

        threading.Thread(target=worker, daemon=True).start()

    def _on_autodetect(self) -> None:
        self._detected = find_game_executables()
        if self._detected:
            self._exe_var.set(self._detected[0])
            self._append_log(
                tr("log.detected", self._lang, count=len(self._detected), path=self._detected[0])
            )
        else:
            self._append_log(tr("log.not_detected", self._lang))
        self._refresh_status()

    def _on_browse(self) -> None:
        current = self._exe_var.get().strip()
        initial_dir = os.path.dirname(current) if current and os.path.isdir(os.path.dirname(current)) else ROOT_DIR
        chosen = filedialog.askopenfilename(
            parent=self.root,
            title=tr("dlg.select_exe_title", self._lang),
            initialdir=initial_dir,
            filetypes=[
                ("LoLS_win32.exe", "LoLS_win32.exe *.exe"),
                (tr("dlg.filter_all", self._lang), "*.*"),
            ],
        )
        if chosen:
            self._exe_var.set(chosen)
            self._append_log(tr("log.selected", self._lang, path=chosen))

    def _on_open_folder(self) -> None:
        exe = self._exe_var.get().strip()
        folder = os.path.dirname(exe) if exe and os.path.isdir(os.path.dirname(exe)) else ROOT_DIR
        try:
            open_directory(folder)
            self._append_log(tr("log.opened_folder", self._lang, path=folder))
        except Exception as exc:
            self._append_log(tr("log.open_folder_err", self._lang, err=exc))

    def _on_export_log(self) -> None:
        dest = filedialog.asksaveasfilename(
            parent=self.root,
            title=tr("dlg.export_title", self._lang),
            initialfile="wizlols_installer.log",
            defaultextension=".log",
        )
        if dest:
            text = self._log_text.get("1.0", tk.END)
            with open(dest, "w", encoding="utf-8") as f:
                f.write(text)
            self._append_log(tr("log.exported", self._lang, path=dest))

    def _on_install(self) -> None:
        exe = self._exe_var.get().strip()
        if not exe:
            messagebox.showerror(
                tr("dlg.missing_title", self._lang),
                tr("dlg.missing_msg", self._lang),
                parent=self.root,
            )
            return
        self._run_async(lambda: install_mod(exe, rebuild=False, log=self._append_log))

    def _on_restore(self) -> None:
        exe = self._exe_var.get().strip()
        if not exe:
            messagebox.showerror(
                tr("dlg.missing_title", self._lang),
                tr("dlg.missing_msg", self._lang),
                parent=self.root,
            )
            return
        self._run_async(lambda: restore_backup(exe, log=self._append_log))


def launch_tk_gui() -> None:
    """Create and run the cross-platform Tkinter fallback window."""
    win = TkInstallerWindow()
    win.root.mainloop()
