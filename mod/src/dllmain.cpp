#include "game_addrs.hpp"
#include "hook.hpp"

#include <windows.h>

namespace subsystems {
void init_audio();
void init_framerate();
void init_resolution();
void init_renderer();
}  // namespace subsystems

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
    }
    return TRUE;
}
