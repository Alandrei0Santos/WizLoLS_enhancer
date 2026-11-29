#include "game_addrs.hpp"
#include "hook.hpp"

#include <windows.h>
#include <cmath>
#include <cstdlib>
#include <cstring>

namespace subsystems {

namespace {

using DrawSpriteRectFn = void(__cdecl*)(
    int32_t mode,
    uint32_t color,
    const game::RectI32* dest,
    const game::RectI32* src,
    void* tex_obj,
    uint32_t z);

using DrawLoadingBgFn = void(__cdecl*)(void* tex_pair);
using GlColorPtrFn    = void(WINAPI*)(int32_t size, uint32_t type, int32_t stride, const void* ptr);
using GlDrawArraysFn  = void(WINAPI*)(uint32_t mode, int32_t first, int32_t count);
using WglGetProcFn    = void*(WINAPI*)(const char* name);

using GlCreateShaderFn   = uint32_t(WINAPI*)(uint32_t type);
using GlShaderSourceFn   = void(WINAPI*)(uint32_t shader, int32_t count, const char** str, const int32_t* len);
using GlCompileShaderFn  = void(WINAPI*)(uint32_t shader);
using GlGetShaderIvFn    = void(WINAPI*)(uint32_t shader, uint32_t pname, int32_t* params);
using GlCreateProgramFn  = uint32_t(WINAPI*)();
using GlAttachShaderFn   = void(WINAPI*)(uint32_t prog, uint32_t shader);
using GlLinkProgramFn    = void(WINAPI*)(uint32_t prog);
using GlGetProgramIvFn   = void(WINAPI*)(uint32_t prog, uint32_t pname, int32_t* params);
using GlDeleteShaderFn   = void(WINAPI*)(uint32_t shader);
using GlUseProgramFn     = void(WINAPI*)(uint32_t prog);
using GlGetUniformLocFn  = int32_t(WINAPI*)(uint32_t prog, const char* name);
using GlUniform1iFn      = void(WINAPI*)(int32_t loc, int32_t v0);
using GlUniform1fFn      = void(WINAPI*)(int32_t loc, float v0);
using GlUniform2fFn      = void(WINAPI*)(int32_t loc, float v0, float v1);

DrawSpriteRectFn g_origDrawSpriteRect = nullptr;
DrawLoadingBgFn  g_origDrawLoadingBg  = nullptr;

struct BicubicScalerGL {
    bool initialized = false;
    bool ready       = false;
    uint32_t program = 0;
    int32_t uTexLoc  = -1;
    int32_t uSizeLoc = -1;
    int32_t uSharpLoc = -1;
    GlUseProgramFn useProgram = nullptr;
    GlUniform1iFn  uniform1i  = nullptr;
    GlUniform1fFn  uniform1f  = nullptr;
    GlUniform2fFn  uniform2f  = nullptr;
};

static BicubicScalerGL g_bicubic{};

static const char* kBicubicVertSrc =
    "#version 120\n"
    "void main() {\n"
    "    gl_TexCoord[0] = gl_MultiTexCoord0;\n"
    "    gl_FrontColor  = gl_Color;\n"
    "    gl_Position    = ftransform();\n"
    "}\n";

static const char* kBicubicFragSrc =
    "#version 120\n"
    "uniform sampler2D uTex;\n"
    "uniform vec2 uTexSize;\n"
    "uniform float uSharp;\n"
    "vec4 catmull(float t) {\n"
    "    float t2 = t * t;\n"
    "    float t3 = t2 * t;\n"
    "    return vec4(\n"
    "        -0.5 * t + t2 - 0.5 * t3,\n"
    "         1.0 - 2.5 * t2 + 1.5 * t3,\n"
    "         0.5 * t + 2.0 * t2 - 1.5 * t3,\n"
    "        -0.5 * t2 + 0.5 * t3\n"
    "    );\n"
    "}\n"
    "vec4 sampleRow(vec2 base, float dy, vec2 inv, vec4 wx) {\n"
    "    vec4 p0 = texture2D(uTex, base + vec2(-1.0, dy) * inv);\n"
    "    vec4 p1 = texture2D(uTex, base + vec2( 0.0, dy) * inv);\n"
    "    vec4 p2 = texture2D(uTex, base + vec2( 1.0, dy) * inv);\n"
    "    vec4 p3 = texture2D(uTex, base + vec2( 2.0, dy) * inv);\n"
    "    return vec4(p0.rgb * p0.a, p0.a) * wx.x\n"
    "         + vec4(p1.rgb * p1.a, p1.a) * wx.y\n"
    "         + vec4(p2.rgb * p2.a, p2.a) * wx.z\n"
    "         + vec4(p3.rgb * p3.a, p3.a) * wx.w;\n"
    "}\n"
    "void main() {\n"
    "    vec2 pos  = gl_TexCoord[0].xy * uTexSize - 0.5;\n"
    "    vec2 f    = fract(pos);\n"
    "    vec2 base = (floor(pos) + 0.5) / uTexSize;\n"
    "    vec2 inv  = 1.0 / uTexSize;\n"
    "    vec4 wx = catmull(f.x);\n"
    "    vec4 wy = catmull(f.y);\n"
    "    vec4 c00 = texture2D(uTex, base);\n"
    "    vec4 c10 = texture2D(uTex, base + vec2(inv.x, 0.0));\n"
    "    vec4 c01 = texture2D(uTex, base + vec2(0.0, inv.y));\n"
    "    vec4 c11 = texture2D(uTex, base + inv);\n"
    "    vec4 pm00 = vec4(c00.rgb * c00.a, c00.a);\n"
    "    vec4 pm10 = vec4(c10.rgb * c10.a, c10.a);\n"
    "    vec4 pm01 = vec4(c01.rgb * c01.a, c01.a);\n"
    "    vec4 pm11 = vec4(c11.rgb * c11.a, c11.a);\n"
    "    vec4 min2 = min(min(pm00, pm10), min(pm01, pm11));\n"
    "    vec4 max2 = max(max(pm00, pm10), max(pm01, pm11));\n"
    "    vec4 sum = sampleRow(base, -1.0, inv, wx) * wy.x\n"
    "             + sampleRow(base,  0.0, inv, wx) * wy.y\n"
    "             + sampleRow(base,  1.0, inv, wx) * wy.z\n"
    "             + sampleRow(base,  2.0, inv, wx) * wy.w;\n"
    "    sum = mix(sum, clamp(sum, min2, max2), 0.70);\n"
    "    float a = clamp(sum.a, 0.0, 1.0);\n"
    "    vec3 rgb = (a > 0.0001) ? clamp(sum.rgb / a, 0.0, 1.0) : vec3(0.0);\n"
    "    vec3 cMin = min(min(c00.rgb, c10.rgb), min(c01.rgb, c11.rgb));\n"
    "    vec3 cMax = max(max(c00.rgb, c10.rgb), max(c01.rgb, c11.rgb));\n"
    "    vec3 avg  = 0.25 * (c00.rgb + c10.rgb + c01.rgb + c11.rgb);\n"
    "    float sharpMask = uSharp * smoothstep(0.5, 0.98, a);\n"
    "    rgb = clamp(rgb + (rgb - avg) * sharpMask, min(cMin, rgb), max(cMax, rgb));\n"
    "    gl_FragColor = vec4(rgb, a) * gl_Color;\n"
    "}\n";

void init_bicubic_shader_once() {
    if (g_bicubic.initialized) return;
    g_bicubic.initialized = true;

    auto wgl_get = *reinterpret_cast<WglGetProcFn*>(game::addr::IAT_WGL_GET_PROC);
    if (!wgl_get) return;

    auto createShader  = reinterpret_cast<GlCreateShaderFn>(wgl_get("glCreateShader"));
    auto shaderSource  = reinterpret_cast<GlShaderSourceFn>(wgl_get("glShaderSource"));
    auto compileShader = reinterpret_cast<GlCompileShaderFn>(wgl_get("glCompileShader"));
    auto getShaderIv   = reinterpret_cast<GlGetShaderIvFn>(wgl_get("glGetShaderiv"));
    auto createProgram = reinterpret_cast<GlCreateProgramFn>(wgl_get("glCreateProgram"));
    auto attachShader  = reinterpret_cast<GlAttachShaderFn>(wgl_get("glAttachShader"));
    auto linkProgram   = reinterpret_cast<GlLinkProgramFn>(wgl_get("glLinkProgram"));
    auto getProgramIv  = reinterpret_cast<GlGetProgramIvFn>(wgl_get("glGetProgramiv"));
    auto deleteShader  = reinterpret_cast<GlDeleteShaderFn>(wgl_get("glDeleteShader"));
    auto getUniformLoc = reinterpret_cast<GlGetUniformLocFn>(wgl_get("glGetUniformLocation"));
    g_bicubic.useProgram = reinterpret_cast<GlUseProgramFn>(wgl_get("glUseProgram"));
    g_bicubic.uniform1i  = reinterpret_cast<GlUniform1iFn>(wgl_get("glUniform1i"));
    g_bicubic.uniform1f  = reinterpret_cast<GlUniform1fFn>(wgl_get("glUniform1f"));
    g_bicubic.uniform2f  = reinterpret_cast<GlUniform2fFn>(wgl_get("glUniform2f"));

    if (!createShader || !shaderSource || !compileShader || !getShaderIv || !createProgram ||
        !attachShader || !linkProgram || !getProgramIv || !deleteShader || !getUniformLoc ||
        !g_bicubic.useProgram || !g_bicubic.uniform1i || !g_bicubic.uniform1f || !g_bicubic.uniform2f) {
        return;
    }

    auto compile_stage = [&](uint32_t stage, const char* src) -> uint32_t {
        uint32_t s = createShader(stage);
        if (!s) return 0;
        shaderSource(s, 1, &src, nullptr);
        compileShader(s);
        int32_t ok = 0;
        getShaderIv(s, 0x8B81, &ok);
        if (!ok) {
            deleteShader(s);
            return 0;
        }
        return s;
    };

    const uint32_t vs = compile_stage(0x8B31, kBicubicVertSrc);
    const uint32_t fs = compile_stage(0x8B30, kBicubicFragSrc);
    if (!vs || !fs) {
        if (vs) deleteShader(vs);
        if (fs) deleteShader(fs);
        return;
    }

    const uint32_t prog = createProgram();
    attachShader(prog, vs);
    attachShader(prog, fs);
    linkProgram(prog);
    deleteShader(vs);
    deleteShader(fs);

    int32_t linked = 0;
    getProgramIv(prog, 0x8B82, &linked);
    if (!linked) return;

    g_bicubic.program   = prog;
    g_bicubic.uTexLoc   = getUniformLoc(prog, "uTex");
    g_bicubic.uSizeLoc  = getUniformLoc(prog, "uTexSize");
    g_bicubic.uSharpLoc = getUniformLoc(prog, "uSharp");
    g_bicubic.ready     = (g_bicubic.uSizeLoc >= 0);
}

bool is_16_9_size_rect(const game::RectI32* r) {
    return r && (r->x1 - r->x0) == 1280 && (r->y1 - r->y0) == 720;
}

uint8_t* create_trampoline(uintptr_t addr, size_t copy_len) {
    auto* stub = static_cast<uint8_t*>(
        VirtualAlloc(nullptr, 32, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE));
    if (!stub) return nullptr;

    std::memcpy(stub, reinterpret_cast<const void*>(addr), copy_len);
    stub[copy_len] = 0xE9;
    const int32_t rel = static_cast<int32_t>(
        (addr + copy_len) - (reinterpret_cast<uintptr_t>(stub) + copy_len + 5));
    std::memcpy(stub + copy_len + 1, &rel, 4);
    return stub;
}

void __cdecl hooked_DrawSpriteRect(
    int32_t mode,
    uint32_t color,
    const game::RectI32* dest,
    const game::RectI32* src,
    void* tex_obj,
    uint32_t z) {
    // Aspect-preserving horizontal crop-to-fill for full-screen 1280x720 backgrounds & fades on 16:10:
    // Crop src horizontally to centered 1152x720 (64..1216) and fill full 1280x800 screen.
    // Because 2D pass offsets y by +40 (g_yOffset) to vertically center the 720-tall HUD,
    // compensate with dest y=[-40..760] so full-screen BGs land at screen [0..800].
    if (game::g_baseHeight == 800.0 && is_16_9_size_rect(dest) && is_16_9_size_rect(src)
        && src->x0 == 0 && src->y0 == 0) {
        const game::RectI32 scaled_dest{dest->x0, dest->y0 - 40, dest->x0 + 1280, dest->y0 + 760};
        const game::RectI32 cropped_src{64, 0, 1216, 720};
        g_origDrawSpriteRect(mode, color, &scaled_dest, &cropped_src, tex_obj, z);
        return;
    }

    g_origDrawSpriteRect(mode, color, dest, src, tex_obj, z);
}

void __cdecl hooked_DrawNpcBustup(
    int32_t mode,
    uint32_t color,
    const game::RectI32* dest,
    const game::RectI32* src,
    void* tex_obj,
    uint32_t z) {
    // Standing NPC portraits (0x54B0E8) are bottom-anchored at y=720. With +40 2D HUD centering
    // on 16:10 screens, uniformly zoom each bustup downward to y+40 (screen bottom y=800) while
    // keeping its head above the dialog UI (and extending top proportionally only if near y=0).
    if (game::g_baseHeight == 800.0 && dest && g_origDrawSpriteRect) {
        const int32_t w = dest->x1 - dest->x0;
        const int32_t h = dest->y1 - dest->y0;
        if (w > 0 && h >= 160) {
            const int32_t top_shift = (dest->y0 < 40) ? (40 - dest->y0) : 0;
            const int32_t new_y0 = dest->y0 - top_shift;
            const int32_t new_y1 = dest->y1 + 40;
            const int32_t new_h  = new_y1 - new_y0;
            const float scale    = static_cast<float>(new_h) / static_cast<float>(h);
            const int32_t new_w  = static_cast<int32_t>(static_cast<float>(w) * scale + 0.5f);
            const int32_t cx2    = dest->x0 + dest->x1;
            const int32_t new_x0 = (cx2 - new_w) / 2;
            const game::RectI32 zoomed_dest{new_x0, new_y0, new_x0 + new_w, new_y1};
            g_origDrawSpriteRect(mode, color, &zoomed_dest, src, tex_obj, z);
            return;
        }
    }

    g_origDrawSpriteRect(mode, color, dest, src, tex_obj, z);
}

void __cdecl hooked_DrawLoadingBg(void* tex_pair) {
    // The "Now Loading" background routine at 0x524BF0 bypasses DrawSpriteRect and writes a
    // 48-byte 0x1293 command packet directly at *CMD_WRITE_PTR with hardcoded 1280x720 bounds.
    g_origDrawLoadingBg(tex_pair);
    if (game::g_baseHeight != 800.0) return;

    auto* write_ptr = *reinterpret_cast<uint8_t**>(game::addr::CMD_WRITE_PTR);
    if (!write_ptr) return;

    auto* cmd = write_ptr - 0x30;
    const uint32_t cmd_id = *reinterpret_cast<const uint32_t*>(cmd + 0x04);
    if (cmd_id != 0x1293) return;

    // 0x1293 layout (verified at 0x55F580 & 0x56020E):
    //   +0x10/+0x12/+0x20/+0x22 = src UVs (x0, y0, x1, y1)
    //   +0x18/+0x1A/+0x28/+0x2A = dst screen (x0, y0, x1, y1)
    auto& src_x0 = *reinterpret_cast<int16_t*>(cmd + 0x10);
    auto& src_y0 = *reinterpret_cast<int16_t*>(cmd + 0x12);
    auto& src_x1 = *reinterpret_cast<int16_t*>(cmd + 0x20);
    auto& src_y1 = *reinterpret_cast<int16_t*>(cmd + 0x22);
    auto& dst_x0 = *reinterpret_cast<int16_t*>(cmd + 0x18);
    auto& dst_y0 = *reinterpret_cast<int16_t*>(cmd + 0x1A);
    auto& dst_x1 = *reinterpret_cast<int16_t*>(cmd + 0x28);
    auto& dst_y1 = *reinterpret_cast<int16_t*>(cmd + 0x2A);
    if (src_x0 == 0 && src_y0 == 0 && src_x1 == 1280 && src_y1 == 720
        && dst_x0 == 0 && dst_y0 == 0 && dst_x1 == 1280 && dst_y1 == 720) {
        src_x0 = 64;
        src_x1 = 1216;
        dst_y0 = -40;
        dst_y1 = 760;
    }
}

extern "C" void __stdcall draw_1293_quad_cpp(const uint8_t* cmd, const void* color_ptr) {
    auto gl_color_ptr  = *reinterpret_cast<GlColorPtrFn*>(game::addr::IAT_GL_COLOR_PTR);
    auto gl_draw_arrays = *reinterpret_cast<GlDrawArraysFn*>(game::addr::IAT_GL_DRAW_ARRAYS);

    bool use_bicubic = false;
    uint16_t tex_w = 0, tex_h = 0;
    if (cmd) {
        const auto* tex_obj = *reinterpret_cast<const uint8_t* const*>(cmd + 0x08);
        if (tex_obj) {
            tex_w = *reinterpret_cast<const uint16_t*>(tex_obj + 0x24);
            tex_h = *reinterpret_cast<const uint16_t*>(tex_obj + 0x26);
            const int32_t src_w = std::abs(
                *reinterpret_cast<const int16_t*>(cmd + 0x20) - *reinterpret_cast<const int16_t*>(cmd + 0x10));
            const int32_t src_h = std::abs(
                *reinterpret_cast<const int16_t*>(cmd + 0x22) - *reinterpret_cast<const int16_t*>(cmd + 0x12));
            const int32_t dst_w = std::abs(
                *reinterpret_cast<const int16_t*>(cmd + 0x28) - *reinterpret_cast<const int16_t*>(cmd + 0x18));
            const int32_t dst_h = std::abs(
                *reinterpret_cast<const int16_t*>(cmd + 0x2A) - *reinterpret_cast<const int16_t*>(cmd + 0x1A));

            if (tex_w >= 64 && tex_h >= 64 && src_w >= 64 && src_h >= 64) {
                const float scale = (game::g_viewScale > 0.0f) ? game::g_viewScale : 1.0f;
                const float px_scale_x = (static_cast<float>(dst_w) * scale) / static_cast<float>(src_w);
                const float px_scale_y = (static_cast<float>(dst_h) * scale) / static_cast<float>(src_h);
                if (px_scale_x > 1.02f || px_scale_y > 1.02f) {
                    init_bicubic_shader_once();
                    use_bicubic = g_bicubic.ready;
                }
            }
        }
    }

    if (use_bicubic) {
        g_bicubic.useProgram(g_bicubic.program);
        if (g_bicubic.uTexLoc >= 0) g_bicubic.uniform1i(g_bicubic.uTexLoc, 0);
        g_bicubic.uniform2f(g_bicubic.uSizeLoc, static_cast<float>(tex_w), static_cast<float>(tex_h));
        if (g_bicubic.uSharpLoc >= 0) g_bicubic.uniform1f(g_bicubic.uSharpLoc, 0.24f);
    }

    gl_color_ptr(4, 0x1406, 0, color_ptr);
    gl_draw_arrays(7, 0, 4);

    if (use_bicubic) {
        g_bicubic.useProgram(0);
    }
}

__attribute__((naked)) static void stub_draw_1293_quad() {
    asm volatile(
        "pop %eax\n\t"
        "push %eax\n\t"
        "push %esi\n\t"
        "call _draw_1293_quad_cpp@8\n\t"
        "mov $0x005601D6, %eax\n\t"
        "jmp *%eax\n\t"
    );
}

}  // namespace

void init_renderer() {
    // 0x55F580 prologue (7 bytes): 55 8b ec 83 7d 18 00
    g_origDrawSpriteRect = reinterpret_cast<DrawSpriteRectFn>(
        create_trampoline(game::addr::DRAW_SPRITE_RECT, 7));
    if (g_origDrawSpriteRect) {
        hook::detour_jmp(game::addr::DRAW_SPRITE_RECT, reinterpret_cast<const void*>(&hooked_DrawSpriteRect), 2);
        hook::detour_call(game::addr::DRAW_NPC_BUSTUP_CALL, reinterpret_cast<const void*>(&hooked_DrawNpcBustup));
    }

    // 0x524BF0 prologue (9 bytes): 55 8b ec 8b 0d b8 33 b0 05
    g_origDrawLoadingBg = reinterpret_cast<DrawLoadingBgFn>(
        create_trampoline(game::addr::DRAW_LOADING_BG, 9));
    if (g_origDrawLoadingBg) {
        hook::detour_jmp(game::addr::DRAW_LOADING_BG, reinterpret_cast<const void*>(&hooked_DrawLoadingBg), 4);
    }

    // 0x560581 tail jump (5 bytes): e9 35 fc ff ff (cmd 0x1293 quad submission)
    hook::detour_jmp(game::addr::CMD_1293_DRAW_JMP, reinterpret_cast<const void*>(&stub_draw_1293_quad));
}

}  // namespace subsystems
