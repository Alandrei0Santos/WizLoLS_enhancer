#pragma once

#include "game_addrs.hpp"

#include <cstddef>
#include <cstdint>

namespace subsystems {

enum class FpsMode : uint32_t {
    Fps60    = 0,
    Fps30    = 1,
    Fps120   = 2,
    Uncapped = 3,
};

// resolution.cpp shared helpers
const game::ResolutionEntry* get_resolutions();
size_t get_resolution_count();
size_t get_current_resolution_index();
void apply_resolution_entry(size_t idx);
void apply_borderless_state(bool borderless);

// framerate.cpp shared helpers
bool is_japanese_lang();
FpsMode get_fps_mode();
void apply_fps_mode(FpsMode mode);
void save_mod_config();
const char* get_fps_label(FpsMode mode, bool jp);

// Subsystem entry points
void init_resolution();
void init_framerate();
void init_renderer();
void init_audio();
void init_dungeon_settings();

}  // namespace subsystems
