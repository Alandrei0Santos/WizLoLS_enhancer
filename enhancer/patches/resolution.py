"""Resolution table expansion and dynamic 16:9 / 16:10 aspect ratio hooks."""

import struct

from ..constants import RESOLUTIONS, Addr
from ..pe import PEBinary


def expand_resolution_table(pe: PEBinary) -> None:
    """Relocate the resolution table to .rdata padding and add 1280x800 & 1920x1200."""
    off = pe.va_to_off(Addr.RDATA_RES_TABLE_VA)
    for i, (width, height) in enumerate(RESOLUTIONS):
        struct.pack_into("<IIII", pe.data, off + i * 16, width, height, 0, 0)

    pe.replace_dword_refs(Addr.ORIG_RES_TABLE, Addr.RDATA_RES_TABLE_VA)
    pe.replace_dword_refs(Addr.ORIG_RES_TABLE_H, Addr.RDATA_RES_TABLE_VA + 4)
    print("[+] Resolution table expanded with 1280x800 and 1920x1200 without touching originals.")


def install_dynamic_aspect_hook(pe: PEBinary) -> None:
    """Hook SetResolution to dynamically switch base height and camera aspect (16:9 vs 16:10)."""
    cave = bytearray()
    cave += b"\x56"                                     # push esi (callee-saved)
    cave += b"\x89\x0d" + struct.pack("<I", Addr.CUR_HEIGHT_GLOBAL)
    cave += b"\xc7\x05" + struct.pack("<II", Addr.BASE_HEIGHT_DOUBLE, 0)
    cave += b"\xba\x00\x80\x86\x40"                     # mov edx, hi32(720.0)
    cave += b"\xb8\x33\x33\x33\x93"                     # mov eax, lo32(1.7647)
    cave += b"\xbe\x3c\x3c\xfc\x3f"                     # mov esi, hi32(1.7647)
    cave += b"\x81\xf9\x20\x03\x00\x00\x74\x10"         # cmp ecx, 800;  je is_16_10
    cave += b"\x81\xf9\xb0\x04\x00\x00\x74\x08"         # cmp ecx, 1200; je is_16_10
    cave += b"\x81\xf9\x40\x06\x00\x00\x75\x0f"         # cmp ecx, 1600; jne done
    cave += b"\xba\x00\x00\x89\x40"                     # is_16_10: mov edx, hi32(800.0)
    cave += b"\xb8\x9a\x99\x99\x99"                     # mov eax, lo32(1.6)
    cave += b"\xbe\x99\x99\xf9\x3f"                     # mov esi, hi32(1.6)
    cave += b"\x89\x15" + struct.pack("<I", Addr.BASE_HEIGHT_DOUBLE + 4)
    cave += b"\xa3" + struct.pack("<I", Addr.CAMERA_ASPECT_DOUBLE)
    cave += b"\x89\x35" + struct.pack("<I", Addr.CAMERA_ASPECT_DOUBLE + 4)
    cave += b"\x5e\xc3"                                 # pop esi; ret

    pe.write_bytes(Addr.CAVE_ASPECT_VA, cave)
    pe.patch_call(Addr.SET_RESOLUTION_HOOK, Addr.CAVE_ASPECT_VA, nop_pad=1)


def _build_find_closest_res_fn(pe: PEBinary, fn_va: int) -> None:
    """Build FindClosestRes(ecx=target_w, edi=target_h) -> (ecx=best_w, edi=best_h)."""
    c = bytearray()
    c += b"\x53\x56"                                                  # push ebx; push esi
    c += b"\xbe\xff\xff\xff\x7f"                                      # mov esi, 0x7fffffff (best_dist)
    # Start at Entry 1 (+16) to skip Entry 0 (0, 0) = Fullscreen
    c += b"\xb8" + struct.pack("<I", Addr.RDATA_RES_TABLE_VA + 16)    # mov eax, table + 16
    c += b"\x51\x57"                                                  # push ecx; push edi (best_w, best_h fallback)
    # loop (off = 13):
    loop_off = len(c)
    c += b"\x8b\x10"                                                  # mov edx, [eax] (w)
    c += b"\x85\xd2"                                                  # test edx, edx
    js_done_idx = len(c)
    c += b"\x78\x00"                                                  # js done
    # Compute |w - target_w| + |h - target_h|
    c += b"\x2b\xd1"                                                  # sub edx, ecx
    c += b"\x79\x02\xf7\xda"                                          # jns +2; neg edx
    c += b"\x8b\x58\x04"                                              # mov ebx, [eax+4] (h)
    c += b"\x2b\xdf"                                                  # sub ebx, edi
    c += b"\x79\x02\xf7\xdb"                                          # jns +2; neg ebx
    c += b"\x03\xd3"                                                  # add edx, ebx (dist)
    c += b"\x3b\xd6"                                                  # cmp edx, esi
    jae_next_idx = len(c)
    c += b"\x73\x00"                                                  # jae next
    c += b"\x8b\xf2"                                                  # mov esi, edx
    c += b"\x8b\x10\x89\x54\x24\x04"                                  # mov edx, [eax]; mov [esp+4], edx
    c += b"\x8b\x58\x04\x89\x1c\x24"                                  # mov ebx, [eax+4]; mov [esp], ebx
    # next:
    next_off = len(c)
    c += b"\x83\xc0\x10"                                              # add eax, 16
    c += b"\xeb" + struct.pack("b", loop_off - (len(c) + 2))          # jmp loop
    # done:
    done_off = len(c)
    c += b"\x5f\x59"                                                  # pop edi; pop ecx
    c += b"\x5e\x5b\xc3"                                              # pop esi; pop ebx; ret

    c[js_done_idx + 1] = done_off - (js_done_idx + 2)
    c[jae_next_idx + 1] = next_off - (jae_next_idx + 2)
    pe.write_bytes(fn_va, c)


def install_resolution_validator(pe: PEBinary) -> None:
    """Enforce supported resolutions and kickstart with native desktop (or closest) resolution."""
    # Prevent Settings init from overwriting Entry 0 with arbitrary window sizes (e.g. 1222x772)
    pe.write_bytes(Addr.SETTINGS_OVERWRITE_RES0, b"\x90" * 12)

    # In windowed mode (after 0x56AA92: jne 0x56aab2), read configured (0x5c8ccbc, 0x5c8c8b4)
    # instead of SDL_GetWindowSize, while preserving Fullscreen (0x5c9d4a3 != 0) -> Entry 0!
    pe.write_bytes(
        0x0056AA94,
        b"\x8b\x15\xbc\xcc\xc8\x05"  # mov edx, [0x5c8ccbc] (configured width)
        b"\x8b\x3d" + struct.pack("<I", Addr.CUR_HEIGHT_GLOBAL) +  # mov edi, [0x5c8c8b4] (height)
        b"\xeb\x10",                 # jmp 0x56aab2
    )

    patch_va = Addr.PATCH_SECTION_RVA + 0x400000
    closest_va = patch_va + 0x260
    val_va = patch_va + 0x2C0
    kick_va = patch_va + 0x310

    _build_find_closest_res_fn(pe, closest_va)

    # 1. Hook ApplyResolution (0x59CED0): snap any unsupported (w, h) to closest supported resolution
    c_val = bytearray()
    c_val += b"\x8b\x4d\x0c"                                          # mov ecx, [ebp+0xc]
    c_val += b"\xe8" + pe.rel32(val_va + len(c_val), closest_va)      # call FindClosestRes
    c_val += b"\x89\x4d\x0c"                                          # mov [ebp+0xc], ecx
    c_val += b"\xa1" + struct.pack("<I", Addr.SDL_WINDOW_PTR)         # mov eax, [0x5c952c0]
    c_val += b"\xc3"                                                  # ret
    pe.write_bytes(val_va, c_val)
    pe.patch_call(Addr.APPLY_RESOLUTION_HOOK, val_va)

    # 2. Hook startup (0x59C753): detect native desktop bounds via SDL_GetDisplayBounds
    #    and apply exact or closest supported resolution as the initial kickstarting resolution
    c_kick = bytearray()
    c_kick += b"\x88\x1d" + struct.pack("<I", Addr.FULLSCREEN_FLAG)   # mov [0x5c9d4a3], bl (replaced)
    c_kick += b"\x53\x56\x57"                                         # push ebx; push esi; push edi
    c_kick += b"\x83\xec\x10"                                         # sub esp, 16 (SDL_Rect)
    c_kick += b"\x33\xc0"                                             # xor eax, eax (display 0)
    c_kick += b"\x8b\x0d" + struct.pack("<I", Addr.SDL_WINDOW_PTR)    # mov ecx, [0x5c952c0]
    c_kick += b"\x85\xc9\x74\x0a"                                     # test ecx, ecx; je +10
    c_kick += b"\x51\xff\x15" + struct.pack("<I", Addr.SDL_GET_WIN_DISPLAY_IDX)
    c_kick += b"\x83\xc4\x04"                                         # add esp, 4
    c_kick += b"\x8b\xd4\x52\x50"                                     # mov edx, esp; push edx; push eax
    c_kick += b"\xff\x15" + struct.pack("<I", Addr.SDL_GET_DISPLAY_BOUNDS)
    c_kick += b"\x83\xc4\x08"                                         # add esp, 8
    c_kick += b"\x85\xc0\x74\x0c"                                     # test eax, eax; je ok (+12)
    c_kick += b"\xb9\x00\x05\x00\x00\xbf\xd0\x02\x00\x00\xeb\x08"     # fallback 1280x720; jmp find
    c_kick += b"\x8b\x4c\x24\x08\x8b\x7c\x24\x0c"                     # ok: mov ecx, [esp+8]; mov edi, [esp+12]
    c_kick += b"\xe8" + pe.rel32(kick_va + len(c_kick), closest_va)   # call FindClosestRes
    c_kick += b"\x83\xc4\x10"                                         # add esp, 16
    c_kick += b"\x51\x6a\x00"                                         # push ecx (w); push 0 (windowed)
    c_kick += b"\xe8" + pe.rel32(kick_va + len(c_kick), Addr.APPLY_RESOLUTION_FN)
    c_kick += b"\x83\xc4\x08"                                         # add esp, 8
    c_kick += b"\x5f\x5e\x5b\xc3"                                     # pop edi; pop esi; pop ebx; ret
    pe.write_bytes(kick_va, c_kick)
    pe.patch_call(Addr.KICKSTART_RES_HOOK, kick_va, nop_pad=1)
