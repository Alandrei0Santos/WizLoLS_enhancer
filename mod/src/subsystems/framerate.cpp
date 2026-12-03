#include "game_addrs.hpp"
#include "hook.hpp"
#include "subsystems.hpp"

#include <windows.h>

namespace subsystems {

enum class ConfirmStyle : uint32_t {
    Western  = 0,  // A / Cross = Confirm, B / Circle = Cancel
    Japanese = 1,  // B / Circle = Confirm, A / Cross = Cancel
};

static FpsMode g_fpsMode = FpsMode::Fps60;
static ConfirmStyle g_confirmStyle = ConfirmStyle::Western;
static const char* const kFpsLabelsEn[4] = {"60 FPS", "30 FPS", "120 FPS", "Uncapped"};
static const char* const kFpsLabelsJp[4] = {"60 FPS", "30 FPS", "120 FPS", u8"無制限"};
static const char* const kConfirmLabelsEn[2] = {"Western", "Japanese"};
static const char* const kConfirmLabelsJp[2] = {u8"欧米式", u8"日本式"};

bool is_japanese_lang() {
    return game::g_langPtr && (*game::g_langPtr == 0);
}

FpsMode get_fps_mode() {
    return g_fpsMode;
}

const char* get_fps_label(FpsMode mode, bool jp) {
    return (jp ? kFpsLabelsJp : kFpsLabelsEn)[static_cast<uint32_t>(mode) & 3u];
}

// Real-time 30 Hz input repeat state
static LARGE_INTEGER g_qpcLast{};
extern "C" {
volatile uint8_t g_repeatTickReady = 0;
}

void apply_fps_mode(FpsMode mode) {
    g_fpsMode = mode;
    switch (mode) {
        case FpsMode::Fps60:
            game::g_fpsInterval = 1.0 / 60.0;
            hook::write_memory(game::addr::FRAME_LIMITER_JNP, "\x7B\xD2", 2);
            break;
        case FpsMode::Fps30:
            game::g_fpsInterval = 1.0 / 30.0;
            hook::write_memory(game::addr::FRAME_LIMITER_JNP, "\x7B\xD2", 2);
            break;
        case FpsMode::Fps120:
            game::g_fpsInterval = 1.0 / 120.0;
            hook::write_memory(game::addr::FRAME_LIMITER_JNP, "\x7B\xD2", 2);
            break;
        case FpsMode::Uncapped:
            hook::write_memory(game::addr::FRAME_LIMITER_JNP, "\x90\x90", 2);
            break;
    }
}

void apply_confirm_style(ConfirmStyle style) {
    g_confirmStyle = style;
    const uint32_t map_pair[2] = {
        (style == ConfirmStyle::Japanese) ? 1u : 0u,  // Confirm bit (0x4000) <- B(1) or A(0)
        (style == ConfirmStyle::Japanese) ? 0u : 1u,  // Cancel bit  (0x2000) <- A(0) or B(1)
    };
    // Update both gamepad profiles [0] (PS/DS4) and [1] (Xbox/Steam Deck) in 0x00608570
    hook::write_memory(game::addr::PAD_BTN_TABLE + 16, map_pair, sizeof(map_pair));
    hook::write_memory(game::addr::PAD_BTN_TABLE + 64 + 16, map_pair, sizeof(map_pair));
}

// ---------------------------------------------------------------------------
// Real-time 30 Hz Input Auto-Repeat (framerate-independent)
// ---------------------------------------------------------------------------

extern "C" void __stdcall update_repeat_tick_cpp(uintptr_t input_struct) {
    if (input_struct != game::addr::P1_INPUT_STRUCT) return;

    LARGE_INTEGER now{};
    QueryPerformanceCounter(&now);
    if (g_qpcLast.QuadPart == 0) {
        g_qpcLast = now;
        g_repeatTickReady = 0;
        return;
    }

    const double elapsed = static_cast<double>(now.QuadPart - g_qpcLast.QuadPart) /
                           static_cast<double>(game::g_qpcFreq);
    if (elapsed >= (1.0 / 30.0)) {
        g_qpcLast = now;
        g_repeatTickReady = 1;
    } else {
        g_repeatTickReady = 0;
    }
}

__attribute__((naked)) static void stub_repeat_tick() {
    asm volatile(
        "movl $0, 0x34(%edi)\n\t"
        "push %eax\n\t"
        "push %ecx\n\t"
        "push %edx\n\t"
        "push %edi\n\t"
        "call _update_repeat_tick_cpp@4\n\t"
        "pop %edx\n\t"
        "pop %ecx\n\t"
        "pop %eax\n\t"
        "ret\n\t"
    );
}

__attribute__((naked)) static void stub_repeat_check() {
    asm volatile(
        "cmpb $0, _g_repeatTickReady\n\t"
        "je 1f\n\t"
        "movb (%ecx), %dl\n\t"
        "cmpb 2(%eax), %dl\n\t"
        "ret\n\t"
        "1:\n\t"
        "add $4, %esp\n\t"
        "testw %si, 8(%edi)\n\t"
        "jz 2f\n\t"
        "orw %si, (%eax)\n\t"
        "push $0x00567ACA\n\t"
        "ret\n\t"
        "2:\n\t"
        "push $0x00567AC5\n\t"
        "ret\n\t"
    );
}

// ---------------------------------------------------------------------------
// Settings Menu FPS Row & settings.dat / LoLS_mod.cfg Persistence
// ---------------------------------------------------------------------------

namespace {

struct ModConfig {
    uint32_t magic;
    uint32_t version;
    uint32_t fps_mode;
    uint32_t confirm_style;
};

constexpr uint32_t kModCfgMagic   = 0x434D4C57;  // 'WLMC'
constexpr uint32_t kModCfgVersion = 1;

static const char* const kModCfgSuffix = "/LoLS_mod.cfg";

void build_mod_cfg_path(char* out, size_t cap) {
    const char* save_dir = reinterpret_cast<const char*>(game::addr::SAVE_DIR);
    size_t pos = 0;
    if (save_dir && save_dir[0] != '\0') {
        while (save_dir[pos] != '\0' && (pos + 20) < cap) {
            out[pos] = save_dir[pos];
            ++pos;
        }
        if (pos > 0 && (out[pos - 1] == '/' || out[pos - 1] == '\\')) {
            --pos;
        }
        for (size_t i = 0; kModCfgSuffix[i] != '\0' && (pos + 1) < cap; ++i) {
            out[pos++] = kModCfgSuffix[i];
        }
        out[pos] = '\0';
        return;
    }
    const char* fallback = kModCfgSuffix + 1;
    for (size_t i = 0; fallback[i] != '\0' && (pos + 1) < cap; ++i) {
        out[pos++] = fallback[i];
    }
    out[pos] = '\0';
}

}  // namespace

void save_mod_config() {
    char path[320];
    build_mod_cfg_path(path, sizeof(path));
    HANDLE h = CreateFileA(path, GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (h == INVALID_HANDLE_VALUE) return;

    const ModConfig cfg{
        kModCfgMagic,
        kModCfgVersion,
        static_cast<uint32_t>(g_fpsMode),
        static_cast<uint32_t>(g_confirmStyle),
    };
    DWORD written = 0;
    WriteFile(h, &cfg, sizeof(cfg), &written, nullptr);
    CloseHandle(h);
}

namespace {

bool load_mod_config() {
    char path[320];
    build_mod_cfg_path(path, sizeof(path));
    HANDLE h = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (h == INVALID_HANDLE_VALUE) return false;

    ModConfig cfg{};
    DWORD read = 0;
    const BOOL ok = ReadFile(h, &cfg, sizeof(cfg), &read, nullptr);
    CloseHandle(h);
    if (!ok || read != sizeof(cfg) || cfg.magic != kModCfgMagic || cfg.version != kModCfgVersion) {
        return false;
    }

    apply_fps_mode(cfg.fps_mode <= 3 ? static_cast<FpsMode>(cfg.fps_mode) : FpsMode::Fps60);
    apply_confirm_style(cfg.confirm_style <= 1 ? static_cast<ConfirmStyle>(cfg.confirm_style) : ConfirmStyle::Western);
    return true;
}

}  // namespace

extern "C" void __stdcall on_load_settings_cpp(uint8_t saved_fps, uint8_t saved_confirm) {
    apply_fps_mode(saved_fps <= 3 ? static_cast<FpsMode>(saved_fps) : FpsMode::Fps60);
    apply_confirm_style(saved_confirm <= 1 ? static_cast<ConfirmStyle>(saved_confirm) : ConfirmStyle::Western);
}

extern "C" void __stdcall on_post_load_settings_cpp() {
    if (!load_mod_config()) {
        apply_fps_mode(g_fpsMode);
        apply_confirm_style(g_confirmStyle);
    }
}

extern "C" uint8_t __stdcall on_get_fps_byte_cpp() {
    return static_cast<uint8_t>(g_fpsMode);
}

extern "C" uint8_t __stdcall on_get_confirm_byte_cpp() {
    return static_cast<uint8_t>(g_confirmStyle);
}

__attribute__((naked)) static void stub_load_settings() {
    asm volatile(
        "mov $0x0059CFD0, %edx\n\t"
        "call *%edx\n\t"
        "movzbl -0x11B(%ebp), %eax\n\t"
        "push %eax\n\t"
        "movzbl -0x145(%ebp), %eax\n\t"
        "push %eax\n\t"
        "call _on_load_settings_cpp@8\n\t"
        "ret\n\t"
    );
}

__attribute__((naked)) static void stub_load_settings_end() {
    asm volatile(
        "push %ecx\n\t"
        "call _on_post_load_settings_cpp@0\n\t"
        "pop %ecx\n\t"
        "mov $0x005A919E, %eax\n\t"
        "jmp *%eax\n\t"
    );
}

__attribute__((naked)) static void stub_save_settings() {
    asm volatile(
        "movl $0x0453534C, 0x20(%esp)\n\t"
        "call _on_get_fps_byte_cpp@0\n\t"
        "movb %al, 0x2B(%esp)\n\t"
        "call _on_get_confirm_byte_cpp@0\n\t"
        "movb %al, 0x55(%esp)\n\t"
        "ret\n\t"
    );
}

extern "C" void __stdcall adjust_fps_cpp(int32_t delta) {
    asm volatile("mov $2, %%eax; call *%0" : : "r"(game::addr::PLAY_MENU_SFX) : "eax", "ecx", "edx");
    int32_t idx = static_cast<int32_t>(g_fpsMode) + delta;
    if (idx < 0) idx = 3;
    if (idx > 3) idx = 0;
    apply_fps_mode(static_cast<FpsMode>(idx));
    save_mod_config();
}

__attribute__((naked)) static void stub_adjust_fps() {
    asm volatile(
        "push %esi\n\t"
        "call _adjust_fps_cpp@4\n\t"
        "mov $0x0056B7B1, %eax\n\t"
        "jmp *%eax\n\t"
    );
}

extern "C" void __stdcall adjust_confirm_cpp(int32_t delta) {
    (void)delta;
    asm volatile("mov $2, %%eax; call *%0" : : "r"(game::addr::PLAY_MENU_SFX) : "eax", "ecx", "edx");
    apply_confirm_style(g_confirmStyle == ConfirmStyle::Western ? ConfirmStyle::Japanese : ConfirmStyle::Western);
    save_mod_config();
}

__attribute__((naked)) static void stub_adjust_confirm() {
    asm volatile(
        "push %esi\n\t"
        "call _adjust_confirm_cpp@4\n\t"
        "mov $0x0056B7B1, %eax\n\t"
        "jmp *%eax\n\t"
    );
}

static uint32_t g_settingsSwitchTable[10] = {
    0x0056B650, 0x0056B684, 0x0056B6D7, 0x0056B6F5,
    0x0056B714, 0x0056B743, 0x0056B76D, 0x0056B797,
    reinterpret_cast<uint32_t>(&stub_adjust_fps),
    reinterpret_cast<uint32_t>(&stub_adjust_confirm),
};

static int32_t measure_text_width(const char* text) {
    int32_t w = 0;
    asm volatile(
        "push $0x20\n\t"
        "push %1\n\t"
        "call *%2\n\t"
        : "=a"(w)
        : "r"(text), "r"(game::addr::MEASURE_TEXT_WIDTH)
        : "ecx", "edx"
    );
    return w;
}

static void draw_text_at(const char* text, int32_t x, int32_t y) {
    const char* t = text;
    asm volatile(
        "push $0\n\t"
        "push $0\n\t"
        "push $0\n\t"
        "push $0x20\n\t"
        "push $0x20\n\t"
        "push $-1\n\t"
        "push %2\n\t"
        "push %1\n\t"
        "push %3\n\t"
        "call *%4\n\t"
        : "+a"(t)
        : "r"(x), "r"(y), "r"(game::g_fontHandle), "r"(game::addr::DRAW_TEXT)
        : "ecx", "edx", "memory"
    );
}

static void draw_arrows_at(int32_t width, int32_t y) {
    int32_t w_io = width;
    int32_t y_io = y;
    asm volatile(
        "call *%2\n\t"
        : "+a"(w_io), "+D"(y_io)
        : "r"(game::addr::DRAW_ARROWS)
        : "ecx", "edx", "memory"
    );
}

static void draw_selector_row(uint32_t row_idx, const char* label, const char* value, int32_t y) {
    draw_text_at(label, 0x12C, y);

    const int32_t width = measure_text_width(value);
    const int32_t half_w = width / 2;
    draw_text_at(value, 0x352 - half_w, y);

    const uint32_t idx = game::g_settingsWidgetCnt;
    game::g_settingsWidgets[idx]     = {0x40u | row_idx, 0x320 - half_w, y, 0x32, 0x20};
    game::g_settingsWidgets[idx + 1] = {0x80u | row_idx, 0x352 - half_w, y, width + 0x32, 0x20};
    game::g_settingsWidgetCnt = idx + 2;

    if (game::g_settingsSelRow == row_idx) {
        draw_arrows_at(width, y);
    }
}

extern "C" void __stdcall draw_fps_row_cpp() {
    const bool jp = is_japanese_lang();
    const char* fps_val = (jp ? kFpsLabelsJp : kFpsLabelsEn)[static_cast<uint32_t>(g_fpsMode) & 3];
    const char* confirm_lbl = jp ? u8"決定ボタン" : "Confirm";
    const char* confirm_val = (jp ? kConfirmLabelsJp : kConfirmLabelsEn)[static_cast<uint32_t>(g_confirmStyle) & 1];

    draw_selector_row(8, "FPS", fps_val, 0x1C2);
    draw_selector_row(9, confirm_lbl, confirm_val, 0x1E0);
}

__attribute__((naked)) static void stub_draw_fps_row() {
    asm volatile(
        "call _draw_fps_row_cpp@0\n\t"
        "mov 0x05C95728, %ecx\n\t"
        "ret\n\t"
    );
}

void init_framerate() {
    apply_fps_mode(FpsMode::Fps60);
    apply_confirm_style(ConfirmStyle::Western);

    // Real-time 30 Hz input repeat hooks
    hook::detour_call(game::addr::REPEAT_TICK_HOOK, reinterpret_cast<void*>(&stub_repeat_tick), 2);
    hook::detour_call(game::addr::REPEAT_CHECK_HOOK, reinterpret_cast<void*>(&stub_repeat_check));

    // settings.dat load, post-load pad-table re-apply, & save hooks
    hook::detour_call(game::addr::SETTINGS_LOAD_VSYNC, reinterpret_cast<void*>(&stub_load_settings));
    hook::detour_call(game::addr::SETTINGS_LOAD_END, reinterpret_cast<void*>(&stub_load_settings_end));
    hook::detour_call(game::addr::SETTINGS_SAVE_MAGIC, reinterpret_cast<void*>(&stub_save_settings), 3);

    // Settings menu FPS (row 8) & Confirm (row 9) + shifted indices (12 -> 14 items, 8..11 -> 10..13)
    hook::detour_call(game::addr::SETTINGS_DRAW_HOOK, reinterpret_cast<void*>(&stub_draw_fps_row), 1);

    hook::write_u8(0x0056B5B8, 0x0E);
    hook::write_u8(0x0056B5BE, 0x0E);
    hook::write_u8(0x0056B639, 0x0A);
    hook::write_u8(0x0056B642, 0x09);
    hook::write_u32(0x0056B64C, reinterpret_cast<uint32_t>(g_settingsSwitchTable));
    hook::write_u8(0x0056B7C5, 0x0D);
    hook::write_u8(0x0056B9D0, 0x0C);
    hook::write_u8(0x0056B9DF, 0x0A);
    hook::write_u8(0x0056BAC9, 0x0B);

    const uintptr_t btn_patches[][2] = {
        {0x0056E047, 0x0A}, {0x0056E050, 0x0A},
        {0x0056E14C, 0x0B}, {0x0056E155, 0x0B},
        {0x0056E234, 0x0C}, {0x0056E23D, 0x0C},
        {0x0056E312, 0x0D}, {0x0056E31B, 0x0D},
    };
    for (const auto& p : btn_patches) {
        hook::write_u8(p[0], static_cast<uint8_t>(p[1]));
    }

    // Shift original rows 8 & 9 (now 10 & 11) down slightly to make clean room for Confirm at y=0x1E0
    // (text Y, mouse hitbox Y, and cursor arrow Y)
    hook::write_u32(0x0056E021, 0x0200);
    hook::write_u32(0x0056E05A, 0x0200);
    hook::write_u32(0x0056E06B, 0x0200);
    hook::write_u32(0x0056E126, 0x0220);
    hook::write_u32(0x0056E15F, 0x0220);
    hook::write_u32(0x0056E170, 0x0220);
}

}  // namespace subsystems
