**English** | [日本語](README.ja.md)

# Wizardry: Labyrinth of Lost Souls — Mod & Enhancement Toolkit

Unlocks **60 / 120 / Uncapped FPS** with an in-game Settings toggle, adds native **widescreen resolution support up to 8K** (`1280×800` for Steam Deck up through `7680×4320` / `7680×4800`, across 16:9 and 16:10) with aspect-fill 2D artwork scaling and **native-DPI FreeType vector text**, an **in-game dungeon Graphics tab**, **live Borderless toggling**, a **Japanese / Western Confirm button swap**, **30 Hz menu repeat speed**, and **battle/event voice normalization** via `LoLS_mod.dll`.

All original resolutions (Fullscreen, 720p, 768p, 900p, 1080p) remain fully functional and undistorted.

| English UI | 日本語 UI |
| :---: | :---: |
| ![Wizardry LoLS Enhancement Mod Installer (English)](docs/images/installer-en.png) | ![Wizardry LoLS Enhancement Mod Installer (Japanese)](docs/images/installer-ja.png) |

---

## Features

- **In-Game FPS Setting (`60 FPS` / `30 FPS` / `120 FPS` / `Uncapped`)** — Adds a persistent **FPS** row in the in-game Settings menu alongside a real-time 30 Hz `QueryPerformanceCounter` input repeat timer so menu navigation stays at normal speed at any framerate.
- **Widescreen Up to 8K (16:9 & 16:10) & Viewport Alignment** — Adds `1280×800`, `1920×1200`, `2560×1440`, `2560×1600`, `3840×2160` (4K), `3840×2400`, `5120×2880` (5K), `5120×3200`, `7680×4320` (8K), and `7680×4800` to the resolution menu, auto-selects the device's native (or closest supported) resolution on first launch, keeps 3D viewports full-frame at `y=0`, and dynamically switches camera aspect between 16:9 and 16:10.
- **Aspect-Fill 2D Artwork, Bicubic Scaling & Vector Text** — Smoothly scales 2D backgrounds, NPC bustups, and loading screens to fill 16:10 displays without stretching, and rasterizes TrueType glyphs natively via FreeType into a `2048×2048` OpenGL atlas at the active resolution scale for crisp text at 1440p, 4K, and 8K.
- **In-Game Dungeon Graphics Tab** — Adds a localized **General / Graphics** (`一般` / `グラフィック`) tab bar to the in-game dungeon/camp settings menu (switchable via mouse click or **L / R** buttons) with live **Resolution**, **Borderless**, **V-sync**, and **FPS** controls.
- **Confirm Button Swap & Menu Alignment** — Adds a **Confirm Button** option (`Western` / `Japanese`) in Settings that updates both Sony/Xbox gamepad mappings and keeps shifted menu labels, hitboxes, and cursor arrows aligned.
- **Live Borderless Toggle & Config Persistence** — Switching Borderless takes effect immediately on the game window (and reverts cleanly on Cancel), while mod settings (`FPS` and `Confirm Button`) persist in `LoLS_mod.cfg` in the game save directory.
- **Battle & Event Voice Normalization** — Dynamically balances both quiet and overly hot combat shouts and dialogue lines via Vorbis channel RMS metering with peak headroom protection, plus a master 32-bit float soft-limiter to prevent audio mixer wrap-around clipping.

---

## In-Game Examples

| Settings (EN — `1280×800`, `60 FPS`, Japanese Confirm) | Settings (JA — `7680×4320` 8K, `60 FPS`, Japanese Confirm) |
| :---: | :---: |
| ![In-Game Settings English 1280x800](docs/images/settings-en-1280x800.jpg) | ![In-Game Settings Japanese 8K](docs/images/settings-ja-8k.jpg) |
| **Aspect-Fill 16:10 Artwork & NPC Bustup** | **Centered 16:10 HUD & Party Frames** |
| ![Aspect-Fill 16:10 NPC Scene](docs/images/ingame-aspect-fill-npc.jpg) | ![16:10 HUD and Party Portraits](docs/images/ingame-16-10-hud.jpg) |

---

## Install Instructions

No coding tools, Python setup, or manual file copying are needed. The installer automatically detects your Steam game folder and creates a safe backup (`LoLS_win32.exe.bak`) before making any changes.

> **Before you start:** Make sure **Wizardry: Labyrinth of Lost Souls** is installed in Steam and **is not currently running**.

---

### Step 1: Download the Installer

1. Open the [**Releases**](../../releases) page on GitHub (or click **Releases** in the right-hand sidebar).
2. Under **Assets** on the latest release, download the file for your system:
   - **Windows:** `WizLoLS-Installer-win64.exe`
   - **Steam Deck / Linux:** `WizLoLS-Installer-x86_64.AppImage`

---

### Step 2: Open the Installer

Pick your platform below:

#### Windows
1. Open your **Downloads** folder and double-click `WizLoLS-Installer-win64.exe`.
2. If Windows shows a **"Windows protected your PC"** (SmartScreen) popup:
   - Click **More info**, then click **Run anyway**. *(This appears for unsigned indie tools; all source code and the automated build workflow are public in this repository.)*

#### Steam Deck
1. Switch to **Desktop Mode**: press the **STEAM** button → **Power** → **Switch to Desktop**.
2. Open your **Downloads** folder in the **Dolphin** file manager (the blue folder icon in the taskbar).
3. Allow the file to run (one-time step):
   - **Right-click** `WizLoLS-Installer-x86_64.AppImage` → **Properties** → **Permissions** tab → check **Is executable** → click **OK**.
4. Double-click `WizLoLS-Installer-x86_64.AppImage` (if asked, click **Execute**).

#### Desktop Linux
1. Allow the file to run: **right-click** `WizLoLS-Installer-x86_64.AppImage` → **Properties** → **Permissions** → enable **Allow executing file as program** / **Is executable** *(or run `chmod +x WizLoLS-Installer-x86_64.AppImage` in a terminal)*.
2. Double-click `WizLoLS-Installer-x86_64.AppImage` to open it.

---

### Step 3: Install the Mod

1. **Check the game path:** When the installer opens, it automatically scans Steam and fills in the box under **1. GAME EXECUTABLE** *(you can also click **日本語** in the top-right corner to switch languages)*.
   - If the badge says **`EXECUTABLE VALID`** (or **`PATCHED & VALID`** if updating), skip to step 2.
   - If no path was detected, click **Browse...** and select `LoLS_win32.exe` inside your game folder:
     - *Easiest way to find it:* open **Steam** → right-click **Wizardry: Labyrinth of Lost Souls** → **Manage** → **Browse local files**.
     - *Typical locations:*
       - **Windows:** `C:\Program Files (x86)\Steam\steamapps\common\Wizardry Labyrinth of Lost Souls\LoLS_win32.exe`
       - **Steam Deck (microSD card):** `/run/media/deck/<SDCARD>/steamapps/common/Wizardry Labyrinth of Lost Souls/LoLS_win32.exe`
       - **Steam Deck / Linux (internal drive):** `~/.local/share/Steam/steamapps/common/Wizardry Labyrinth of Lost Souls/LoLS_win32.exe`
2. Click **Install / Update Mod**.
3. Wait a moment for the **"Operation completed successfully!"** popup (the badge will turn green and show **`PATCHED & VALID`**). You can now close the installer.

---

### Step 4: Launch the Game & Pick Your Settings

1. Launch **Wizardry: Labyrinth of Lost Souls** from Steam *(on Steam Deck, double-click **Return to Gaming Mode** on the desktop first if you prefer Gaming Mode)*.
2. Open **Settings** from the game's menu.
3. Choose your **Resolution** (for example `1280×800` on Steam Deck, or up to 8K), **FPS** (`30 FPS`, `60 FPS`, `120 FPS`, or `Uncapped`), **Borderless**, and **Confirm Button** (`Western` or `Japanese`).
4. Select **Save** inside the Settings menu so your choices stick.

---

### How to Uninstall / Revert to Original

1. Close the game if it is running.
2. Open the installer again, confirm `LoLS_win32.exe` is selected, and click **Restore Original**.
3. The installer puts your untouched original `LoLS_win32.exe.bak` back in place and removes `LoLS_mod.dll`. *(Alternatively, in Steam you can right-click the game → **Properties → Installed Files → Verify integrity of game files**.)*

<details>
<summary>Advanced: Running from source or headless CLI</summary>

- **Run from source:** `python3 -m installer` or `python3 installer_ui.py`
- **Headless install:** `./WizLoLS-Installer-x86_64.AppImage --exe "/path/to/LoLS_win32.exe"`
- **Headless restore:** `./WizLoLS-Installer-x86_64.AppImage --exe "/path/to/LoLS_win32.exe" --restore`

</details>

---

## Rebuilding C++ Mod & AppImage (Developers)

- **Rebuild `LoLS_mod.dll`** (inside the `wizdecomp-mingw` distrobox):
  ```bash
  distrobox enter wizdecomp-mingw -- cmake --build mod/build
  ```
- **Rebuild the AppImage** (Linux):
  ```bash
  ./installer/packaging/build_appimage.sh
  ```
- **Rebuild the Windows EXE** (Windows, requires `pyinstaller` + `pillow`):
  ```powershell
  python installer/packaging/build_windows.py
  ```
- **CI & Releases:** Pushing a `v*` tag triggers [`.github/workflows/release.yml`](.github/workflows/release.yml) to compile `LoLS_mod.dll`, run Linux/Windows tests, and attach both `WizLoLS-Installer-x86_64.AppImage` and `WizLoLS-Installer-win64.exe` to a GitHub Release.

---

## Project Files

| File / Folder | Description |
|---------------|-------------|
| `WizLoLS-Installer-x86_64.AppImage` | Standalone Linux GUI installer executable. |
| `installer/` | Installer subproject (`backend.py`, `cli.py`, `config.py`, `i18n.py`, `styles.py`, `ui/`, `assets/`, `packaging/`). |
| `installer_ui.py` | Thin backward-compatible root launcher delegating to `installer`. |
| `mod/` | 32-bit C++ Enhancement Mod source (`LoLS_mod.dll`). |
| `enhancer/` | Standalone PE32 binary patch modules. |
| `REVERSE_ENGINEERING_AND_CHANGES.md` | Technical log of reverse-engineering discoveries, memory addresses, and `LoLS_mod.dll` hooks. |
| `tests/` | Automated unit test suite covering PE patching, mod binary offsets, backend, and GTK UI. |

---

## Credits & License

Reverse engineered from `LoLS_win32.exe` (Steam build, App ID `948640`).  
Developed by ACQUIRE Corp. Published by XSEED Games / Marvelous USA, Inc.  
"Wizardry" is a trademark of Drecom Co., Ltd.

This repository's mod source code, installer, and tools are licensed under the [MIT License](LICENSE). Original game binaries and assets remain the property of their respective copyright holders.
