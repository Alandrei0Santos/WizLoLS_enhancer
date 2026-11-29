"""Constants and memory addresses for LoLS_win32.exe (ImageBase = 0x400000)."""

from typing import List, Tuple

IMAGE_BASE = 0x400000
IMAGE_SCN_MEM_WRITE = 0x80000000
IMAGE_DLLCHARACTERISTICS_DYNAMIC_BASE = 0x0040


class Addr:
    """Known virtual addresses in LoLS_win32.exe."""

    # Framerate limiter & real-time input repeat
    FPS_INTERVAL_DOUBLE = 0x005FAFD8
    FPS_SPINWAIT_JNP = 0x004D61FC
    QPC_FN = 0x005C3010
    QPC_FREQ = 0x0070AC28
    P1_INPUT_STRUCT = 0x05C8861C
    REPEAT_TICK_HOOK = 0x00567A74
    REPEAT_CHECK_HOOK = 0x00567A99

    # Resolution & aspect ratio
    ORIG_RES_TABLE = 0x00609AA0
    ORIG_RES_TABLE_H = 0x00609AA4
    BASE_HEIGHT_DOUBLE = 0x005FAC90
    CAMERA_ASPECT_DOUBLE = 0x005FAEF0
    SET_RESOLUTION_HOOK = 0x0059D014
    APPLY_RESOLUTION_HOOK = 0x0059CED0
    APPLY_RESOLUTION_FN = 0x0059CEC0
    KICKSTART_RES_HOOK = 0x0059C753
    SETTINGS_OVERWRITE_RES0 = 0x0056AB02
    SDL_WINDOW_PTR = 0x05C952C0
    SDL_GET_DISPLAY_BOUNDS = 0x005C3374
    SDL_GET_WIN_DISPLAY_IDX = 0x005C33A4
    FULLSCREEN_FLAG = 0x05C9D4A3
    CUR_HEIGHT_GLOBAL = 0x05C8C8B4

    # 2D UI rendering
    DRAW_TEXT = 0x004E5700
    MEASURE_TEXT_WIDTH = 0x004E6370
    DRAW_ARROWS = 0x0056BCF0
    FONT_HANDLE = 0x05C95728

    # Settings menu & persistence
    SETTINGS_LOAD_VSYNC_CALL = 0x0059C9FB
    SETTINGS_SAVE_MAGIC_HOOK = 0x0059CB9C
    APPLY_VSYNC = 0x0059CFD0
    PLAY_MENU_SFX = 0x0054DAA0
    SETTINGS_SWITCH_EXIT = 0x0056B7B1
    SETTINGS_DRAW_HOOK = 0x0056EA9E
    SETTINGS_SEL_ROW = 0x05C9D3FC
    SETTINGS_WIDGET_COUNT = 0x05C9D61C
    SETTINGS_WIDGETS = 0x05C8C8B8

    # Unused alignment padding caves
    CAVE_ASPECT_VA = 0x005C2FA0      # .text end padding
    RDATA_RES_TABLE_VA = 0x00607D00  # 128 bytes in .rdata padding
    RDATA_FPS_DATA_VA = 0x00607D80   # 128 bytes in .rdata padding
    PATCH_SECTION_RVA = 0x05A48000   # Appended .patch section


RESOLUTIONS: List[Tuple[int, int]] = [
    (0, 0),                   # Fullscreen (native)
    (1280, 720),              # 720p  (16:9)
    (1280, 800),              # 800p  (16:10 - Steam Deck native)
    (1366, 768),              # 768p  (16:9)
    (1600, 900),              # 900p  (16:9)
    (1920, 1080),             # 1080p (16:9)
    (1920, 1200),             # 1200p (16:10)
    (0xFFFFFFFF, 0xFFFFFFFF), # Table sentinel
]

FPS_MODES: List[Tuple[str, bytes, float]] = [
    ("60", b"60 FPS\x00", 1.0 / 60.0),
    ("30", b"30 FPS\x00", 1.0 / 30.0),
    ("120", b"120 FPS\x00", 1.0 / 120.0),
    ("uncapped", b"Uncapped\x00", 1.0 / 60.0),
]
