#include "game_addrs.hpp"
#include "hook.hpp"
#include "subsystems.hpp"

#include <windows.h>
#include <cstdlib>

namespace subsystems {

// Expanded resolution table replacing 0x00609AA0 (keeps Entry 0 = Fullscreen + originals through 8K)
static game::ResolutionEntry g_resolutions[] = {
    {0, 0, 0, 0},                   // Entry 0: Fullscreen (native)
    {1280, 720, 0, 0},              // Entry 1: 720p  (16:9)
    {1280, 800, 0, 0},              // Entry 2: 800p  (16:10 - Steam Deck native)
    {1366, 768, 0, 0},              // Entry 3: 768p  (16:9)
    {1600, 900, 0, 0},              // Entry 4: 900p  (16:9)
    {1920, 1080, 0, 0},             // Entry 5: 1080p (16:9)
    {1920, 1200, 0, 0},             // Entry 6: 1200p (16:10)
    {2560, 1440, 0, 0},             // Entry 7: 1440p / QHD (16:9)
    {2560, 1600, 0, 0},             // Entry 8: 1600p / WQXGA (16:10)
    {3840, 2160, 0, 0},             // Entry 9: 2160p / 4K UHD (16:9)
    {3840, 2400, 0, 0},             // Entry 10: 2400p / WQUXGA (16:10)
    {5120, 2880, 0, 0},             // Entry 11: 2880p / 5K (16:9)
    {5120, 3200, 0, 0},             // Entry 12: 3200p (16:10)
    {7680, 4320, 0, 0},             // Entry 13: 4320p / 8K UHD (16:9)
    {7680, 4800, 0, 0},             // Entry 14: 4800p (16:10)
    {0xFFFFFFFF, 0xFFFFFFFF, 0, 0}, // Sentinel
};

extern "C" void __stdcall on_set_resolution_cpp(uint32_t height) {
    game::g_curHeight = height;
    const uint64_t w10 = static_cast<uint64_t>(game::g_curWidth) * 10ULL;
    const uint64_t h16 = static_cast<uint64_t>(height) * 16ULL;
    const bool is_16_10 =
        (game::g_curWidth > 0 && w10 == h16)
        || (height == 800 || height == 1200 || height == 1600
            || height == 2400 || height == 3200 || height == 4800);
    game::g_baseHeight   = is_16_10 ? 800.0 : 720.0;
    game::g_cameraAspect = is_16_10 ? 1.6 : (30.0 / 17.0);
}

__attribute__((naked)) static void stub_set_resolution() {
    asm volatile(
        "push %ecx\n\t"
        "call _on_set_resolution_cpp@4\n\t"
        "ret\n\t"
    );
}

extern "C" void __stdcall store_y_offset_cpp(int32_t orig_y_off) {
    // Center 720p-authored 2D HUD frames/menus/text vertically inside 800-unit 16:10 canvas
    // (+40 * scale) while 3D viewport & full-screen BGs continue spanning 0..height.
    if (game::g_baseHeight == 800.0) {
        game::g_yOffset = static_cast<int32_t>(40.0f * game::g_viewScale + 0.5f);
    } else {
        game::g_yOffset = orig_y_off;
    }
}

__attribute__((naked)) static void stub_store_y_offset() {
    asm volatile(
        "push %eax\n\t"
        "call _store_y_offset_cpp@4\n\t"
        "ret\n\t"
    );
}

extern "C" int32_t __stdcall get_3d_viewport_y_cpp() {
    return (game::g_baseHeight == 800.0) ? 0 : game::g_yOffset;
}

__attribute__((naked)) static void stub_3d_viewport_y() {
    asm volatile(
        "push %eax\n\t"
        "push %ecx\n\t"
        "call _get_3d_viewport_y_cpp@0\n\t"
        "mov %eax, %edx\n\t"
        "pop %ecx\n\t"
        "pop %eax\n\t"
        "ret\n\t"
    );
}

extern "C" void __stdcall find_closest_resolution_cpp(uint32_t* io_w, uint32_t* io_h) {
    const int32_t tw = static_cast<int32_t>(*io_w);
    const int32_t th = static_cast<int32_t>(*io_h);

    int32_t best_dist = 0x7FFFFFFF;
    uint32_t best_w = 1280;
    uint32_t best_h = 720;

    // Start at Entry 1 to skip Entry 0 (0, 0) = Fullscreen
    for (size_t i = 1; g_resolutions[i].width != 0xFFFFFFFF; ++i) {
        const int32_t w = static_cast<int32_t>(g_resolutions[i].width);
        const int32_t h = static_cast<int32_t>(g_resolutions[i].height);
        const int32_t dist = std::abs(w - tw) + std::abs(h - th);
        if (dist < best_dist) {
            best_dist = dist;
            best_w = g_resolutions[i].width;
            best_h = g_resolutions[i].height;
        }
    }
    *io_w = best_w;
    *io_h = best_h;
}

__attribute__((naked)) static void stub_apply_resolution_validator() {
    asm volatile(
        "push %eax\n\t"
        "mov %edi, (%esp)\n\t"
        "mov %esp, %eax\n\t"
        "lea 0x0C(%ebp), %ecx\n\t"
        "push %eax\n\t"
        "push %ecx\n\t"
        "call _find_closest_resolution_cpp@8\n\t"
        "pop %edi\n\t"
        "mov 0x05C952C0, %eax\n\t"
        "ret\n\t"
    );
}

extern "C" void __stdcall kickstart_native_resolution_cpp() {
    using GetWinDispIdxFn = int(__cdecl*)(void*);
    using GetDispBoundsFn = int(__cdecl*)(int, game::SDL_Rect*);
    using ApplyResFn = void(__cdecl*)(uint8_t, uint32_t);

    auto get_disp_idx = *reinterpret_cast<GetWinDispIdxFn*>(game::addr::IAT_SDL_WIN_DISPIDX);
    auto get_bounds   = *reinterpret_cast<GetDispBoundsFn*>(game::addr::IAT_SDL_GET_BOUNDS);
    auto apply_res    = reinterpret_cast<ApplyResFn>(game::addr::APPLY_RESOLUTION);

    int disp = 0;
    if (game::g_sdlWindow) {
        disp = get_disp_idx(game::g_sdlWindow);
    }

    game::SDL_Rect rect{0, 0, 1280, 720};
    uint32_t w = 1280, h = 720;
    if (get_bounds(disp, &rect) == 0 && rect.w > 0 && rect.h > 0) {
        w = static_cast<uint32_t>(rect.w);
        h = static_cast<uint32_t>(rect.h);
    }
    find_closest_resolution_cpp(&w, &h);

    asm volatile(
        "push %0\n\t"
        "push $0\n\t"
        "mov %1, %%edi\n\t"
        "call *%2\n\t"
        "add $8, %%esp\n\t"
        :
        : "r"(w), "r"(h), "r"(apply_res)
        : "eax", "ecx", "edx", "edi"
    );
}

__attribute__((naked)) static void stub_kickstart_resolution() {
    asm volatile(
        "movb %bl, 0x05C9D4A3\n\t"
        "push %ebx\n\t"
        "push %esi\n\t"
        "push %edi\n\t"
        "call _kickstart_native_resolution_cpp@0\n\t"
        "pop %edi\n\t"
        "pop %esi\n\t"
        "pop %ebx\n\t"
        "ret\n\t"
    );
}

static void apply_borderless_state_impl(bool borderless) {
    if (!game::g_sdlWindow) return;

    using SetWindowBorderedFn = void(__cdecl*)(void* window, int bordered);
    static SetWindowBorderedFn s_set_window_bordered = nullptr;
    static bool s_resolved = false;
    if (!s_resolved) {
        s_resolved = true;
        HMODULE sdl = GetModuleHandleA("SDL2.dll");
        if (sdl) {
            s_set_window_bordered = reinterpret_cast<SetWindowBorderedFn>(
                reinterpret_cast<void*>(GetProcAddress(sdl, "SDL_SetWindowBordered")));
        }
    }
    if (s_set_window_bordered) {
        // SDL_SetWindowBordered takes SDL_TRUE (1) for bordered, SDL_FALSE (0) for borderless
        s_set_window_bordered(game::g_sdlWindow, borderless ? 0 : 1);
    }
}

void apply_borderless_state(bool borderless) {
    apply_borderless_state_impl(borderless);
}

const game::ResolutionEntry* get_resolutions() {
    return g_resolutions;
}

size_t get_resolution_count() {
    size_t count = 0;
    while (g_resolutions[count].width != 0xFFFFFFFFu) {
        ++count;
    }
    return count;
}

size_t get_current_resolution_index() {
    if (game::g_fullscreen != 0) return 0;
    for (size_t i = 1; g_resolutions[i].width != 0xFFFFFFFFu; ++i) {
        if (g_resolutions[i].width == game::g_curWidth &&
            g_resolutions[i].height == game::g_curHeight) {
            return i;
        }
    }
    return 1;
}

void apply_resolution_entry(size_t idx) {
    const size_t count = get_resolution_count();
    if (idx >= count) idx = 0;

    const uint32_t fs_arg = (idx == 0) ? 1u : 0u;
    const uint32_t w = g_resolutions[idx].width;
    const uint32_t h = g_resolutions[idx].height;
    const uint32_t apply_addr = game::addr::APPLY_RESOLUTION;

    game::g_fullscreen = static_cast<uint8_t>(fs_arg);
    asm volatile(
        "push %0\n\t"
        "push %1\n\t"
        "call *%3\n\t"
        "add $8, %%esp\n\t"
        :
        : "g"(w), "g"(fs_arg), "D"(h), "a"(apply_addr)
        : "ecx", "edx", "memory"
    );
}

extern "C" void __stdcall on_toggle_borderless_cpp() {
    auto& staging = *reinterpret_cast<volatile uint8_t*>(game::addr::SETTINGS_STAGING_BORDERLESS);
    staging = (staging == 0) ? 1u : 0u;  // 0 = Borderless On, 1 = Borderless Off
    apply_borderless_state(staging == 0);
}

__attribute__((naked)) static void stub_toggle_borderless() {
    asm volatile(
        "call _on_toggle_borderless_cpp@0\n\t"
        "mov $0x0056B7B1, %eax\n\t"
        "jmp *%eax\n\t"
    );
}

extern "C" void __stdcall on_settings_exit_cpp() {
    apply_borderless_state(game::g_borderless == 0);
}

__attribute__((naked)) static void stub_settings_exit() {
    asm volatile(
        "call _on_settings_exit_cpp@0\n\t"
        "pop %edi\n\t"
        "pop %esi\n\t"
        "xor %eax, %eax\n\t"
        "pop %ebx\n\t"
        "mov %ebp, %esp\n\t"
        "pop %ebp\n\t"
        "ret\n\t"
    );
}

extern "C" void __stdcall on_apply_resolution_end_cpp() {
    if (game::g_fullscreen == 0) {
        apply_borderless_state(game::g_borderless == 0);
    }
}

__attribute__((naked)) static void stub_apply_resolution_end() {
    asm volatile(
        "push %ecx\n\t"
        "call _on_apply_resolution_end_cpp@0\n\t"
        "pop %ecx\n\t"
        "mov $0x005A919E, %eax\n\t"
        "jmp *%eax\n\t"
    );
}

void init_resolution() {
    const uint32_t table_va = reinterpret_cast<uint32_t>(g_resolutions);
    hook::replace_dword_in_range(game::addr::TEXT_START, game::addr::TEXT_SIZE,
                                 game::addr::ORIG_RES_TABLE, table_va);
    hook::replace_dword_in_range(game::addr::TEXT_START, game::addr::TEXT_SIZE,
                                 game::addr::ORIG_RES_TABLE_H, table_va + 4);

    // Dynamic 16:9 / 16:10 aspect hook & centered 2D HUD offset (keeping 3D viewport at y=0)
    hook::detour_call(game::addr::SET_RES_HOOK, reinterpret_cast<void*>(&stub_set_resolution), 1);
    hook::detour_call(game::addr::STORE_Y_OFF_HOOK, reinterpret_cast<void*>(&stub_store_y_offset));
    hook::detour_call(game::addr::VIEWPORT_Y_HOOK, reinterpret_cast<void*>(&stub_3d_viewport_y), 1);

    // Enforce supported resolutions & native kickstart
    hook::detour_call(game::addr::APPLY_RES_HOOK, reinterpret_cast<void*>(&stub_apply_resolution_validator));
    hook::detour_call(game::addr::APPLY_RES_END_HOOK, reinterpret_cast<void*>(&stub_apply_resolution_end));
    hook::detour_call(game::addr::KICKSTART_HOOK, reinterpret_cast<void*>(&stub_kickstart_resolution), 1);

    // Apply Borderless immediately upon toggling in Settings, and keep synced on Save/Cancel
    hook::detour_jmp(game::addr::SETTINGS_BORDERLESS_TOGGLE, reinterpret_cast<void*>(&stub_toggle_borderless));
    hook::detour_jmp(game::addr::SETTINGS_EXIT_HOOK, reinterpret_cast<void*>(&stub_settings_exit));

    // Prevent Settings init from overwriting Entry 0 (Fullscreen) with clamped window sizes
    hook::nop_fill(game::addr::SETTINGS_RES0_WRITE, 12);

    // Read configured (g_curWidth, g_curHeight) in windowed mode while preserving Fullscreen -> Entry 0
    uint8_t settings_init_patch[14] = {
        0x8B, 0x15, 0xBC, 0xCC, 0xC8, 0x05, // mov edx, [0x5c8ccbc]
        0x8B, 0x3D, 0xB4, 0xC8, 0xC8, 0x05, // mov edi, [0x5c8c8b4]
        0xEB, 0x10                          // jmp 0x56aab2
    };
    hook::write_memory(game::addr::SETTINGS_INIT_HOOK, settings_init_patch, sizeof(settings_init_patch));
}

}  // namespace subsystems
