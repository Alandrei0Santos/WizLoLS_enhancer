#include "game_addrs.hpp"
#include "hook.hpp"

#include <windows.h>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <unordered_map>
#include <vector>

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
using GlColorPtrFn       = void(WINAPI*)(int32_t size, uint32_t type, int32_t stride, const void* ptr);
using GlDrawArraysFn     = void(WINAPI*)(uint32_t mode, int32_t first, int32_t count);
using GlGenTexturesFn    = void(WINAPI*)(int32_t n, uint32_t* textures);
using GlBindTextureFn    = void(WINAPI*)(uint32_t target, uint32_t texture);
using GlTexImage2DFn     = void(WINAPI*)(uint32_t target, int32_t level, int32_t internalformat, int32_t width, int32_t height, int32_t border, uint32_t format, uint32_t type, const void* pixels);
using GlTexSubImage2DFn  = void(WINAPI*)(uint32_t target, int32_t level, int32_t xoffset, int32_t yoffset, int32_t width, int32_t height, uint32_t format, uint32_t type, const void* pixels);
using GlTexParameteriFn  = void(WINAPI*)(uint32_t target, uint32_t pname, int32_t param);
using GlTexCoordPtrFn    = void(WINAPI*)(int32_t size, uint32_t type, int32_t stride, const void* ptr);
using WglGetProcFn       = void*(WINAPI*)(const char* name);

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

// ---------------------------------------------------------------------------
// Native-DPI FreeType Vector Text Atlas (0x291 glyph quads)
// ---------------------------------------------------------------------------

struct VecGlyphEntry {
    bool  valid = false;
    float u0 = 0.0f, v0 = 0.0f, u1 = 0.0f, v1 = 0.0f;
};

struct VecFontAtlasGL {
    bool initialized = false;
    bool ready       = false;
    uint32_t tex_id  = 0;
    int32_t  size    = 2048;
    int32_t  pen_x   = 2;
    int32_t  pen_y   = 2;
    int32_t  row_h   = 0;
    GlGenTexturesFn   genTextures   = nullptr;
    GlBindTextureFn   bindTexture   = nullptr;
    GlTexImage2DFn    texImage2D    = nullptr;
    GlTexSubImage2DFn texSubImage2D = nullptr;
    GlTexParameteriFn texParameteri = nullptr;
    GlTexCoordPtrFn   texCoordPtr   = nullptr;
    std::unordered_map<uint32_t, VecGlyphEntry> glyphs;
};

static VecFontAtlasGL g_vecAtlas{};
static std::unordered_map<const uint8_t*, uint32_t> g_cmdGlyphTags;

void init_vec_atlas_once() {
    if (g_vecAtlas.initialized) return;
    g_vecAtlas.initialized = true;

    HMODULE gl = GetModuleHandleA("opengl32.dll");
    if (!gl) return;

    g_vecAtlas.genTextures   = reinterpret_cast<GlGenTexturesFn>(GetProcAddress(gl, "glGenTextures"));
    g_vecAtlas.bindTexture   = reinterpret_cast<GlBindTextureFn>(GetProcAddress(gl, "glBindTexture"));
    g_vecAtlas.texImage2D    = reinterpret_cast<GlTexImage2DFn>(GetProcAddress(gl, "glTexImage2D"));
    g_vecAtlas.texSubImage2D = reinterpret_cast<GlTexSubImage2DFn>(GetProcAddress(gl, "glTexSubImage2D"));
    g_vecAtlas.texParameteri = reinterpret_cast<GlTexParameteriFn>(GetProcAddress(gl, "glTexParameteri"));
    g_vecAtlas.texCoordPtr   = reinterpret_cast<GlTexCoordPtrFn>(GetProcAddress(gl, "glTexCoordPointer"));

    if (!g_vecAtlas.genTextures || !g_vecAtlas.bindTexture || !g_vecAtlas.texImage2D ||
        !g_vecAtlas.texSubImage2D || !g_vecAtlas.texParameteri || !g_vecAtlas.texCoordPtr) {
        return;
    }

    g_vecAtlas.genTextures(1, &g_vecAtlas.tex_id);
    if (!g_vecAtlas.tex_id) return;

    g_vecAtlas.bindTexture(0x0DE1, g_vecAtlas.tex_id);
    g_vecAtlas.texParameteri(0x0DE1, 0x2801, 0x2601);  // GL_TEXTURE_MIN_FILTER = GL_LINEAR
    g_vecAtlas.texParameteri(0x0DE1, 0x2800, 0x2601);  // GL_TEXTURE_MAG_FILTER = GL_LINEAR
    g_vecAtlas.texParameteri(0x0DE1, 0x2802, 0x812F);  // GL_TEXTURE_WRAP_S = GL_CLAMP_TO_EDGE
    g_vecAtlas.texParameteri(0x0DE1, 0x2803, 0x812F);  // GL_TEXTURE_WRAP_T = GL_CLAMP_TO_EDGE

    std::vector<uint8_t> blank(static_cast<size_t>(g_vecAtlas.size) * g_vecAtlas.size * 4u, 0);
    g_vecAtlas.texImage2D(0x0DE1, 0, 0x8058 /* GL_RGBA8 */, g_vecAtlas.size, g_vecAtlas.size,
                          0, 0x1908 /* GL_RGBA */, 0x1401 /* GL_UNSIGNED_BYTE */, blank.data());
    g_vecAtlas.ready = true;
}

VecGlyphEntry rasterize_vec_glyph(uint16_t ch, int32_t target_px) {
    VecGlyphEntry entry{};
    if (!g_vecAtlas.ready || ch == 0 || target_px <= 0) return entry;

    auto* ft_face = *reinterpret_cast<uint8_t**>(0x05C8A4BC);
    if (!ft_face) return entry;

    auto& ft_size_f = *reinterpret_cast<volatile float*>(0x05C94774);
    const float saved_size = ft_size_f;

    using SetFontSizeFn = void(__cdecl*)();
    auto set_font_size = reinterpret_cast<SetFontSizeFn>(0x00593010);

    ft_size_f = static_cast<float>(target_px);
    set_font_size();

    uint32_t scratch[16]{};
    int32_t load_err = 0;
    asm volatile(
        "push %2\n\t"
        "mov %3, %%ecx\n\t"
        "call *%%ecx\n\t"
        "add $4, %%esp\n\t"
        : "=a"(load_err)
        : "S"(scratch), "r"(static_cast<uint32_t>(ch)), "i"(0x005925A0)
        : "ecx", "edx", "memory"
    );

    uint8_t* slot = *reinterpret_cast<uint8_t**>(ft_face + 0x54);
    if (load_err == 0 && slot) {
        auto* face_obj = *reinterpret_cast<uint8_t**>(slot + 0x04);
        auto* driver   = face_obj ? *reinterpret_cast<uint8_t**>(face_obj + 0x60) : nullptr;
        void* lib      = driver ? *reinterpret_cast<void**>(driver + 0x04) : nullptr;
        if (lib) {
            using RenderGlyphFn = int32_t(__cdecl*)(void*, void*, int32_t);
            reinterpret_cast<RenderGlyphFn>(0x00462130)(lib, slot, 0);
        }

        const uint32_t rows  = *reinterpret_cast<const uint32_t*>(slot + 0x4C);
        const uint32_t width = *reinterpret_cast<const uint32_t*>(slot + 0x50);
        const int32_t  pitch = *reinterpret_cast<const int32_t*>(slot + 0x54);
        const auto*    buf   = *reinterpret_cast<const uint8_t* const*>(slot + 0x58);

        if (width > 0 && rows > 0 && buf && width < 512 && rows < 512) {
            const int32_t w = static_cast<int32_t>(width);
            const int32_t h = static_cast<int32_t>(rows);
            if (g_vecAtlas.pen_x + w + 2 > g_vecAtlas.size) {
                g_vecAtlas.pen_x = 2;
                g_vecAtlas.pen_y += g_vecAtlas.row_h + 2;
                g_vecAtlas.row_h = 0;
            }
            if (g_vecAtlas.pen_y + h + 2 > g_vecAtlas.size) {
                g_vecAtlas.glyphs.clear();
                g_vecAtlas.pen_x = 2;
                g_vecAtlas.pen_y = 2;
                g_vecAtlas.row_h = 0;
            }

            std::vector<uint8_t> rgba(static_cast<size_t>(w) * h * 4u, 255);
            for (int32_t y = 0; y < h; ++y) {
                const uint8_t* src_row = (pitch >= 0)
                    ? (buf + y * pitch)
                    : (buf + (h - 1 - y) * (-pitch));
                for (int32_t x = 0; x < w; ++x) {
                    rgba[(static_cast<size_t>(y) * w + x) * 4u + 3u] = src_row[x];
                }
            }

            g_vecAtlas.bindTexture(0x0DE1, g_vecAtlas.tex_id);
            g_vecAtlas.texSubImage2D(0x0DE1, 0, g_vecAtlas.pen_x, g_vecAtlas.pen_y, w, h,
                                     0x1908 /* GL_RGBA */, 0x1401 /* GL_UNSIGNED_BYTE */, rgba.data());

            const float inv = 1.0f / static_cast<float>(g_vecAtlas.size);
            entry.valid = true;
            entry.u0 = static_cast<float>(g_vecAtlas.pen_x) * inv;
            entry.v0 = static_cast<float>(g_vecAtlas.pen_y) * inv;
            entry.u1 = static_cast<float>(g_vecAtlas.pen_x + w) * inv;
            entry.v1 = static_cast<float>(g_vecAtlas.pen_y + h) * inv;

            g_vecAtlas.pen_x += w + 2;
            if (h > g_vecAtlas.row_h) g_vecAtlas.row_h = h;
        }
    }

    ft_size_f = saved_size;
    set_font_size();
    return entry;
}

extern "C" void __stdcall tag_glyph_cmd_cpp(uint32_t ch) {
    auto* write_ptr = *reinterpret_cast<uint8_t**>(game::addr::CMD_WRITE_PTR);
    if (!write_ptr) return;
    auto* cmd = write_ptr - 0x28;
    if (*reinterpret_cast<const uint32_t*>(cmd + 0x04) == 0x291) {
        const uint32_t base_size = *reinterpret_cast<const uint32_t*>(0x00898994);
        g_cmdGlyphTags[cmd] = ((base_size & 0xFFFFu) << 16) | (ch & 0xFFFFu);
    }
}

__attribute__((naked)) static void stub_emit_glyph_cmd() {
    asm volatile(
        "movzwl %ax, %edx\n\t"
        "push %edx\n\t"                  // save utf16_char across call
        "push 0x14(%esp)\n\t"            // arg4
        "push 0x14(%esp)\n\t"            // arg3
        "push 0x14(%esp)\n\t"            // arg2
        "push 0x14(%esp)\n\t"            // arg1
        "call *_g_origEmitGlyphCmd\n\t"  // __stdcall pops 16 bytes
        "pop %edx\n\t"                   // restore utf16_char
        "push %eax\n\t"                  // preserve return value (advance)
        "push %edx\n\t"
        "call _tag_glyph_cmd_cpp@4\n\t"
        "pop %eax\n\t"
        "ret $16\n\t"
    );
}

extern "C" void __stdcall draw_291_quad_cpp(const uint8_t* cmd) {
    auto gl_draw_arrays = *reinterpret_cast<GlDrawArraysFn*>(game::addr::IAT_GL_DRAW_ARRAYS);
    const float scale = game::g_viewScale;

    if (cmd && scale > 1.05f && *reinterpret_cast<const uint32_t*>(cmd + 0x04) == 0x291) {
        auto tag_it = g_cmdGlyphTags.find(cmd);
        const uint32_t tag = (tag_it != g_cmdGlyphTags.end()) ? tag_it->second : 0u;
        if (tag != 0u) {
            const uint16_t ch = static_cast<uint16_t>(tag & 0xFFFFu);
            const uint32_t base_px = tag >> 16;
            if (ch > 0x20u && base_px > 0u) {
                int32_t target_px = static_cast<int32_t>(static_cast<float>(base_px) * scale + 0.5f);
                if (target_px < 12) target_px = 12;
                if (target_px > 256) target_px = 256;

                init_vec_atlas_once();
                if (g_vecAtlas.ready) {
                    const uint32_t key = (static_cast<uint32_t>(target_px) << 16) | ch;
                    auto it = g_vecAtlas.glyphs.find(key);
                    if (it == g_vecAtlas.glyphs.end()) {
                        it = g_vecAtlas.glyphs.emplace(key, rasterize_vec_glyph(ch, target_px)).first;
                    }
                    if (it->second.valid) {
                        static float uv_quad[8];
                        uv_quad[0] = it->second.u0; uv_quad[1] = it->second.v0;  // TL
                        uv_quad[2] = it->second.u0; uv_quad[3] = it->second.v1;  // BL
                        uv_quad[4] = it->second.u1; uv_quad[5] = it->second.v1;  // BR
                        uv_quad[6] = it->second.u1; uv_quad[7] = it->second.v0;  // TR

                        g_vecAtlas.bindTexture(0x0DE1, g_vecAtlas.tex_id);
                        g_vecAtlas.texCoordPtr(2, 0x1406 /* GL_FLOAT */, 0, uv_quad);
                        gl_draw_arrays(7, 0, 4);
                        return;
                    }
                }
            }
        }
    }

    gl_draw_arrays(7, 0, 4);
}

__attribute__((naked)) static void stub_draw_291_quad() {
    asm volatile(
        "pop %eax\n\t"                   // save return address (0x0055FCEC)
        "add $12, %esp\n\t"              // discard 3 glDrawArrays args (7, 0, 4)
        "push %eax\n\t"                  // restore return address
        "push %esi\n\t"                  // pass cmd
        "call _draw_291_quad_cpp@4\n\t"
        "ret\n\t"
    );
}

}  // namespace

extern "C" void* g_origEmitGlyphCmd = nullptr;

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

    // Native-DPI FreeType vector text (0x4E5A50 emit + 0x55FCE6 glDrawArrays)
    g_origEmitGlyphCmd = create_trampoline(0x004E5A50, 5);
    if (g_origEmitGlyphCmd) {
        hook::detour_jmp(0x004E5A50, reinterpret_cast<const void*>(&stub_emit_glyph_cmd));
        hook::detour_call(0x0055FCE6, reinterpret_cast<const void*>(&stub_draw_291_quad), 1);
    }
}

}  // namespace subsystems
