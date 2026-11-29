#pragma once

#include <windows.h>
#include <cstdint>
#include <cstring>

namespace hook {

inline bool make_rwx(uintptr_t start, size_t size) {
    DWORD old_prot = 0;
    return VirtualProtect(reinterpret_cast<void*>(start), size, PAGE_EXECUTE_READWRITE, &old_prot) != 0;
}

inline bool write_memory(uintptr_t target, const void* data, size_t size) {
    DWORD old_prot = 0;
    if (!VirtualProtect(reinterpret_cast<void*>(target), size, PAGE_EXECUTE_READWRITE, &old_prot)) {
        return false;
    }
    std::memcpy(reinterpret_cast<void*>(target), data, size);
    VirtualProtect(reinterpret_cast<void*>(target), size, old_prot, &old_prot);
    return true;
}

inline bool write_u8(uintptr_t target, uint8_t val) {
    return write_memory(target, &val, 1);
}

inline bool write_u32(uintptr_t target, uint32_t val) {
    return write_memory(target, &val, 4);
}

inline bool nop_fill(uintptr_t target, size_t count) {
    uint8_t buf[64];
    if (count > sizeof(buf)) return false;
    std::memset(buf, 0x90, count);
    return write_memory(target, buf, count);
}

inline bool detour_jmp(uintptr_t target, const void* replacement, size_t nop_pad = 0) {
    uint8_t buf[32]{};
    buf[0] = 0xE9;
    const int32_t rel = static_cast<int32_t>(reinterpret_cast<uintptr_t>(replacement) - (target + 5));
    std::memcpy(buf + 1, &rel, 4);
    for (size_t i = 0; i < nop_pad && 5 + i < sizeof(buf); ++i) {
        buf[5 + i] = 0x90;
    }
    return write_memory(target, buf, 5 + nop_pad);
}

inline bool detour_call(uintptr_t target, const void* replacement, size_t nop_pad = 0) {
    uint8_t buf[32]{};
    buf[0] = 0xE8;
    const int32_t rel = static_cast<int32_t>(reinterpret_cast<uintptr_t>(replacement) - (target + 5));
    std::memcpy(buf + 1, &rel, 4);
    for (size_t i = 0; i < nop_pad && 5 + i < sizeof(buf); ++i) {
        buf[5 + i] = 0x90;
    }
    return write_memory(target, buf, 5 + nop_pad);
}

inline void replace_dword_in_range(uintptr_t start, size_t size, uint32_t old_val, uint32_t new_val) {
    auto* ptr = reinterpret_cast<uint8_t*>(start);
    for (size_t i = 0; i + 4 <= size; ++i) {
        uint32_t cur = 0;
        std::memcpy(&cur, ptr + i, 4);
        if (cur == old_val) {
            write_u32(start + i, new_val);
            i += 3;
        }
    }
}

}  // namespace hook
