#include "game_addrs.hpp"
#include "hook.hpp"
#include "subsystems.hpp"

#include <windows.h>

extern "C" __declspec(dllexport) void mod_init() {}

BOOL APIENTRY DllMain(HMODULE hModule, DWORD reason, LPVOID) {
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(hModule);

        // Allow runtime hooks & dynamic constant updates in .text and .rdata
        hook::make_rwx(game::addr::TEXT_START, game::addr::TEXT_SIZE);
        hook::make_rwx(game::addr::RDATA_START, game::addr::RDATA_SIZE);

        subsystems::init_resolution();
        subsystems::init_framerate();
        subsystems::init_renderer();
        subsystems::init_audio();
        subsystems::init_dungeon_settings();
    }
    return TRUE;
}
