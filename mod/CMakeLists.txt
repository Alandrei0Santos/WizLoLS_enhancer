cmake_minimum_required(VERSION 3.16)
project(LoLS_mod LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

add_library(LoLS_mod SHARED
    src/dllmain.cpp
    src/subsystems/audio.cpp
    src/subsystems/dungeon_settings.cpp
    src/subsystems/framerate.cpp
    src/subsystems/renderer.cpp
    src/subsystems/resolution.cpp
)

target_include_directories(LoLS_mod PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}/include
)

target_compile_options(LoLS_mod PRIVATE
    -Wall -Wextra -O2 -fno-exceptions -fno-rtti
)

target_link_libraries(LoLS_mod PRIVATE
    opengl32
    winmm
    -static-libgcc
    -static-libstdc++
)

set_target_properties(LoLS_mod PROPERTIES
    PREFIX ""
    OUTPUT_NAME "LoLS_mod"
    SUFFIX ".dll"
)
