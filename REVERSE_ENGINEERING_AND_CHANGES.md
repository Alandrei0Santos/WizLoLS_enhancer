# Wizardry: Labyrinth of Lost Souls — Reverse Engineering & Patch Log

This document provides a comprehensive technical record of all discoveries, disassembly analyses, archive formats, memory offsets, and binary modifications developed for **Wizardry: Labyrinth of Lost Souls** (`LoLS_win32.exe` and `labyrinth.dat`) on PC and Steam Deck.

---

## 1. Executive Summary of Discoveries

| Feature | Original Implementation | Root Cause / Mechanism | Patched Solution |
| :--- | :--- | :--- | :--- |
| **Framerate Cap** | Locked at 30 FPS | Spin-wait loop comparing `QueryPerformanceCounter` delta against `1.0 / 30.0` at `0x4d61f1`. Simulation tick already designed for 60 Hz (`1.0 / 60.0` at `0x4d621f`). | Changed double constant at file offset `0x1FA3D8` from `0.03333333333333333` to `0.016666666666666666` (60 FPS), or NOP `jnp` at `0x0D55FC` for uncapped. |
| **Archive Encryption (`labyrinth.dat`)** | 729 MB proprietary `.dat` archive holding all 2,436 assets | FNV-1a 32-bit hash lookup table at end of file (TOC count XORed with `0x640EDC05`). Data encrypted with rolling 32-bit XOR cipher seeded by `hash ^ 0x215A4957` ("WIZ!"). | Implemented standalone Python unpacker (`extract_dat.py`) extracting native Ogg Vorbis, TGA (32-bit RGBA), DDS, and 3D `.box` models. |
| **Resolution Dropdown** | Hardcoded to 4 options: 720p, 768p, 900p, 1080p | Table at `0x609AA0` (file offset `0x208CB0`) checked by options menu loop ending at `-1` sentinel. | Relocated table to `.data` zero cave (`0x6B6700`), repointed all 14 pointer references, and injected `1280x800` & `1920x1200` without removing any original options. |
| **Aspect Ratio Scaling** | Hardcoded 16:9 base (`1280×720`) | Aspect ratio calculated at `0x59D000` as `min(W / 1280.0, H / 720.0)`. Global base height constant at `0x5FAC90` and 3D camera aspect at `0x5FAEF0`. | Injected dynamic assembly code cave at `0x5C2FA0` hooked at `0x59D014`. Dynamically reads selected height: 16:9 resolutions get 720p/1.7647; 16:10 resolutions get 800p/1.6. |
| **Settings Storage** | `SaveData/<SteamID3>/settings.dat` | 328-byte binary file storing Width (offset `0x0C`), Height (offset `0x10`), Fullscreen (offset `0x09`), Borderless (offset `0x0A`). | `LoLS_mod.dll` preserves native 16:10 resolution, applies Borderless live via `SDL_SetWindowBordered`, and persists mod options in `LoLS_mod.cfg` (`'WLMC'`). |
| **Runtime Enhancement Mod (`LoLS_mod.dll`)** | Original PE import table with ASLR enabled (`LoLS_win32.exe`) | Fixed 32-bit x86 virtual addresses cannot be hooked cleanly with ASLR enabled, and static caves limit higher-level C++ features. | Cleared `IMAGE_DLLCHARACTERISTICS_DYNAMIC_BASE`, added `.mod` section at RVA `0x05A48000` importing `mod_init`, and split hooks across C++ subsystems (`resolution`, `framerate`, `renderer`, `audio`). |
| **2D Aspect-Fill & Bustup Scaling** | Stretch/letterbox quad drawing (`0x55F580`, `0x524BF0`, `0x54B0E8`, `0x560581`) | 2D backgrounds, loading screens, and portraits assume 16:9 UV/quad geometry on 16:10 panels. | Hooked sprite/loading/bustup draw calls and command `0x1293` quad submission with aspect-fill scaling and an optional bicubic GLSL pass (`sharpness = 0.24`). |
| **Confirm Button & Menu Layout** | Fixed 12-row Settings menu & fixed gamepad button table (`0x608570`) | Adding FPS & Confirm Button rows (14 total) shifts Customize Keyboard & Controller downward. | Injected FPS (row 8) & Confirm Button (row 9), updated `PAD_BTN_TABLE` (`0x608570`), and moved shifted labels/hitboxes/cursor arrows to `y=0x200` and `y=0x220`. |
| **Voice Audio Normalization** | Raw Vorbis decode mixed directly into voice bus (`0x05C8C0A8`) | Quiet combat shouts and event dialogue sit well below music/SFX volume. | Metered decoded voice PCM per channel (`0x0059AC7B`, `0x0059AD92`, `0x0059A676`) toward RMS targets (`0.30` combat, `0.20` event, max `8x` gain) with soft limiting (`knee = 0.80`). |

---

## 2. Framerate Limiter Analysis & Patch

### 2.1 Disassembly Analysis
The main rendering loop calls `SDL_GL_SwapWindow` at address `0x4D61BA`:

```asm
004d61b3: mov    eax, ds:0x5c952c0        ; SDL_Window pointer
004d61b8: push   esi
004d61b9: push   eax
004d61ba: call   DWORD PTR ds:0x5c3378    ; SDL_GL_SwapWindow
004d61c0: mov    esi, DWORD PTR ds:0x5c3010 ; QueryPerformanceCounter
...
004d61d0: push   0x70ac20                 ; &current_qpc
004d61d5: call   esi                      ; QueryPerformanceCounter(&current_qpc)
004d61d7: fild   QWORD PTR ds:0x70ac20
004d61dd: fild   QWORD PTR ds:0x70ac28    ; QueryPerformanceFrequency
004d61e3: fdivp  st(1), st                ; current_time_seconds
004d61e5: fsub   QWORD PTR ds:0x5c95240   ; start_time
004d61eb: fsub   QWORD PTR ds:0x5c952d8   ; last_frame_time
004d61f1: fcomp  QWORD PTR ds:0x5fafd8    ; compare with 0.03333333333333333 (1/30s)
004d61f7: fnstsw ax
004d61f9: test   ah, 0x5
004d61fc: jnp    0x4d61d0                 ; SPIN-WAIT if elapsed < 1/30 sec
```

Directly following the wait loop, the simulation tick step delta is calculated:

```asm
004d621f: fdiv   QWORD PTR ds:0x5fafd0    ; divides elapsed by 0.016666666666666666 (1/60s)
004d6225: fld    QWORD PTR ds:0x5fafc8    ; 5.0 (clamp limit)
004d622b: fcom   st(1)
...
004d623a: call   0x5ba0e0                 ; float-to-int conversion
004d623f: add    eax, DWORD PTR ds:0x5c952cc ; frame tick counter
004d6245: mov    ecx, DWORD PTR [ebp+0x8]
004d6248: and    eax, 0xffff
004d624d: mov    ds:0x5c952cc, eax
004d6252: mov    DWORD PTR [ecx], eax     ; outputs delta ticks to engine
```

### 2.2 Finding & Mechanics
* At `30 FPS`, elapsed time per frame is `~0.03333s`. Dividing by `0.016666s` yields `2 ticks` per render frame.
* At `60 FPS`, elapsed time per frame is `~0.01666s`. Dividing by `0.016666s` yields `1 tick` per render frame.
* **Conclusion:** The engine's physics, dungeon turn movement, and combat logic run on an internal 60 Hz tick accumulator. Changing the wait limit from 30 FPS to 60 FPS does **not** double game speed.

### 2.3 Exact Hex Modifications
* **Target Address:** VA `0x5FAFD8`, File Offset `0x1FA3D8` in `LoLS_win32.exe`.
* **Original Double (30 FPS):** `11 11 11 11 11 11 A1 3F` (`0.03333333333333333`)
* **Patched Double (60 FPS):** `11 11 11 11 11 11 91 3F` (`0.016666666666666666`)
* **Single Byte Change:** File offset `0x1FA3DE`: `0xA1` → `0x91`.
* **Optional Uncapped Mode:** File offset `0x0D55FC` (VA `0x4D61FC`): change `7B D2` (`jnp 0x4d61d0`) to `90 90` (`nop; nop`).

---

## 3. Proprietary Archive Format (`labyrinth.dat`)

The game stores all 2,436 assets inside a single 729 MB archive (`labyrinth.dat`).

### 3.1 Table of Contents Structure
1. Seek to `SEEK_END - 4`. Read 4 bytes as unsigned 32-bit int: `raw_count`.
2. Compute actual entry count:
   `file_count = raw_count ^ 0x640EDC05`
3. Table size is `file_count * 12` bytes.
4. Seek to `SEEK_END - 4 - table_size`. Read entries:
   * Each entry is 12 bytes: `(enc_hash, enc_offset, enc_size)`.
   * `hash = enc_hash`
   * `file_offset = enc_offset ^ ((hash * 3) & 0xFFFFFFFF)`
   * `file_size = enc_size ^ ((hash * 7) & 0xFFFFFFFF)`

### 3.2 Filename Hashing Algorithm
Filenames are hashed using 32-bit **FNV-1a** over lowercase strings with `/` normalized separators:
```python
def fnv1a_hash(path: str) -> int:
    h = 0x811C9DC5  # FNV offset basis
    for b in path.replace("\\", "/").lower().encode("ascii"):
        h ^= b
        h = (h * 0x01000193) & 0xFFFFFFFF  # FNV prime
    return h
```

### 3.3 File Payload Decryption Algorithm
Each file payload is encrypted with a rolling 32-bit XOR stream cipher:
```python
def decrypt_file(data: bytearray, hash_val: int) -> bytes:
    key = (hash_val ^ 0x215A4957) & 0xFFFFFFFF  # 0x215A4957 = ASCII "!ZAW" -> "WIZ!"
    num_words = len(data) // 4
    for i in range(num_words):
        w = struct.unpack_from("<I", data, i * 4)[0]
        struct.pack_into("<I", data, i * 4, w ^ key)
        key = (key * 7) & 0xFFFFFFFF  # Multiplier: 7
    return bytes(data)
```

---

## 4. Resolution Menu & Aspect Ratio Engine

### 4.1 Root Cause of Initial 16:10 Glitch
In early testing, setting base vertical resolution directly to `800.0` at `0x5FAC90` created unintended side effects:
1. When any 16:9 resolution (1080p, 720p) was selected, the game divided height by `800.0`:
   `scale = min(1280 / 1280, 720 / 800) = 0.9`
   This downscaled the entire game to 90% (`1152×720`), creating a 64px black bar on the left, an 80px bar on the bottom, and blurry non-integer font rendering.
2. In-game menu lacked `1280x800` in its hardcoded dropdown table (`0x208CB0`), forcing it to clamp to `1280x720`.

### 4.2 Relocating and Expanding the Resolution Table
The game accesses the resolution table via pointer `0x609AA0` (first dword is desktop auto-detect; entries follow every 16 bytes).
* **New Table Location:** Placed in zero padding within `.data` section at VA `0x6B6700` (File Offset `0x2B5900`).
* **Table Entries (16 bytes each):**
  1. `(0, 0)` — Auto / Desktop
  2. `(1280, 720)` — 720p (Original 16:9)
  3. `(1280, 800)` — **800p (NEW Steam Deck 16:10)**
  4. `(1366, 768)` — 768p (Original 16:9)
  5. `(1600, 900)` — 900p (Original 16:9)
  6. `(1920, 1080)` — 1080p (Original 16:9)
  7. `(1920, 1200)` — **1200p (NEW 16:10)**
  8. `(-1, -1)` — Sentinel end of table
* **Repointing Engine References:** Repointed all 10 references to `0x609AA0` to `0x6B6700` and all 4 references to `0x609AA4` to `0x6B6704`:
  * `0x56AAB4`, `0x56AABF`, `0x56AAD9`, `0x56AAE0`, `0x56AAEF`, `0x56AB04`, `0x56AB7E`, `0x56B69E`, `0x56B995`, `0x56E432`
  * `0x56AACB`, `0x56AB0A`, `0x56BC54`, `0x56E43C`

### 4.3 Dynamic Aspect Ratio Code Cave
To ensure 16:9 and 16:10 resolutions automatically render with their exact matching base scaling and 3D camera geometry without manual switching or hardcoding:

* **Hook Location:** VA `0x59D014` (File Offset `0x19C414`).
  * Replaced `mov ds:0x5c8c8b4, ecx` (6 bytes: `89 0D B4 C8 C8 05`) with `call 0x5C2FA0; nop` (`E8 87 5F 02 00 90`).
* **Code Cave Location:** VA `0x5C2FA0` (File Offset `0x1C23A0`) in `.text` padding.
* **Code Cave Assembly:**
```asm
005c2fa0: mov    DWORD PTR ds:0x5c8c8b4, ecx    ; execute original height store
005c2fa6: mov    DWORD PTR ds:0x5fac90, 0x0     ; zero lower dword of base height
005c2fb0: mov    edx, 0x40868000                ; default: 720.0 upper dword
005c2fb5: mov    eax, 0x93333333                ; default: 1.7647 lower dword
005c2fba: mov    esi, 0x3ffc3c3c                ; default: 1.7647 upper dword
005c2fbf: cmp    ecx, 800                       ; check if height is 800 (16:10)
005c2fc5: je     0x5c2fd9
005c2fc7: cmp    ecx, 1200                      ; check if height is 1200 (16:10)
005c2fcd: je     0x5c2fd9
005c2fcf: cmp    ecx, 1600                      ; check if height is 1600 (16:10)
005c2fd5: jne    0x5c2fe6                       ; if not 16:10, proceed with 16:9 defaults
005c2fd7: mov    edx, 0x40890000                ; 16:10: 800.0 upper dword
005c2fdc: mov    eax, 0x9999999a                ; 16:10: 1.6 lower dword
005c2fe1: mov    esi, 0x3ff99999                ; 16:10: 1.6 upper dword
005c2fe6: mov    DWORD PTR ds:0x5fac94, edx     ; store base vertical height
005c2fec: mov    ds:0x5faef0, eax               ; store 3D camera aspect ratio lower
005c2ff1: mov    DWORD PTR ds:0x5faef4, esi     ; store 3D camera aspect ratio upper
005c2ff7: ret
```

---

## 5. `LoLS_mod.dll` Architecture & PE Import Injection

To move beyond small static code caves while keeping the original Steam executable intact as `LoLS_win32.exe.bak`, `installer/backend.py` injects a 32-bit C++ DLL (`mod/build/LoLS_mod.dll`) loaded at process startup:

* **ASLR Disabled:** Clears `IMAGE_DLLCHARACTERISTICS_DYNAMIC_BASE` in the PE Optional Header so fixed `LoLS_win32.exe` (`0x400000` image base) virtual addresses remain invariant.
* **PE Import Table Extension (`.mod` section):** Appends a writable/initialized `.mod` section at RVA `0x05A48000` (`0x1000` bytes, `0xC0000040`), copies the original import descriptors, appends an entry importing `mod_init` from `LoLS_mod.dll`, and repoints the PE Import Directory.
* **Startup Initialization (`mod/src/dllmain.cpp`):** `DllMain` (`DLL_PROCESS_ATTACH`) unprotects `.text` (`0x00401000`, size `0x001C2000`) and `.rdata` (`0x005C3000`, size `0x00045000`) via `hook::make_rwx`, then initializes all four subsystems: `init_resolution()`, `init_framerate()`, `init_renderer()`, and `init_audio()`.

---

## 6. Settings Menu, Input Repeat, Confirm Swap & Cursor Alignment

Implemented in `mod/src/subsystems/framerate.cpp`:

* **Real-Time 30 Hz Input Repeat:** Detours `0x00567A74` and `0x00567A99` (`REPEAT_TICK_HOOK` / `REPEAT_CHECK_HOOK`) so held menu/cursor navigation ticks against `QueryPerformanceCounter` at 30 Hz regardless of render framerate (`30` / `60` / `120` / `Uncapped`).
* **In-Game FPS & Confirm Button Rows:**
  * Hooks `0x0056EA9E` (`SETTINGS_DRAW_HOOK`) to draw **FPS** at row 8 and **Confirm Button** (`Western` / `Japanese`) at row 9, expanding the Settings item count (`12 -> 14`, bytes at `0x0056B5B8`, `0x0056B5BE`, etc.) and remapping `g_settingsSwitchTable` at `0x0056B64C`.
  * **Confirm Button Mapping (`PAD_BTN_TABLE` at `0x00608570`):** Updates both DualShock/PS and Xbox/Steam Deck profiles in `0x00608570` (`+16` and `+80`) and re-applies the active Confirm style after `settings.dat` loads (`0x0059CAC8`).
  * **Shifted Row Layout & Cursor Arrows:** Moves the displaced Customize Keyboard and Customize Controller rows (now indices `10..11`) downward to `y=0x0200` and `y=0x0220` across text drawing (`0x0056E021`, `0x0056E126`), mouse hitboxes (`0x0056E05A`, `0x0056E15F`), and cursor selection arrows (`0x0056E06B`, `0x0056E170`).
* **Config Persistence (`LoLS_mod.cfg`):** Hooks `settings.dat` load (`0x0059C9FB`) and save (`0x0059CB9C`) to persist `LoLS_mod.cfg` (magic `'WLMC'`, `0x434D4C57`) in the game save directory (`0x05C8A3B8`).

---

## 7. C++ Resolution, Live Borderless & Native Kickstart

Implemented in `mod/src/subsystems/resolution.cpp`:

* **Extended Resolution & 16:10 Viewport (720p through 8K):** Replaces `0x00609AA0`/`0x00609AA4` references across `.text` with `g_resolutions` (`1280x720`, `1280x800`, `1366x768`, `1600x900`, `1920x1080`, `1920x1200`, `2560x1440`, `2560x1600`, `3840x2160`, `3840x2400`, `5120x2880`, `5120x3200`, `7680x4320`, `7680x4800`), hooks `0x0059D014` (`SET_RES_HOOK`) with exact `w * 10 == h * 16` / height-based 16:10 detection, `0x0059D082` (`STORE_Y_OFF_HOOK`) for centered 2D HUD vertical offsets, and `0x004D62B5` (`VIEWPORT_Y_HOOK`) to keep the 3D viewport anchored at `y=0`.
* **Validation, Kickstart & Settings Init:** Hooks `0x0059CED0` (`APPLY_RES_HOOK`) and `0x0059C753` (`KICKSTART_HOOK`) to validate/auto-select native resolution cleanly, and patches `0x0056AA94` / `0x0056AB02` so Fullscreen Entry 0 is preserved instead of overwritten.
* **Immediate Live Borderless Toggle:** Resolves `SDL_SetWindowBordered` dynamically from SDL2 and hooks Settings toggle (`0x0056B6E1`), Settings Save/Cancel exit (`0x0056BCBB`), and `apply_resolution` end (`0x0059CFC6`) so changing Borderless in windowed mode updates the OS window border immediately and reverts cleanly on Cancel.

---

## 8. Aspect-Fill 2D Artwork & Bicubic Scaling

Implemented in `mod/src/subsystems/renderer.cpp`:

* **Sprite, Bustup & Loading Hooks:** Creates trampolines and detours `DRAW_SPRITE_RECT` (`0x0055F580`), `DRAW_NPC_BUSTUP_CALL` (`0x0054B0E8`), `DRAW_LOADING_BG` (`0x00524BF0`), and command `0x1293` quad submission (`0x00560581` returning to `0x005601D6`).
* **Shader Upscaling:** Renders aspect-filled 16:10 2D quads through an OpenGL GLSL bicubic sampler pass with sharpening (`uSharp = 0.24f`) when shader extensions are available.

---

## 9. Battle & Event Voice Loudness Normalizer

Implemented in `mod/src/subsystems/audio.cpp`:

* **Per-Channel Tracking:** Hooks voice channel open sites (`0x0059AC7B` for combat/character lines, `0x0059AD92` for event/NPC dialogue), Vorbis decode/mix (`0x0059A676`), and channel cleanup (`0x0059A7D3`, freeing up to 32 tracked slots under a `CRITICAL_SECTION`).
* **Bidirectional Peak-Safe RMS Normalization:** Normalizes both quiet and overly hot voice channels toward a balanced target RMS (`0.16`, silence gate `0.008`, gain range `0.25x..6.0x`), strictly capped by peak headroom (`0.85 / peak`, ~`-1.4 dBFS`) with a safety limiter above `0.92` (`0.06` headroom, asymptote `0.98`).
* **Anti-Overflow Master Float Mixer:** Replaces the game's unclamped 16-bit PCM wrap-around additions (`add %ax, (%edi)` at `0x0059A842`/`0x0059A93B`) inside the SDL audio callback (`0x0059A880`, hooked via `0x0059AFB7`, `0x0059A835`, and `0x0059A92A`) with a 32-bit float accumulation buffer and master soft-limiter (`0.85 * 32767` knee, clamped to `[-32768, 32767]`), preventing integer wrap-around crackling when BGM, wall-hit SFX, and overlapping voices sum past `32767`.

---

## 10. Verification Checklist

1. **Clean Baseline Preserved:** Selecting `1080p`, `900p`, `768p`, or `720p` automatically invokes 16:9 base geometry (`720p`) with no unintended cropping.
2. **Steam Deck 16:10 Support:** Selecting `1280x800` automatically invokes 16:10 base geometry (`800p`) and `1.6` 3D perspective, with aspect-fill 2D backgrounds/portraits and centered HUD overlays.
3. **Settings UI, Confirm Button & Live Borderless:** In-game **FPS** and **Confirm Button** options persist in `LoLS_mod.cfg`, Customize Keyboard/Controller cursor arrows align with rows `10..11`, and toggling **Borderless** updates the window immediately.
4. **Audio & Automated Suite:** Voice channels normalize cleanly during combat and events, and `python3 -m unittest discover -s tests -v` passes all 21 automated tests.
