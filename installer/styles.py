"""GTK 3 CSS theme stylesheet with dynamic scale support for the installer UI."""

import re


_BASE_CSS = """
window.main-window {
    background-color: #0c0f17;
    color: #f8fafc;
}
headerbar.wiz-header {
    background-color: #0f172a;
    background-image: none;
    border-bottom: 1px solid #1e293b;
    color: #e2e8f0;
    min-height: 38px;
    padding: 4px 10px;
}
headerbar.wiz-header title {
    color: #f1f5f9;
    font-weight: 700;
    font-size: 10pt;
}
headerbar.wiz-header subtitle {
    color: #94a3b8;
    font-size: 8pt;
}
headerbar.wiz-header button {
    background-color: transparent;
    background-image: none;
    border: 1px solid transparent;
    color: #94a3b8;
    border-radius: 6px;
}
headerbar.wiz-header button:hover {
    background-color: #1e293b;
    color: #ffffff;
}

.content-root {
    background-color: #0c0f17;
    padding: 8px 14px;
}

.hero-frame {
    background-color: #090c14;
    border: 1px solid #232a3b;
    border-radius: 10px;
}
.hero-title {
    color: #ffffff;
    font-size: 13.5pt;
    font-weight: 800;
}
.hero-subtitle {
    color: #cbd5e1;
    font-size: 8.5pt;
}
.badge-red {
    background-color: #dc2626;
    color: #ffffff;
    font-size: 7.5pt;
    font-weight: 800;
    border-radius: 4px;
    padding: 2px 7px;
}
.badge-blue {
    background-color: rgba(30, 58, 138, 0.78);
    border: 1px solid rgba(59, 130, 246, 0.45);
    color: #93c5fd;
    font-size: 7.5pt;
    font-weight: 800;
    border-radius: 4px;
    padding: 2px 7px;
}
.badge-gold {
    color: #fcd34d;
    font-size: 8.5pt;
    font-weight: 700;
}

.glass-panel {
    background-color: #12161f;
    border: 1px solid #232a3b;
    border-radius: 10px;
    padding: 9px 12px;
}
.section-title {
    color: #94a3b8;
    font-size: 8.5pt;
    font-weight: 800;
    letter-spacing: 0.7px;
}
.section-hint {
    color: #64748b;
    font-size: 8.5pt;
}

.pill-ok {
    background-color: rgba(6, 78, 59, 0.65);
    border: 1px solid rgba(16, 185, 129, 0.45);
    color: #34d399;
    font-size: 7.5pt;
    font-weight: 800;
    border-radius: 99px;
    padding: 2px 9px;
}
.pill-warn {
    background-color: rgba(120, 53, 15, 0.65);
    border: 1px solid rgba(245, 158, 11, 0.45);
    color: #fbbf24;
    font-size: 7.5pt;
    font-weight: 800;
    border-radius: 99px;
    padding: 2px 9px;
}
.pill-err {
    background-color: rgba(127, 29, 29, 0.65);
    border: 1px solid rgba(239, 68, 68, 0.45);
    color: #fca5a5;
    font-size: 7.5pt;
    font-weight: 800;
    border-radius: 99px;
    padding: 2px 9px;
}

.dark-entry, combobox entry {
    background-color: #080b11;
    background-image: none;
    color: #f1f5f9;
    caret-color: #3b82f6;
    border: 1px solid #232a3b;
    border-radius: 6px;
    padding: 4px 9px;
    font-family: monospace;
    font-size: 9pt;
    min-height: 22px;
}
combobox entry:focus, .dark-entry:focus {
    border-color: #3b82f6;
}
combobox button.combo {
    background-color: #1a2130;
    background-image: none;
    color: #e2e8f0;
    border: 1px solid #232a3b;
    border-radius: 6px;
    padding: 4px 8px;
}
combobox button.combo:hover {
    background-color: #263147;
    color: #ffffff;
}
menu {
    background-color: #0f172a;
    border: 1px solid #334155;
    color: #f1f5f9;
}
menuitem {
    background-color: #0f172a;
    color: #e2e8f0;
    padding: 6px 10px;
}
menuitem:hover {
    background-color: #2563eb;
    color: #ffffff;
}

.feature-card {
    background-color: #0d121c;
    border: 1px solid #232a3b;
    border-radius: 8px;
    padding: 4px 8px;
}
.feature-title {
    color: #93c5fd;
    font-size: 8.5pt;
    font-weight: 700;
}
.feature-desc {
    color: #94a3b8;
    font-size: 7.8pt;
}

button.btn-primary {
    background-image: linear-gradient(to right, #2563eb, #1d4ed8);
    background-color: #2563eb;
    border: 1px solid #3b82f6;
    color: #ffffff;
    font-weight: 700;
    font-size: 9.5pt;
    border-radius: 8px;
    padding: 7px 16px;
}
button.btn-primary:hover {
    background-image: linear-gradient(to right, #3b82f6, #2563eb);
    color: #ffffff;
}
button.btn-primary:disabled {
    background-image: none;
    background-color: #1e293b;
    border-color: #334155;
    color: #64748b;
}

button.btn-secondary {
    background-color: #1b2230;
    background-image: none;
    border: 1px solid #334155;
    color: #e2e8f0;
    font-weight: 600;
    font-size: 9pt;
    border-radius: 8px;
    padding: 6px 12px;
}
button.btn-secondary:hover {
    background-color: #273246;
    border-color: #475569;
    color: #ffffff;
}
button.btn-secondary:disabled {
    background-color: #121722;
    border-color: #1e293b;
    color: #475569;
}

button.btn-small {
    background-color: #1a2130;
    background-image: none;
    border: 1px solid #2d3748;
    color: #cbd5e1;
    font-weight: 600;
    font-size: 8.5pt;
    border-radius: 6px;
    padding: 4px 11px;
}
button.btn-small:hover {
    background-color: #263147;
    color: #ffffff;
}
button.btn-small:disabled {
    background-color: #12161f;
    color: #475569;
}

.terminal-frame {
    background-color: #080b11;
    border: 1px solid #1e293b;
    border-radius: 8px;
    padding: 4px;
}
textview.log-view, textview.log-view text {
    background-color: #080b11;
    color: #cbd5e1;
    font-family: monospace;
    font-size: 8.5pt;
}

.status-bar {
    background-color: #0a0d14;
    border-top: 1px solid #1e293b;
    padding: 4px 14px;
}
.status-text {
    color: #94a3b8;
    font-size: 8.5pt;
}
.status-ok {
    color: #34d399;
    font-size: 8.5pt;
    font-weight: 600;
}
.status-err {
    color: #f87171;
    font-size: 8.5pt;
    font-weight: 600;
}

dialog.wiz-dialog {
    background-color: #12161f;
    color: #f1f5f9;
}
.dialog-body {
    background-color: #12161f;
    padding: 18px 20px;
}
.dialog-msg {
    color: #e2e8f0;
    font-size: 10pt;
}
.dialog-icon-ok {
    color: #34d399;
    font-size: 18pt;
    font-weight: 800;
}
.dialog-icon-err {
    color: #f87171;
    font-size: 18pt;
    font-weight: 800;
}
"""


def build_app_css(font_scale: float = 1.0, layout_scale: float = 1.0) -> str:
    """Return CSS scaled proportionally for high-DPI or large unscaled displays."""
    if abs(font_scale - 1.0) < 0.02 and abs(layout_scale - 1.0) < 0.02:
        return _BASE_CSS

    css = _BASE_CSS
    if abs(font_scale - 1.0) >= 0.02:
        css = re.sub(
            r"(\d+(?:\.\d+)?)pt",
            lambda m: f"{float(m.group(1)) * font_scale:.1f}pt",
            css,
        )
    if abs(layout_scale - 1.0) >= 0.02:
        def _scale_px(m: re.Match) -> str:
            val = float(m.group(1))
            # Preserve 1px borders and 99px full pills cleanly
            if val <= 1.5 or val >= 90:
                return m.group(0)
            return f"{max(1, round(val * layout_scale))}px"

        css = re.sub(r"(\d+(?:\.\d+)?)px", _scale_px, css)
    return css


APP_CSS = _BASE_CSS
