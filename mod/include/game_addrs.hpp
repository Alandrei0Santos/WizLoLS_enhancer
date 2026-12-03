#pragma once

#include <cstdint>

namespace game {

// ---------------------------------------------------------------------------
// Global State (LoLS_win32.exe, ImageBase = 0x400000)
// ---------------------------------------------------------------------------

inline double& g_fpsInterval      = *reinterpret_cast<double*>(0x005FAFD8);
inline double& g_baseHeight       = *reinterpret_cast<double*>(0x005FAC90);
inline double& g_baseWidth        = *reinterpret_cast<double*>(0x005FAC98);
inline double& g_cameraAspect     = *reinterpret_cast<double*>(0x005FAEF0);

inline uint32_t& g_curWidth       = *reinterpret_cast<uint32_t*>(0x05C8CCBC);
inline uint32_t& g_curHeight      = *reinterpret_cast<uint32_t*>(0x05C8C8B4);
inline int32_t&  g_yOffset        = *reinterpret_cast<int32_t*>(0x05C8CCB8);
inline float&    g_viewScale      = *reinterpret_cast<float*>(0x05C8CCC0);
inline uint8_t&  g_fullscreen     = *reinterpret_cast<uint8_t*>(0x05C9D4A3);
inline uint8_t&  g_borderless     = *reinterpret_cast<uint8_t*>(0x00608671);
inline uint8_t&  g_vsync          = *reinterpret_cast<uint8_t*>(0x00608670);
inline void*&    g_sdlWindow      = *reinterpret_cast<void**>(0x05C952C0);
inline void*&    g_fontHandle     = *reinterpret_cast<void**>(0x05C95728);
inline const uint32_t*& g_langPtr = *reinterpret_cast<const uint32_t**>(0x05C9572C);

inline uint32_t& g_settingsSelRow     = *reinterpret_cast<uint32_t*>(0x05C9D3FC);
inline uint32_t& g_settingsWidgetCnt  = *reinterpret_cast<uint32_t*>(0x05C9D61C);

struct SettingsWidget {
    uint32_t id;
    int32_t  x;
    int32_t  y;
    int32_t  w;
    int32_t  h;
};

inline SettingsWidget* const g_settingsWidgets = reinterpret_cast<SettingsWidget*>(0x05C8C8B8);

inline int64_t&  g_qpcFreq        = *reinterpret_cast<int64_t*>(0x0070AC28);

// ---------------------------------------------------------------------------
// Engine Function & IAT Addresses
// ---------------------------------------------------------------------------

namespace addr {
    constexpr uintptr_t TEXT_START          = 0x00401000;
    constexpr uintptr_t TEXT_SIZE           = 0x001C2000;
    constexpr uintptr_t RDATA_START         = 0x005C3000;
    constexpr uintptr_t RDATA_SIZE          = 0x00045000;

    constexpr uintptr_t ORIG_RES_TABLE      = 0x00609AA0;
    constexpr uintptr_t ORIG_RES_TABLE_H    = 0x00609AA4;

    constexpr uintptr_t FRAME_LIMITER_JNP   = 0x004D61FC;
    constexpr uintptr_t APPLY_RESOLUTION    = 0x0059CEC0;
    constexpr uintptr_t APPLY_RES_HOOK      = 0x0059CED0;
    constexpr uintptr_t APPLY_RES_END_HOOK  = 0x0059CFC6;
    constexpr uintptr_t SET_RES_HOOK        = 0x0059D014;
    constexpr uintptr_t STORE_Y_OFF_HOOK    = 0x0059D082;
    constexpr uintptr_t VIEWPORT_Y_HOOK     = 0x004D62B5;
    constexpr uintptr_t KICKSTART_HOOK      = 0x0059C753;
    constexpr uintptr_t SETTINGS_INIT_HOOK  = 0x0056AA94;
    constexpr uintptr_t SETTINGS_RES0_WRITE = 0x0056AB02;
    constexpr uintptr_t SETTINGS_BORDERLESS_TOGGLE = 0x0056B6E1;
    constexpr uintptr_t SETTINGS_EXIT_HOOK  = 0x0056BCBB;
    constexpr uintptr_t SETTINGS_STAGING_BORDERLESS = 0x012A1CFF;

    constexpr uintptr_t DRAW_SPRITE_RECT    = 0x0055F580;
    constexpr uintptr_t DRAW_NPC_BUSTUP_CALL = 0x0054B0E8;
    constexpr uintptr_t DRAW_LOADING_BG     = 0x00524BF0;
    constexpr uintptr_t CMD_WRITE_PTR       = 0x05B033B8;
    constexpr uintptr_t CMD_1293_DRAW_JMP   = 0x00560581;
    constexpr uintptr_t CMD_1293_DRAW_RESUME = 0x005601D6;

    constexpr uintptr_t IAT_GL_DRAW_ARRAYS  = 0x005C32DC;
    constexpr uintptr_t IAT_GL_COLOR_PTR    = 0x005C32E0;
    constexpr uintptr_t IAT_WGL_GET_PROC    = 0x005C3354;
    constexpr uintptr_t DRAW_TEXT           = 0x004E5700;
    constexpr uintptr_t MEASURE_TEXT_WIDTH  = 0x004E6370;
    constexpr uintptr_t DRAW_ARROWS         = 0x0056BCF0;
    constexpr uintptr_t PLAY_MENU_SFX       = 0x0054DAA0;
    constexpr uintptr_t APPLY_VSYNC         = 0x0059CFD0;

    constexpr uintptr_t REPEAT_TICK_HOOK    = 0x00567A74;
    constexpr uintptr_t REPEAT_CHECK_HOOK   = 0x00567A99;
    constexpr uintptr_t P1_INPUT_STRUCT     = 0x05C8861C;
    constexpr uintptr_t P1_INPUT_FAST       = 0x05C88620;
    constexpr uintptr_t P1_INPUT_EDGE       = 0x05C88624;
    constexpr uintptr_t P1_INPUT_REPEAT     = 0x05C88628;
    constexpr uintptr_t PAD_BTN_TABLE       = 0x00608570;
    constexpr uintptr_t SAVE_DIR            = 0x05C8A3B8;

    constexpr uintptr_t DUNGEON_SETTINGS_UPDATE_CALL = 0x0058FA60;
    constexpr uintptr_t DUNGEON_SETTINGS_ORIG_UPDATE = 0x0056EDA0;
    constexpr uintptr_t DUNGEON_SETTINGS_DRAW_HOOK   = 0x0056F48B;
    constexpr uintptr_t DUNGEON_TAB_LR_LIMIT         = 0x0056F1F7;
    constexpr uintptr_t DUNGEON_ACTIVE_TAB           = 0x05D97CDC;
    constexpr uintptr_t DUNGEON_SEL_ROW              = 0x05C9D410;
    constexpr uintptr_t DRAW_PACKED_TEXT             = 0x0055DF50;
    constexpr uintptr_t DRAW_RECT_BAR                = 0x004E2340;
    constexpr uintptr_t POLL_MENU_WIDGETS            = 0x0059D0C0;
    constexpr uintptr_t SAVE_SETTINGS_DAT            = 0x0059CAE0;
    constexpr uintptr_t IAT_SDL_GL_SET_SWAP_INTERVAL = 0x005C33AC;

    constexpr uintptr_t SETTINGS_LOAD_VSYNC = 0x0059C9FB;
    constexpr uintptr_t SETTINGS_LOAD_END   = 0x0059CAC8;
    constexpr uintptr_t SECURITY_CHECK_COOKIE = 0x005A919E;
    constexpr uintptr_t SETTINGS_SAVE_MAGIC = 0x0059CB9C;
    constexpr uintptr_t SETTINGS_DRAW_HOOK  = 0x0056EA9E;
    constexpr uintptr_t SETTINGS_SW_EXIT    = 0x0056B7B1;

    constexpr uintptr_t VORBIS_OPEN_MEM     = 0x0059A260;
    constexpr uintptr_t VORBIS_DECODE_SAMPLES = 0x0059A370;
    constexpr uintptr_t VORBIS_CLOSE        = 0x00599240;
    constexpr uintptr_t AUDIO_ALLOC_CHAN    = 0x0059A9C0;
    constexpr uintptr_t AUDIO_VOICE_BUS     = 0x05C8C0A8;
    constexpr uintptr_t AUDIO_MIX_DECODE_CALL = 0x0059A676;
    constexpr uintptr_t AUDIO_FREE_CHAN_HOOK  = 0x0059A7D3;
    constexpr uintptr_t AUDIO_BUS_ACCUM_HOOK  = 0x0059A835;
    constexpr uintptr_t AUDIO_SDL_CALLBACK    = 0x0059A880;
    constexpr uintptr_t AUDIO_MOVIE_ACCUM_HOOK = 0x0059A92A;
    constexpr uintptr_t AUDIO_SDL_CB_PTR_IMM  = 0x0059AFB7;
    constexpr uintptr_t VOICE_OPEN_CHAN_CALL_1 = 0x0059AC7B;
    constexpr uintptr_t VOICE_OPEN_CHAN_CALL_2 = 0x0059AD92;
    constexpr uintptr_t IAT_CRT_FREE        = 0x005C3220;

    constexpr uintptr_t IAT_SDL_GET_BOUNDS  = 0x005C3374;
    constexpr uintptr_t IAT_SDL_WIN_DISPIDX = 0x005C33A4;
}  // namespace addr

struct SDL_Rect {
    int32_t x, y, w, h;
};

struct RectI32 {
    int32_t x0, y0, x1, y1;
};

struct ResolutionEntry {
    uint32_t width;
    uint32_t height;
    uint32_t reserved0;
    uint32_t reserved1;
};

}  // namespace game
