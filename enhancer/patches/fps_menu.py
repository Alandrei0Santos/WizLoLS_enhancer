"""In-game Settings menu FPS selector and settings.dat persistence."""

import struct

from ..constants import FPS_MODES, IMAGE_BASE, Addr
from ..pe import PEBinary


def _populate_fps_rdata(pe: PEBinary, default_idx: int) -> int:
    """Write FPS state, UI labels, string table, and frame intervals into .rdata padding."""
    base = Addr.RDATA_FPS_DATA_VA
    pe.write_u32(base + 0x00, default_idx)
    pe.write_bytes(base + 0x04, b"FPS\x00")

    for i, (_, label, interval) in enumerate(FPS_MODES):
        str_va = base + 0x08 + i * 8
        pe.write_bytes(str_va, label)
        pe.write_u32(base + 0x30 + i * 4, str_va)
        pe.write_f64(base + 0x40 + i * 8, interval)

    return base


def _build_apply_fps_fn(pe: PEBinary, fn_va: int, data_va: int) -> None:
    c = bytearray()
    c += b"\xa1" + struct.pack("<I", data_va)
    c += b"\x83\xe0\x03"
    c += b"\x8b\x14\xc5" + struct.pack("<I", data_va + 0x40)
    c += b"\x89\x15" + struct.pack("<I", Addr.FPS_INTERVAL_DOUBLE)
    c += b"\x8b\x14\xc5" + struct.pack("<I", data_va + 0x44)
    c += b"\x89\x15" + struct.pack("<I", Addr.FPS_INTERVAL_DOUBLE + 4)
    c += b"\x83\xf8\x03\x74\x09"
    c += b"\x66\xc7\x05" + struct.pack("<IH", Addr.FPS_SPINWAIT_JNP, 0xD27B) + b"\xc3"
    c += b"\x66\xc7\x05" + struct.pack("<IH", Addr.FPS_SPINWAIT_JNP, 0x9090) + b"\xc3"
    pe.write_bytes(fn_va, c)


def _build_settings_persistence_hooks(
    pe: PEBinary, load_va: int, save_va: int, apply_va: int, data_va: int
) -> None:
    # Load hook (reads byte 0x0B -> [ebp-0x145] from settings.dat)
    c_load = bytearray()
    c_load += b"\xe8" + pe.rel32(load_va, Addr.APPLY_VSYNC)
    c_load += b"\x0f\xb6\x85\xbb\xfe\xff\xff"
    c_load += b"\x83\xf8\x03\x76\x02\x33\xc0"
    c_load += b"\xa3" + struct.pack("<I", data_va)
    c_load += b"\xe8" + pe.rel32(load_va + len(c_load), apply_va) + b"\xc3"
    pe.write_bytes(load_va, c_load)
    pe.patch_call(Addr.SETTINGS_LOAD_VSYNC_CALL, load_va)

    # Save hook (writes fps_mode to byte 0x0B -> [esp+0x2b])
    c_save = bytearray()
    c_save += b"\xc7\x44\x24\x20\x4c\x53\x53\x04"
    c_save += b"\xa0" + struct.pack("<I", data_va)
    c_save += b"\x88\x44\x24\x2b\xc3"
    pe.write_bytes(save_va, c_save)
    pe.patch_call(Addr.SETTINGS_SAVE_MAGIC_HOOK, save_va, nop_pad=3)


def _build_fps_adjust_handler(
    pe: PEBinary, switch_va: int, adj_va: int, apply_va: int, data_va: int
) -> None:
    targets = [
        0x56B650, 0x56B684, 0x56B6D7, 0x56B6F5,
        0x56B714, 0x56B743, 0x56B76D, 0x56B797, adj_va,
    ]
    for i, target in enumerate(targets):
        pe.write_u32(switch_va + i * 4, target)

    c = bytearray()
    c += b"\xb8\x02\x00\x00\x00"
    c += b"\xe8" + pe.rel32(adj_va + len(c), Addr.PLAY_MENU_SFX)
    c += b"\xa1" + struct.pack("<I", data_va)
    c += b"\x03\xc6\x85\xc0\x79\x07\xb8\x03\x00\x00\x00\xeb\x07"
    c += b"\x83\xf8\x03\x7e\x02\x33\xc0"
    c += b"\xa3" + struct.pack("<I", data_va)
    c += b"\xe8" + pe.rel32(adj_va + len(c), apply_va)
    c += b"\xe9" + pe.rel32(adj_va + len(c), Addr.SETTINGS_SWITCH_EXIT)
    pe.write_bytes(adj_va, c)


def _build_fps_draw_hook(pe: PEBinary, draw_va: int, data_va: int) -> None:
    c = bytearray()
    # Left label "FPS" at (0x12c, 0x1c4)
    c += b"\xb8" + struct.pack("<I", data_va + 0x04)
    c += b"\x8b\x0d" + struct.pack("<I", Addr.FONT_HANDLE)
    c += b"\x6a\x00\x6a\x00\x6a\x00\x6a\x20\x6a\x20\x6a\xff"
    c += b"\x68\xc4\x01\x00\x00\x68\x2c\x01\x00\x00\x51"
    c += b"\xe8" + pe.rel32(draw_va + len(c), Addr.DRAW_TEXT)

    # Measure selected value string
    c += b"\xa1" + struct.pack("<I", data_va)
    c += b"\x83\xe0\x03"
    c += b"\x8b\x04\x85" + struct.pack("<I", data_va + 0x30)
    c += b"\x8b\xf8\x6a\x20\x50"
    c += b"\xe8" + pe.rel32(draw_va + len(c), Addr.MEASURE_TEXT_WIDTH)
    c += b"\x8b\xd8\x99\x2b\xc2\xd1\xf8\x8b\xf0"

    # Draw value centered at (0x352 - width/2, 0x1c4)
    c += b"\xb8\x52\x03\x00\x00\x2b\xc6"
    c += b"\x6a\x00\x6a\x00\x6a\x00\x6a\x20\x6a\x20\x6a\xff"
    c += b"\x68\xc4\x01\x00\x00\x50"
    c += b"\xff\x35" + struct.pack("<I", Addr.FONT_HANDLE) + b"\x8b\xc7"
    c += b"\xe8" + pe.rel32(draw_va + len(c), Addr.DRAW_TEXT)

    # Register mouse hitboxes (0x48 and 0x88)
    c += b"\xa1" + struct.pack("<I", Addr.SETTINGS_WIDGET_COUNT)
    c += b"\x8d\x0c\x80\x8d\x0c\x8d" + struct.pack("<I", Addr.SETTINGS_WIDGETS)
    c += b"\xba\x20\x03\x00\x00\x2b\xd6"
    c += b"\xc7\x01\x48\x00\x00\x00\x89\x51\x04"
    c += b"\xc7\x41\x08\xc4\x01\x00\x00\xc7\x41\x0c\x32\x00\x00\x00\xc7\x41\x10\x20\x00\x00\x00"
    c += b"\x8d\x4c\x80\x05\x8d\x0c\x8d" + struct.pack("<I", Addr.SETTINGS_WIDGETS)
    c += b"\x83\xc0\x02\xa3" + struct.pack("<I", Addr.SETTINGS_WIDGET_COUNT)
    c += b"\xbf\x52\x03\x00\x00\x2b\xfe\x8d\x43\x32"
    c += b"\xc7\x01\x88\x00\x00\x00\x89\x79\x04"
    c += b"\xc7\x41\x08\xc4\x01\x00\x00\x89\x41\x0c\xc7\x41\x10\x20\x00\x00\x00"

    # Draw selection arrows when row 8 is active
    c += b"\x83\x3d" + struct.pack("<I", Addr.SETTINGS_SEL_ROW) + b"\x08\x75\x0c"
    c += b"\xbf\xc4\x01\x00\x00\x8b\xc3"
    c += b"\xe8" + pe.rel32(draw_va + len(c), Addr.DRAW_ARROWS)
    c += b"\x8b\x0d" + struct.pack("<I", Addr.FONT_HANDLE) + b"\xc3"

    pe.write_bytes(draw_va, c)
    pe.patch_call(Addr.SETTINGS_DRAW_HOOK, draw_va, nop_pad=1)


def install_fps_settings_menu(pe: PEBinary, fps_mode: str) -> None:
    """Add an interactive FPS row (row 8) to Settings and persist it in settings.dat."""
    default_idx = next(i for i, (name, _, _) in enumerate(FPS_MODES) if name == fps_mode)
    data_va = _populate_fps_rdata(pe, default_idx)
    patch_va = IMAGE_BASE + Addr.PATCH_SECTION_RVA

    apply_va = patch_va + 0x380
    load_va = patch_va + 0x040
    save_va = patch_va + 0x070
    switch_va = patch_va + 0x0A0
    adj_va = patch_va + 0x0D0
    draw_va = patch_va + 0x120

    _build_apply_fps_fn(pe, apply_va, data_va)
    _build_settings_persistence_hooks(pe, load_va, save_va, apply_va, data_va)
    _build_fps_adjust_handler(pe, switch_va, adj_va, apply_va, data_va)
    _build_fps_draw_hook(pe, draw_va, data_va)

    # Shift menu item count (12 -> 13) and Keyboard/Controller/Save/Cancel indices (8..11 -> 9..12)
    pe.write_u8(0x0056B5B8, 0x0D)
    pe.write_u8(0x0056B5BE, 0x0D)
    pe.write_u8(0x0056B639, 0x09)
    pe.write_u8(0x0056B642, 0x08)
    pe.write_u32(0x0056B64C, switch_va)
    pe.write_u8(0x0056B7C5, 0x0C)
    pe.write_u8(0x0056B9D0, 0x0B)
    pe.write_u8(0x0056B9DF, 0x09)
    pe.write_u8(0x0056BAC9, 0x0A)

    for va, val in (
        (0x0056E047, 0x09), (0x0056E050, 0x09),
        (0x0056E14C, 0x0A), (0x0056E155, 0x0A),
        (0x0056E234, 0x0B), (0x0056E23D, 0x0B),
        (0x0056E312, 0x0C), (0x0056E31B, 0x0C),
    ):
        pe.write_u8(va, val)
