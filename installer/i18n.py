"""English and Japanese localization catalog and system locale detection."""

import locale
import os
import sys
from typing import Dict, List, Optional, Tuple

SUPPORTED_LANGS = ("en", "ja")

MOD_FEATURES_I18N: Dict[str, List[Tuple[str, str]]] = {
    "en": [
        (
            "Widescreen Up to 8K (16:9 & 16:10)",
            "1280×800 to 8K (7680×4800) with true 3D aspect",
        ),
        (
            "Aspect-Fill 2D & Vector Text",
            "Bicubic 2D art scaling & native-DPI FreeType vector text",
        ),
        (
            "In-Game FPS Selector",
            "30 / 60 / 120 / Uncapped FPS with smooth menu speed",
        ),
        (
            "Confirm Button & Menu Fix",
            "Japanese/Western confirm swap with aligned cursor",
        ),
        (
            "In-Game Graphics & Config",
            "Graphics tab in dungeon menu, live borderless & auto-save",
        ),
        (
            "Balanced Voice Audio",
            "Normalizes quiet battle & event voices without clipping",
        ),
    ],
    "ja": [
        (
            "8Kまでのワイドスクリーン (16:9 / 16:10)",
            "1280×800から8K (7680×4800) まで正しい3D比率で表示",
        ),
        (
            "2Dアート＆ベクター文字",
            "2D素材のバイキュービック拡大と高DPIベクター文字描画",
        ),
        (
            "ゲーム内FPS選択",
            "30 / 60 / 120 / 無制限FPS切替と快適なメニュー操作速度",
        ),
        (
            "決定ボタン切替＆カーソル補正",
            "日本式/欧米式の決定ボタン切替と設定カーソル位置を修正",
        ),
        (
            "迷宮内グラフィック設定",
            "ダンジョン設定にグラフィックタブ追加・即時ボーダレス＆保存",
        ),
        (
            "バトル＆会話ボイス音圧補正",
            "小さい戦闘・イベント音声を音割れなしで明瞭に補正",
        ),
    ],
}

TRANSLATIONS: Dict[str, Dict[str, str]] = {
    "en": {
        "window.title": "Wizardry: LoLS — Enhancement Mod Installer",
        "window.subtitle": "Widescreen, Framerate, Controls & Audio Mod",
        "lang.toggle": "日本語",
        "hero.badge_unofficial": "UNOFFICIAL MOD",
        "hero.badge_enhancement": "ENHANCEMENT MOD",
        "hero.badge_gold": "★ 16:10 Native + Aspect-Fill Scaling",
        "hero.title": "Wizardry: Labyrinth of Lost Souls",
        "hero.subtitle": "Widescreen, Framerate, Controls & Audio Enhancement Mod",
        "sec1.title": "1. GAME EXECUTABLE",
        "sec1.placeholder": "Path to LoLS_win32.exe...",
        "sec1.autodetect": "Auto-detect",
        "sec1.browse": "Browse...",
        "sec1.status_prefix": "Status: {status}",
        "sec1.size_prefix": "Size: {size}",
        "pill.checking": "CHECKING",
        "pill.patched": "PATCHED & VALID",
        "pill.valid": "EXECUTABLE VALID",
        "pill.missing": "MISSING TARGET",
        "status.missing": "Executable not found",
        "status.installed_mod": "Installed: C++ Enhancement Mod (backup present)",
        "status.original_bak": "Original / Unpatched (matches .bak)",
        "status.installed_standalone": "Installed: Standalone Binary Patch (backup present)",
        "status.original": "Original / Unpatched (backup will be created on install)",
        "sec2.title": "2. INCLUDED FEATURES",
        "sec2.hint": "All enhancements are installed automatically",
        "btn.install": "Install / Update Mod",
        "btn.restore": "Restore Original",
        "btn.open_folder": "Open Game Folder",
        "log.title": "INSTALLER LOG & DIAGNOSTICS",
        "log.clear": "Clear",
        "log.export": "Export Log",
        "footer.ready": "Status: Ready",
        "footer.busy": "Status: Running operation...",
        "footer.right": "LoLS_mod.dll • 32-bit x86 • Cross-Platform Installer",
        "menu.none_detected": "No installs auto-detected",
        "dlg.done_title": "Done",
        "dlg.done_msg": "Operation completed successfully!",
        "dlg.error_title": "Error",
        "dlg.error_msg": "Operation failed. Check the diagnostics log for details.",
        "dlg.missing_title": "Missing Path",
        "dlg.missing_msg": "Please select LoLS_win32.exe first.",
        "dlg.ok": "OK",
        "dlg.select_exe_title": "Select LoLS_win32.exe",
        "dlg.filter_exe": "Wizardry Executable (LoLS_win32.exe; *.exe)",
        "dlg.filter_all": "All Files",
        "dlg.export_title": "Export Installer Log",
        "log.init": "[INIT] Wizardry: Labyrinth of Lost Souls Mod Installer initialized.",
        "log.detected": "[+] Auto-detected {count} install(s): {path}",
        "log.not_detected": "[!] No Steam install auto-detected. Click Browse to locate LoLS_win32.exe.",
        "log.selected": "[INFO] Selected target executable: {path}",
        "log.opened_folder": "[INFO] Opened folder: {path}",
        "log.open_folder_err": "[-] Could not open folder: {err}",
        "log.exported": "[+] Exported log to {path}",
    },
    "ja": {
        "window.title": "Wizardry: LoLS — 拡張Modインストーラー",
        "window.subtitle": "ワイドスクリーン・FPS・操作・音声 拡張Mod",
        "lang.toggle": "English",
        "hero.badge_unofficial": "非公式MOD",
        "hero.badge_enhancement": "機能拡張MOD",
        "hero.badge_gold": "★ 16:10ネイティブ + 比率維持拡大",
        "hero.title": "Wizardry 囚われし魂の迷宮",
        "hero.subtitle": "16:10・8K解像度 / 高FPS / 決定ボタン切替 / 音声補正Mod",
        "sec1.title": "1. ゲーム実行ファイル",
        "sec1.placeholder": "LoLS_win32.exe のパスを指定...",
        "sec1.autodetect": "自動検出",
        "sec1.browse": "参照...",
        "sec1.status_prefix": "状態: {status}",
        "sec1.size_prefix": "サイズ: {size}",
        "pill.checking": "確認中",
        "pill.patched": "適用済み",
        "pill.valid": "有効なEXE",
        "pill.missing": "未検出",
        "status.missing": "実行ファイルが見つかりません",
        "status.installed_mod": "導入済み: 拡張Mod（バックアップあり）",
        "status.original_bak": "オリジナル / 未適用（.bak と一致）",
        "status.installed_standalone": "導入済み: 旧バイナリパッチ（バックアップあり）",
        "status.original": "オリジナル / 未適用（導入時に .bak を作成）",
        "sec2.title": "2. 収録機能",
        "sec2.hint": "すべての拡張機能が一括で適用されます",
        "btn.install": "Modを導入 / 更新",
        "btn.restore": "オリジナルに戻す",
        "btn.open_folder": "フォルダを開く",
        "log.title": "インストーラーログ＆診断",
        "log.clear": "消去",
        "log.export": "ログ保存",
        "footer.ready": "状態: 待機中",
        "footer.busy": "状態: 処理を実行中...",
        "footer.right": "LoLS_mod.dll • 32-bit x86 • Linux / Windows 対応",
        "menu.none_detected": "自動検出されたインストールはありません",
        "dlg.done_title": "完了",
        "dlg.done_msg": "処理が正常に完了しました！",
        "dlg.error_title": "エラー",
        "dlg.error_msg": "処理に失敗しました。下のログ詳細を確認してください。",
        "dlg.missing_title": "パス未指定",
        "dlg.missing_msg": "先に LoLS_win32.exe を選択してください。",
        "dlg.ok": "OK",
        "dlg.select_exe_title": "LoLS_win32.exe を選択",
        "dlg.filter_exe": "Wizardry 実行ファイル (LoLS_win32.exe; *.exe)",
        "dlg.filter_all": "すべてのファイル",
        "dlg.export_title": "診断ログを保存",
        "log.init": "[INIT] Wizardry: 囚われし魂の迷宮 拡張Modインストーラーを起動しました。",
        "log.detected": "[+] ゲームを {count} 件自動検出しました: {path}",
        "log.not_detected": "[!] Steam版が自動検出されませんでした。「参照...」から LoLS_win32.exe を選択してください。",
        "log.selected": "[INFO] 対象ファイルを選択しました: {path}",
        "log.opened_folder": "[INFO] フォルダを開きました: {path}",
        "log.open_folder_err": "[-] フォルダを開けませんでした: {err}",
        "log.exported": "[+] ログを保存しました: {path}",
    },
}


def normalize_lang(lang: Optional[str]) -> str:
    """Normalize a language code ('jp', 'ja_JP', 'en_US') to 'en' or 'ja'."""
    if not lang:
        return "en"
    code = lang.strip().lower().replace("-", "_")
    if code == "jp" or code.startswith("ja"):
        return "ja"
    return "en"


def detect_system_language() -> str:
    """Detect whether the host OS locale prefers Japanese ('ja') or English ('en')."""
    for env_key in ("WIZLOLS_LANG", "LC_ALL", "LC_MESSAGES", "LANG"):
        val = os.environ.get(env_key)
        if val and val.upper() not in ("C", "POSIX"):
            if normalize_lang(val) == "ja":
                return "ja"
            if val.lower().startswith("en"):
                return "en"

    if sys.platform == "win32":
        try:
            import ctypes

            lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()  # type: ignore[attr-defined]
            if (lang_id & 0x3FF) == 0x11:  # LANG_JAPANESE
                return "ja"
        except Exception:
            pass

    try:
        loc, _enc = locale.getlocale()
        if loc and normalize_lang(loc) == "ja":
            return "ja"
    except Exception:
        pass
    return "en"


def tr(key: str, lang: Optional[str] = None, **kwargs: object) -> str:
    """Look up a localized string by key and format optional placeholders."""
    active = normalize_lang(lang) if lang is not None else detect_system_language()
    table = TRANSLATIONS.get(active, TRANSLATIONS["en"])
    template = table.get(key, TRANSLATIONS["en"].get(key, key))
    if kwargs:
        return template.format(**kwargs)
    return template


def get_features(lang: Optional[str] = None) -> List[Tuple[str, str]]:
    """Return the localized list of included mod feature `(title, description)` pairs."""
    active = normalize_lang(lang) if lang is not None else detect_system_language()
    return MOD_FEATURES_I18N.get(active, MOD_FEATURES_I18N["en"])
