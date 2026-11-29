# WizLoLS Enhancer Project Conventions

- **SteamOS Host:** Root filesystem is read-only (`steamos-readonly`); never suggest `sudo pacman` on the host—use `~/.local/bin` for user-space CLI binaries or `distrobox` for build tools.
- **GitHub Actions CMake:** When running `cmake -S mod -B mod/build`, pass an absolute `-DCMAKE_TOOLCHAIN_FILE="${{ github.workspace }}/mod/toolchain-mingw32.cmake"` path.
- **Cross-Platform Tests:** Guard Linux AppImage execution tests with `sys.platform.startswith("linux")` and use `tempfile.TemporaryDirectory()` instead of reading an open `NamedTemporaryFile` handle on Windows.
