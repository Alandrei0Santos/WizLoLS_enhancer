#include "game_addrs.hpp"
#include "hook.hpp"
#include "subsystems.hpp"

#include <windows.h>
#include <cstdio>

namespace subsystems {

namespace {

constexpr uint32_t kTabGeneral  = 0;
constexpr uint32_t kTabGraphics = 1;
constexpr uint32_t kGraphicsRowCount = 4;  // 0: Resolution, 1: Borderless, 2: V-sync, 3: FPS

constexpr uint32_t kWidgetTabGeneral  = 100;
constexpr uint32_t kWidgetTabGraphics = 101;

constexpr int32_t kPanelScreenX = 0x118;
constexpr int32_t kPanelScreenY = 0xD2;

uint32_t s_dungeon_tab = kTabGeneral;
int32_t s_panel_w = 0x280;
int32_t s_tab0_x = 0x60;
int32_t s_tab0_w = 0x70;
int32_t s_tab1_x = 0x150;
int32_t s_tab1_w = 0x80;

volatile uint8_t& selected_row() {
    return *reinterpret_cast<volatile uint8_t*>(game::addr::DUNGEON_SEL_ROW);
}

void play_menu_sfx(uint32_t sfx_id) {
    asm volatile(
        "mov %1, %%ecx\n\t"
        "call *%%ecx\n\t"
        :
        : "a"(sfx_id), "i"(game::addr::PLAY_MENU_SFX)
        : "ecx", "edx", "memory"
    );
}

int32_t measure_text(const char* text, int32_t size) {
    using MeasureFn = int32_t(__stdcall*)(const char*, int32_t);
    return reinterpret_cast<MeasureFn>(game::addr::MEASURE_TEXT_WIDTH)(text, size);
}

void draw_packed_text(const char* text, int32_t x, int32_t y, uint8_t color_idx, int32_t font_size) {
    if (!text) return;
    *reinterpret_cast<volatile uint8_t*>(0x05C9D136) = 1;
    *reinterpret_cast<volatile uint32_t*>(0x00609D88) = 0xFF85FFF5u;
    *reinterpret_cast<volatile uint32_t*>(0x05C9D29C) = 0xFF000000u;
    *reinterpret_cast<volatile uint8_t*>(0x05C9D133) = 1;
    *reinterpret_cast<volatile int32_t*>(0x05ADB1EC) = font_size;
    *reinterpret_cast<volatile int32_t*>(0x05ADAE94) = font_size;

    const uint32_t packed = (static_cast<uint32_t>(color_idx) << 24) |
                            ((static_cast<uint32_t>(y) & 0xFFFu) << 12) |
                            (static_cast<uint32_t>(x) & 0xFFFu);
    asm volatile(
        "push %0\n\t"
        "mov %3, %%eax\n\t"
        "call *%%eax\n\t"
        "add $4, %%esp\n\t"
        :
        : "r"(text), "c"(0x00640080u), "d"(packed), "i"(game::addr::DRAW_PACKED_TEXT)
        : "eax", "memory"
    );
}

void draw_rect_bar(int32_t x, int32_t y, int32_t w, int32_t h, int32_t style) {
    using DrawRectFn = void(__cdecl*)(int32_t, int32_t, int32_t, int32_t, int32_t);
    reinterpret_cast<DrawRectFn>(game::addr::DRAW_RECT_BAR)(x, y, w, h, style);
}

uint32_t poll_widgets(uint32_t* state, int32_t* mouse_xy) {
    uint32_t poll_flags = 0;
    asm volatile(
        "push $0\n\t"
        "lea %1, %%eax\n\t"
        "push $0\n\t"
        "push %%eax\n\t"
        "lea %2, %%eax\n\t"
        "mov %3, %%ecx\n\t"
        "call *%%ecx\n\t"
        "add $12, %%esp\n\t"
        : "=a"(poll_flags)
        : "m"(*state), "m"(*mouse_xy), "i"(game::addr::POLL_MENU_WIDGETS)
        : "ecx", "edx", "memory"
    );
    return poll_flags;
}

void format_resolution_value(char* out, size_t cap, bool jp) {
    const size_t idx = get_current_resolution_index();
    if (idx == 0) {
        std::snprintf(out, cap, "%s", jp ? u8"フルスクリーン" : "Fullscreen");
        return;
    }
    const auto* res = get_resolutions();
    std::snprintf(out, cap, "%ux%u", res[idx].width, res[idx].height);
}

void adjust_graphics_row(uint32_t row, int32_t delta) {
    play_menu_sfx(2);
    switch (row) {
        case 0: {  // Resolution
            const size_t count = get_resolution_count();
            if (count == 0) break;
            int32_t idx = static_cast<int32_t>(get_current_resolution_index()) + delta;
            if (idx < 0) idx = static_cast<int32_t>(count) - 1;
            if (idx >= static_cast<int32_t>(count)) idx = 0;
            apply_resolution_entry(static_cast<size_t>(idx));
            break;
        }
        case 1: {  // Borderless (0 = On, 1 = Off)
            (void)delta;
            const uint8_t next = (game::g_borderless == 0) ? 1u : 0u;
            game::g_borderless = next;
            *reinterpret_cast<volatile uint8_t*>(game::addr::SETTINGS_STAGING_BORDERLESS) = next;
            if (game::g_fullscreen == 0) {
                apply_borderless_state(next == 0);
            }
            break;
        }
        case 2: {  // V-sync (0 = Off, 1 = On)
            (void)delta;
            const uint8_t next = (game::g_vsync == 0) ? 1u : 0u;
            game::g_vsync = next;
            *reinterpret_cast<volatile uint8_t*>(0x012A1D3E) = next;
            if (game::g_sdlWindow) {
                using SetSwapIntervalFn = int(__cdecl*)(int);
                auto set_swap = *reinterpret_cast<SetSwapIntervalFn*>(game::addr::IAT_SDL_GL_SET_SWAP_INTERVAL);
                if (set_swap) set_swap(next ? 1 : 0);
            }
            break;
        }
        case 3: {  // FPS
            int32_t idx = static_cast<int32_t>(get_fps_mode()) + delta;
            if (idx < 0) idx = 3;
            if (idx > 3) idx = 0;
            apply_fps_mode(static_cast<FpsMode>(idx));
            save_mod_config();
            break;
        }
        default:
            break;
    }
}

void exit_dungeon_settings() {
    using SaveDatFn = void(__cdecl*)();
    reinterpret_cast<SaveDatFn>(game::addr::SAVE_SETTINGS_DAT)();

    const uintptr_t parent = *reinterpret_cast<const uintptr_t*>(0x05C9D2B8);
    const uint32_t next_state = parent ? *reinterpret_cast<const uint32_t*>(parent + 0x18) : 0;
    *reinterpret_cast<volatile uint8_t*>(0x05C9D16A) = 1;
    if (next_state != 0) {
        *reinterpret_cast<volatile uint8_t*>(0x05C9D137) = 1;
        *reinterpret_cast<volatile uint32_t*>(0x05C9D2BC) = next_state;
    }
}

void register_tab_widgets(uint32_t& widx) {
    game::g_settingsWidgets[widx++] = {kWidgetTabGeneral,  kPanelScreenX + s_tab0_x - 10, kPanelScreenY + 0x0E, s_tab0_w + 20, 0x24};
    game::g_settingsWidgets[widx++] = {kWidgetTabGraphics, kPanelScreenX + s_tab1_x - 10, kPanelScreenY + 0x0E, s_tab1_w + 20, 0x24};
}

void update_graphics_tab() {
    uint32_t state[2] = {0u, static_cast<uint32_t>(selected_row())};
    if (state[1] >= kGraphicsRowCount) state[1] = 0u;
    int32_t mouse_xy[2] = {0, 0};

    using PollRowsFn = uint32_t(__cdecl*)(uint32_t*, int32_t, int32_t, int32_t, int32_t);
    const uint32_t action = reinterpret_cast<PollRowsFn>(0x00563340)(state, 4, 4, 13, 1);
    selected_row() = static_cast<uint8_t>(state[1]);

    uint32_t widx = 0;
    register_tab_widgets(widx);

    const int32_t row_w = s_panel_w - 0x20;
    const int32_t half_w = row_w / 2;
    for (uint32_t r = 0; r < kGraphicsRowCount; ++r) {
        const int32_t wy = kPanelScreenY + 0x58 + static_cast<int32_t>(r) * 0x28;
        game::g_settingsWidgets[widx++] = {r * 2u,      kPanelScreenX + 0x10,          wy, half_w, 0x20};
        game::g_settingsWidgets[widx++] = {r * 2u + 1u, kPanelScreenX + 0x10 + half_w, wy, half_w, 0x20};
    }
    game::g_settingsWidgetCnt = widx;

    const uint32_t poll_flags = poll_widgets(state, mouse_xy);
    game::g_settingsWidgetCnt = 0;

    if (action == 2u || (poll_flags & 4u)) {
        exit_dungeon_settings();
        return;
    }

    if (poll_flags & 1u) {
        const uint32_t hit = state[1];
        if (hit == kWidgetTabGeneral) {
            play_menu_sfx(1);
            s_dungeon_tab = kTabGeneral;
            selected_row() = 0;
            return;
        }
        if (hit == kWidgetTabGraphics) {
            play_menu_sfx(1);
            return;
        }
        if (hit < kGraphicsRowCount * 2u) {
            const uint32_t row = hit / 2u;
            const int32_t delta = (hit & 1u) ? 1 : -1;
            selected_row() = static_cast<uint8_t>(row);
            adjust_graphics_row(row, delta);
            return;
        }
    }

    if (state[1] < kGraphicsRowCount) {
        selected_row() = static_cast<uint8_t>(state[1]);
    }

    const uint8_t rep_lo = *reinterpret_cast<const uint8_t*>(game::addr::P1_INPUT_REPEAT);
    const uint32_t row = selected_row();

    if (row < kGraphicsRowCount) {
        if (rep_lo & 0x20u) {  // Right
            adjust_graphics_row(row, 1);
        } else if (rep_lo & 0x80u) {  // Left
            adjust_graphics_row(row, -1);
        } else if (action == 1u) {  // Confirm button (JP/EN mode aware) -> cycle forward
            adjust_graphics_row(row, 1);
        }
    }
}

void draw_graphics_content() {
    const bool jp = is_japanese_lang();
    const uint32_t sel = selected_row();

    const char* labels[kGraphicsRowCount] = {
        jp ? u8"解像度" : "Resolution",
        jp ? u8"ボーダレス" : "Borderless",
        jp ? u8"垂直同期" : "V-sync",
        "FPS",
    };

    char res_buf[32];
    format_resolution_value(res_buf, sizeof(res_buf), jp);
    const char* values[kGraphicsRowCount] = {
        res_buf,
        (game::g_borderless == 0) ? "On" : "Off",
        (game::g_vsync != 0) ? "On" : "Off",
        get_fps_label(get_fps_mode(), jp),
    };

    const int32_t label_right_x = s_panel_w / 3;
    const int32_t value_center_x = (s_panel_w * 2) / 3 + 0x20;

    for (uint32_t i = 0; i < kGraphicsRowCount; ++i) {
        const int32_t y_bar = 0x58 + static_cast<int32_t>(i) * 0x28;
        const int32_t y_txt = y_bar + 2;

        if (sel == i) {
            draw_rect_bar(0x10, y_bar, s_panel_w - 0x20, 0x20, -0xA8);
        }

        const int32_t lbl_w = measure_text(labels[i], 0x1C);
        draw_packed_text(labels[i], label_right_x - lbl_w, y_txt, 0x03, 0x1C);

        char val_buf[48];
        std::snprintf(val_buf, sizeof(val_buf), (sel == i) ? "< %s >" : "%s", values[i]);
        const int32_t val_w = measure_text(val_buf, 0x1C);
        draw_packed_text(val_buf, value_center_x - val_w / 2, y_txt, (sel == i) ? 0x03 : 0x0B, 0x1C);
    }
}

}  // namespace

extern "C" void __stdcall dungeon_settings_update_cpp() {
    const uint32_t edge = *reinterpret_cast<const uint32_t*>(game::addr::P1_INPUT_EDGE);

    // L1 (0x0400) / R1 (0x0800) shoulder buttons switch tabs from any row
    if ((edge & 0x0400u) && s_dungeon_tab == kTabGraphics) {
        play_menu_sfx(1);
        s_dungeon_tab = kTabGeneral;
        selected_row() = 0;
        return;
    }
    if ((edge & 0x0800u) && s_dungeon_tab == kTabGeneral) {
        play_menu_sfx(1);
        s_dungeon_tab = kTabGraphics;
        selected_row() = 0;
        return;
    }

    if (s_dungeon_tab == kTabGraphics) {
        update_graphics_tab();
        return;
    }

    // Check mouse click on the Graphics tab while on General tab
    uint32_t tab_state[2] = {0u, 0u};
    int32_t tab_mouse[2] = {0, 0};
    uint32_t widx = 0;
    register_tab_widgets(widx);
    game::g_settingsWidgetCnt = widx;
    const uint32_t tab_flags = poll_widgets(tab_state, tab_mouse);
    game::g_settingsWidgetCnt = 0;
    if ((tab_flags & 1u) && tab_state[1] == kWidgetTabGraphics) {
        play_menu_sfx(1);
        s_dungeon_tab = kTabGraphics;
        selected_row() = 0;
        return;
    }

    using OrigUpdateFn = void(__cdecl*)();
    reinterpret_cast<OrigUpdateFn>(game::addr::DUNGEON_SETTINGS_ORIG_UPDATE)();
}

extern "C" uint32_t __stdcall draw_dungeon_tabs_cpp(uintptr_t panel_obj) {
    if (panel_obj) {
        const int32_t pw = *reinterpret_cast<const int32_t*>(panel_obj + 0xD0);
        if (pw > 0x100 && pw < 0x800) {
            s_panel_w = pw;
        }
    }

    const bool jp = is_japanese_lang();
    const char* tab0_title = jp ? u8"一般" : "General";
    const char* tab1_title = jp ? u8"グラフィック" : "Graphics";

    const int32_t tw0 = measure_text(tab0_title, 0x20);
    const int32_t tw1 = measure_text(tab1_title, 0x20);
    const int32_t x0 = (s_panel_w / 3) - tw0 / 2;
    const int32_t x1 = ((s_panel_w * 2) / 3) - tw1 / 2;

    s_tab0_x = x0;
    s_tab0_w = tw0;
    s_tab1_x = x1;
    s_tab1_w = tw1;

    if (s_dungeon_tab == kTabGeneral) {
        draw_rect_bar(x0 - 10, 0x0E, tw0 + 20, 0x24, -0xA8);
    } else {
        draw_rect_bar(x1 - 10, 0x0E, tw1 + 20, 0x24, -0xA8);
    }

    draw_packed_text(tab0_title, x0, 0x10, (s_dungeon_tab == kTabGeneral) ? 0x0A : 0x12, 0x20);
    draw_packed_text(tab1_title, x1, 0x10, (s_dungeon_tab == kTabGraphics) ? 0x0A : 0x12, 0x20);

    if (s_dungeon_tab == kTabGraphics) {
        draw_rect_bar(8, 0x40, s_panel_w - 0x10, 4, -1);
        draw_graphics_content();
        return 1u;
    }
    return 0u;
}

__attribute__((naked)) static void stub_dungeon_settings_draw() {
    asm volatile(
        "push 0x8(%ebp)\n\t"
        "call _draw_dungeon_tabs_cpp@4\n\t"
        "test %eax, %eax\n\t"
        "jnz 1f\n\t"
        "mov 0x8(%ebp), %edi\n\t"
        "push $0\n\t"
        "mov $0x0056F4B4, %eax\n\t"
        "jmp *%eax\n\t"
        "1:\n\t"
        "mov -0x3C(%ebp), %edi\n\t"
        "mov -0x38(%ebp), %esi\n\t"
        "mov -0x34(%ebp), %ebx\n\t"
        "mov %ebp, %esp\n\t"
        "pop %ebp\n\t"
        "ret\n\t"
    );
}

void init_dungeon_settings() {
    hook::detour_call(game::addr::DUNGEON_SETTINGS_UPDATE_CALL,
                      reinterpret_cast<void*>(&dungeon_settings_update_cpp));
    hook::detour_jmp(game::addr::DUNGEON_SETTINGS_DRAW_HOOK,
                     reinterpret_cast<void*>(&stub_dungeon_settings_draw));
}

}  // namespace subsystems
