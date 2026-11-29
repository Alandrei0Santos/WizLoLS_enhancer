"""Initial framerate cap patch."""

"""Initial framerate cap and framerate-independent 30 Hz input repeat."""

import struct

from ..constants import FPS_MODES, IMAGE_BASE, Addr
from ..pe import PEBinary


def apply_initial_fps_patch(pe: PEBinary, fps_mode: str) -> None:
    """Set the default frame interval and spin-wait instruction before settings.dat loads."""
    mode_map = {name: interval for name, _, interval in FPS_MODES}
    if fps_mode == "uncapped":
        pe.write_bytes(Addr.FPS_SPINWAIT_JNP, b"\x90\x90")
        print("[+] Uncapped refresh rate patch applied.")
    else:
        pe.write_f64(Addr.FPS_INTERVAL_DOUBLE, mode_map[fps_mode])
        pe.write_bytes(Addr.FPS_SPINWAIT_JNP, b"\x7b\xd2")
        print(f"[+] {fps_mode} FPS patch applied.")


def install_realtime_input_repeat(pe: PEBinary) -> None:
    """Gate UpdateInput auto-repeat to a real-time 30 Hz QueryPerformanceCounter timer."""
    patch_va = IMAGE_BASE + Addr.PATCH_SECTION_RVA
    data_va = patch_va + 0x400   # qpc_last(8), qpc_now(8), interval(8), tick_ready(4)
    tick_va = patch_va + 0x430
    check_va = patch_va + 0x4D0

    pe.write_f64(data_va + 0x10, 1.0 / 30.0)

    # 1. UpdateRepeatTick() hooked at 0x567A74 (7 bytes: mov dword ptr [edi+0x34], 0)
    c_tick = bytearray()
    c_tick += b"\xc7\x47\x34\x00\x00\x00\x00"                         # mov [edi+0x34], 0
    c_tick += b"\x81\xff" + struct.pack("<I", Addr.P1_INPUT_STRUCT)   # cmp edi, 0x5c8861c
    jne_ret = len(c_tick)
    c_tick += b"\x75\x00"                                             # jne done
    c_tick += b"\x50\x51\x52"                                         # push eax; push ecx; push edx
    c_tick += b"\x68" + struct.pack("<I", data_va + 0x08)             # push &qpc_now
    c_tick += b"\xff\x15" + struct.pack("<I", Addr.QPC_FN)            # call QueryPerformanceCounter
    # If qpc_last == 0, initialize qpc_last = qpc_now and tick_ready = 0
    c_tick += b"\xa1" + struct.pack("<I", data_va + 0x00)             # mov eax, lo(qpc_last)
    c_tick += b"\x0b\x05" + struct.pack("<I", data_va + 0x04)         # or eax, hi(qpc_last)
    jnz_calc = len(c_tick)
    c_tick += b"\x75\x00"                                             # jnz calc_elapsed
    c_tick += b"\xa1" + struct.pack("<I", data_va + 0x08)
    c_tick += b"\xa3" + struct.pack("<I", data_va + 0x00)
    c_tick += b"\xa1" + struct.pack("<I", data_va + 0x0C)
    c_tick += b"\xa3" + struct.pack("<I", data_va + 0x04)
    jmp_zero = len(c_tick)
    c_tick += b"\xeb\x00"                                             # jmp set_zero
    # calc_elapsed:
    calc_off = len(c_tick)
    c_tick += b"\xdf\x2d" + struct.pack("<I", data_va + 0x08)         # fild qword ptr [qpc_now]
    c_tick += b"\xdf\x2d" + struct.pack("<I", data_va + 0x00)         # fild qword ptr [qpc_last]
    c_tick += b"\xde\xe9"                                             # fsubp st(1), st
    c_tick += b"\xdf\x2d" + struct.pack("<I", Addr.QPC_FREQ)          # fild qword ptr [qpc_freq]
    c_tick += b"\xde\xf9"                                             # fdivp st(1), st
    c_tick += b"\xdc\x1d" + struct.pack("<I", data_va + 0x10)         # fcomp qword ptr [1/30]
    c_tick += b"\xdf\xe0\xf6\xc4\x05"                                 # fnstsw ax; test ah, 5
    jnp_zero = len(c_tick)
    c_tick += b"\x7b\x00"                                             # jnp set_zero (< 1/30s)
    # >= 1/30s: qpc_last = qpc_now, tick_ready = 1
    c_tick += b"\xa1" + struct.pack("<I", data_va + 0x08)
    c_tick += b"\xa3" + struct.pack("<I", data_va + 0x00)
    c_tick += b"\xa1" + struct.pack("<I", data_va + 0x0C)
    c_tick += b"\xa3" + struct.pack("<I", data_va + 0x04)
    c_tick += b"\xc6\x05" + struct.pack("<IB", data_va + 0x18, 1)     # mov byte ptr [tick_ready], 1
    jmp_pop = len(c_tick)
    c_tick += b"\xeb\x00"                                             # jmp pop_done
    # set_zero:
    zero_off = len(c_tick)
    c_tick += b"\xc6\x05" + struct.pack("<IB", data_va + 0x18, 0)     # mov byte ptr [tick_ready], 0
    # pop_done:
    pop_off = len(c_tick)
    c_tick += b"\x5a\x59\x58"                                         # pop edx; pop ecx; pop eax
    # done:
    done_off = len(c_tick)
    c_tick += b"\xc3"                                                 # ret

    c_tick[jne_ret + 1] = done_off - (jne_ret + 2)
    c_tick[jnz_calc + 1] = calc_off - (jnz_calc + 2)
    c_tick[jmp_zero + 1] = zero_off - (jmp_zero + 2)
    c_tick[jnp_zero + 1] = zero_off - (jnp_zero + 2)
    c_tick[jmp_pop + 1] = pop_off - (jmp_pop + 2)

    pe.write_bytes(tick_va, c_tick)
    pe.patch_call(Addr.REPEAT_TICK_HOOK, tick_va, nop_pad=2)

    # 2. CheckRepeatTick() hooked at 0x567A99 (5 bytes: mov dl, [ecx]; cmp dl, [eax+2])
    c_chk = bytearray()
    c_chk += b"\x80\x3d" + struct.pack("<IB", data_va + 0x18, 0)      # cmp byte ptr [tick_ready], 0
    je_no_tick = len(c_chk)
    c_chk += b"\x74\x00"                                              # je no_tick
    c_chk += b"\x8a\x11\x3a\x50\x02\xc3"                              # mov dl, [ecx]; cmp dl, [eax+2]; ret
    # no_tick: skip hold counter; only fire if newly pressed ([edi+8] & si)
    no_tick_off = len(c_chk)
    c_chk += b"\x83\xc4\x04"                                          # add esp, 4 (drop return addr)
    c_chk += b"\x66\x85\x77\x08"                                      # test word ptr [edi+8], si
    jz_clear = len(c_chk)
    c_chk += b"\x74\x00"                                              # jz 0x567ac5
    c_chk += b"\x66\x09\x30"                                          # or word ptr [eax], si
    jmp_next = len(c_chk)
    c_chk += b"\xe9" + pe.rel32(check_va + jmp_next, 0x00567ACA)      # jmp 0x567aca
    # clear_bit:
    clear_off = len(c_chk)
    c_chk += b"\xe9" + pe.rel32(check_va + clear_off, 0x00567AC5)     # jmp 0x567ac5

    c_chk[je_no_tick + 1] = no_tick_off - (je_no_tick + 2)
    c_chk[jz_clear + 1] = clear_off - (jz_clear + 2)

    pe.write_bytes(check_va, c_chk)
    pe.patch_call(Addr.REPEAT_CHECK_HOOK, check_va)
