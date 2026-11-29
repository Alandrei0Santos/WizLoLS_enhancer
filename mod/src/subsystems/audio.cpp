#include "game_addrs.hpp"
#include "hook.hpp"

#include <cmath>
#include <cstdint>
#include <windows.h>

namespace subsystems {

namespace {

constexpr size_t kMaxTrackedVoiceChannels = 32;
constexpr float kSilenceGateAmp           = 0.008f;  // ~ -42 dBFS
constexpr float kTargetVoiceRmsCombat     = 0.16f;   // Balanced combat/exploration voice RMS (leaves headroom for overlapping voices)
constexpr float kTargetVoiceRmsEvent      = 0.16f;   // Event/NPC dialogue lines ("ev", NPC)
constexpr float kPeakCeiling              = 0.85f;   // Strict peak headroom cap (~ -1.4 dBFS) to prevent clipping
constexpr float kMinVoiceGain             = 0.25f;   // Allow up to -12 dB attenuation for over-hot/clipping lines
constexpr float kMaxVoiceGain             = 6.0f;    // Up to ~ +15.6 dB upward boost for quiet lines
constexpr float kSoftLimitKnee            = 0.92f;
constexpr float kSoftLimitHeadroom        = 0.06f;   // Asymptote at 0.98
constexpr size_t kMaxMixSamples           = 16384;   // Stereo int16 samples per SDL audio callback (typical 4096)
constexpr float kMasterPcmMax             = 32767.0f;
constexpr float kMasterSoftKnee           = kMasterPcmMax * 0.85f;
constexpr float kMasterSoftHeadroom       = kMasterPcmMax - kMasterSoftKnee;

struct VoiceGainSlot {
    uintptr_t chan;
    float gain;
    uint8_t mix_logged;
};

static CRITICAL_SECTION g_voiceLock{};
static bool g_voiceLockInit = false;
static VoiceGainSlot g_voiceSlots[kMaxTrackedVoiceChannels]{};
static uint32_t g_voiceLogCount = 0;

static float g_cbAccum[kMaxMixSamples]{};
static int16_t* g_cbStream = nullptr;
static size_t g_cbSamples = 0;

void append_uint(char* buf, size_t& pos, size_t cap, uint32_t val) {
    char tmp[16];
    int len = 0;
    do {
        tmp[len++] = static_cast<char>('0' + (val % 10));
        val /= 10;
    } while (val > 0 && len < 16);
    while (len > 0 && pos + 1 < cap) {
        buf[pos++] = tmp[--len];
    }
}

void append_fixed3(char* buf, size_t& pos, size_t cap, float val) {
    if (val < 0.0f) val = 0.0f;
    const uint32_t milli = static_cast<uint32_t>(val * 1000.0f + 0.5f);
    append_uint(buf, pos, cap, milli / 1000);
    if (pos + 1 < cap) buf[pos++] = '.';
    const uint32_t frac = milli % 1000;
    if (pos + 1 < cap) buf[pos++] = static_cast<char>('0' + (frac / 100));
    if (pos + 1 < cap) buf[pos++] = static_cast<char>('0' + ((frac / 10) % 10));
    if (pos + 1 < cap) buf[pos++] = static_cast<char>('0' + (frac % 10));
}

void append_str(char* buf, size_t& pos, size_t cap, const char* s) {
    while (*s && pos + 1 < cap) {
        buf[pos++] = *s++;
    }
}

void write_voice_log_line(const char* line, size_t len) {
    if (!g_voiceLockInit) return;
    EnterCriticalSection(&g_voiceLock);
    if (g_voiceLogCount < 160) {
        char path[320];
        DWORD mlen = GetModuleFileNameA(nullptr, path, sizeof(path) - 20);
        size_t p = 0;
        if (mlen > 0 && mlen < sizeof(path) - 20) {
            p = mlen;
            while (p > 0 && path[p - 1] != '\\' && path[p - 1] != '/') {
                --p;
            }
        }
        append_str(path, p, sizeof(path), "LoLS_voice.log");
        path[p] = '\0';

        const DWORD disp = (g_voiceLogCount == 0) ? CREATE_ALWAYS : OPEN_ALWAYS;
        HANDLE h = CreateFileA(path, GENERIC_WRITE, FILE_SHARE_READ, nullptr, disp, FILE_ATTRIBUTE_NORMAL, nullptr);
        if (h != INVALID_HANDLE_VALUE) {
            if (g_voiceLogCount > 0) SetFilePointer(h, 0, nullptr, FILE_END);
            DWORD written = 0;
            WriteFile(h, line, static_cast<DWORD>(len), &written, nullptr);
            CloseHandle(h);
            ++g_voiceLogCount;
        }
    }
    LeaveCriticalSection(&g_voiceLock);
}

void log_voice_measurement(int32_t voice_id, uint32_t size, int32_t ch, uint32_t frames,
                           uint32_t active, float rms, float peak, float gain) {
    char line[180];
    size_t n = 0;
    append_str(line, n, sizeof(line), "OPEN id=");
    if (voice_id < 0) {
        append_str(line, n, sizeof(line), "npc");
    } else {
        append_uint(line, n, sizeof(line), static_cast<uint32_t>(voice_id));
    }
    append_str(line, n, sizeof(line), " sz=");
    append_uint(line, n, sizeof(line), size);
    append_str(line, n, sizeof(line), " ch=");
    if (ch < 0) {
        append_str(line, n, sizeof(line), "err");
    } else {
        append_uint(line, n, sizeof(line), static_cast<uint32_t>(ch));
    }
    append_str(line, n, sizeof(line), " fr=");
    append_uint(line, n, sizeof(line), frames);
    append_str(line, n, sizeof(line), " act=");
    append_uint(line, n, sizeof(line), active);
    append_str(line, n, sizeof(line), " rms=");
    append_fixed3(line, n, sizeof(line), rms);
    append_str(line, n, sizeof(line), " pk=");
    append_fixed3(line, n, sizeof(line), peak);
    append_str(line, n, sizeof(line), " gain=");
    append_fixed3(line, n, sizeof(line), gain);
    append_str(line, n, sizeof(line), "\r\n");
    write_voice_log_line(line, n);
}

void set_channel_gain(uintptr_t chan, float gain) {
    if (!g_voiceLockInit || !chan) return;
    EnterCriticalSection(&g_voiceLock);
    int free_idx = -1;
    for (int i = 0; i < static_cast<int>(kMaxTrackedVoiceChannels); ++i) {
        if (g_voiceSlots[i].chan == chan) {
            g_voiceSlots[i] = {chan, gain, 0};
            LeaveCriticalSection(&g_voiceLock);
            return;
        }
        if (free_idx < 0 && g_voiceSlots[i].chan == 0) {
            free_idx = i;
        }
    }
    if (free_idx < 0) free_idx = 0;
    g_voiceSlots[free_idx] = {chan, gain, 0};
    LeaveCriticalSection(&g_voiceLock);
}

float get_channel_gain(uintptr_t chan, bool* first_mix_out) {
    if (!g_voiceLockInit || !chan) return 1.0f;
    EnterCriticalSection(&g_voiceLock);
    float g = 1.0f;
    for (size_t i = 0; i < kMaxTrackedVoiceChannels; ++i) {
        if (g_voiceSlots[i].chan == chan) {
            g = g_voiceSlots[i].gain;
            if (!g_voiceSlots[i].mix_logged) {
                g_voiceSlots[i].mix_logged = 1;
                if (first_mix_out) *first_mix_out = true;
            }
            break;
        }
    }
    LeaveCriticalSection(&g_voiceLock);
    return g;
}

void clear_channel_gain(uintptr_t chan) {
    if (!g_voiceLockInit || !chan) return;
    EnterCriticalSection(&g_voiceLock);
    for (size_t i = 0; i < kMaxTrackedVoiceChannels; ++i) {
        if (g_voiceSlots[i].chan == chan) {
            g_voiceSlots[i] = {0, 1.0f, 0};
        }
    }
    LeaveCriticalSection(&g_voiceLock);
}

void game_free(void* ptr) {
    if (!ptr) return;
    using FreeFn = void(__cdecl*)(void*);
    auto fn = *reinterpret_cast<FreeFn*>(game::addr::IAT_CRT_FREE);
    fn(ptr);
}

uintptr_t vorbis_open_mem(const void* buf, uint32_t size) {
    uintptr_t vorbis = 0;
    const void* c_buf = buf;
    uint32_t d_size = size;
    asm volatile(
        "call *%3\n\t"
        : "=a"(vorbis), "+c"(c_buf), "+d"(d_size)
        : "r"(game::addr::VORBIS_OPEN_MEM)
        : "memory", "st", "st(1)", "st(2)", "st(3)", "st(4)", "st(5)", "st(6)", "st(7)"
    );
    return vorbis;
}

int32_t vorbis_decode_frames(uintptr_t vorbis, float* out_buf, int32_t max_frames) {
    int32_t decoded = 0;
    const int32_t arg_bytes = max_frames * 2;
    asm volatile(
        "push %3\n\t"
        "call *%4\n\t"
        "add $4, %%esp\n\t"
        : "=a"(decoded)
        : "a"(arg_bytes), "S"(vorbis), "r"(out_buf), "r"(game::addr::VORBIS_DECODE_SAMPLES)
        : "ecx", "edx", "memory", "st", "st(1)", "st(2)", "st(3)", "st(4)", "st(5)", "st(6)", "st(7)"
    );
    return decoded;
}

void vorbis_close_and_free(uintptr_t vorbis) {
    if (!vorbis) return;
    asm volatile(
        "call *%1\n\t"
        :
        : "S"(vorbis), "r"(game::addr::VORBIS_CLOSE)
        : "eax", "ecx", "edx", "memory", "st", "st(1)", "st(2)", "st(3)", "st(4)", "st(5)", "st(6)", "st(7)"
    );
    if (*reinterpret_cast<const uint32_t*>(vorbis + 0x44) == 0) {
        game_free(reinterpret_cast<void*>(vorbis));
    }
}

float measure_voice_gain(const void* buf, uint32_t size, int32_t voice_id, float target_rms) {
    if (!buf || size == 0) {
        log_voice_measurement(voice_id, size, -1, 0, 0, 0.0f, 0.0f, 1.0f);
        return 1.0f;
    }

    const uintptr_t tmp = vorbis_open_mem(buf, size);
    if (!tmp) {
        log_voice_measurement(voice_id, size, -2, 0, 0, 0.0f, 0.0f, 1.0f);
        return 1.0f;
    }

    const int32_t channels = *reinterpret_cast<const int32_t*>(tmp + 4);
    float staging[256 * 2]{};

    volatile double sum_sq = 0.0;
    uint32_t active_frames = 0;
    volatile double all_sum_sq = 0.0;
    uint32_t total_frames = 0;
    volatile float peak = 0.0f;

    for (;;) {
        const int32_t frames = vorbis_decode_frames(tmp, staging, 256);
        if (frames <= 0) break;

        double chunk_sum_sq = 0.0;
        double chunk_all_sq = 0.0;
        float chunk_peak = peak;

        for (int32_t i = 0; i < frames; ++i) {
            const float l = staging[i * 2];
            const float r = (channels >= 2) ? staging[i * 2 + 1] : l;
            const float abs_l = std::fabs(l);
            const float abs_r = std::fabs(r);
            const float amp = (abs_l > abs_r) ? abs_l : abs_r;
            if (amp > chunk_peak) chunk_peak = amp;

            const double energy = (channels >= 2)
                ? 0.5 * (static_cast<double>(l) * l + static_cast<double>(r) * r)
                : static_cast<double>(l) * l;

            chunk_all_sq += energy;
            ++total_frames;
            if (amp >= kSilenceGateAmp) {
                chunk_sum_sq += energy;
                ++active_frames;
            }
        }

        sum_sq = sum_sq + chunk_sum_sq;
        all_sum_sq = all_sum_sq + chunk_all_sq;
        peak = chunk_peak;
    }

    vorbis_close_and_free(tmp);

    const float final_peak = peak;
    if (total_frames == 0 || !(final_peak > 1e-4f)) {
        log_voice_measurement(voice_id, size, channels, total_frames, active_frames, 0.0f, final_peak, 1.0f);
        return 1.0f;
    }

    const double rms = (active_frames >= 64)
        ? std::sqrt(sum_sq / static_cast<double>(active_frames))
        : std::sqrt(all_sum_sq / static_cast<double>(total_frames));
    if (!(rms > 1e-4 && rms < 100.0)) {
        log_voice_measurement(voice_id, size, channels, total_frames, active_frames, 0.0f, final_peak, 1.0f);
        return 1.0f;
    }

    const float peak_cap_gain = kPeakCeiling / final_peak;
    float gain = target_rms / static_cast<float>(rms);
    if (gain > peak_cap_gain) {
        gain = peak_cap_gain;
    }
    if (gain > kMaxVoiceGain) {
        gain = kMaxVoiceGain;
    } else if (gain < kMinVoiceGain) {
        gain = kMinVoiceGain;
    }
    if (gain >= 0.98f && gain <= 1.02f) {
        gain = 1.0f;
    }
    log_voice_measurement(voice_id, size, channels, total_frames, active_frames,
                          static_cast<float>(rms), final_peak, gain);
    return gain;
}

float soft_limit(float x) {
    const float ax = std::fabs(x);
    if (ax <= kSoftLimitKnee) return x;
    const float over = ax - kSoftLimitKnee;
    const float limited = kSoftLimitKnee + kSoftLimitHeadroom * (over / (kSoftLimitHeadroom + over));
    return (x < 0.0f) ? -limited : limited;
}

int16_t clamp_pcm16(long v) {
    if (v > 32767L) return 32767;
    if (v < -32768L) return -32768;
    return static_cast<int16_t>(v);
}

int16_t soft_limit_pcm16(float x) {
    const float ax = std::fabs(x);
    float y = x;
    if (ax > kMasterSoftKnee) {
        const float over = ax - kMasterSoftKnee;
        const float limited = kMasterSoftKnee + kMasterSoftHeadroom * (over / (kMasterSoftHeadroom + over));
        y = (x < 0.0f) ? -limited : limited;
    }
    return clamp_pcm16(std::lrintf(y));
}

void __cdecl audio_callback_hook(void* userdata, uint8_t* stream, int len) {
    const size_t num_samples = (len > 0) ? static_cast<size_t>(len / 2) : 0;
    const size_t clamped = (num_samples <= kMaxMixSamples) ? num_samples : kMaxMixSamples;

    g_cbStream = reinterpret_cast<int16_t*>(stream);
    g_cbSamples = clamped;
    for (size_t i = 0; i < clamped; ++i) {
        g_cbAccum[i] = 0.0f;
    }

    using AudioCbFn = void(__cdecl*)(void*, uint8_t*, int);
    reinterpret_cast<AudioCbFn>(game::addr::AUDIO_SDL_CALLBACK)(userdata, stream, len);

    auto* out = reinterpret_cast<int16_t*>(stream);
    for (size_t i = 0; i < clamped; ++i) {
        out[i] = soft_limit_pcm16(g_cbAccum[i]);
    }

    g_cbStream = nullptr;
    g_cbSamples = 0;
}

}  // namespace

extern "C" void __stdcall register_voice_channel_cpp(uintptr_t chan, const void* buf, uint32_t size, int32_t voice_id) {
    const float target_rms = (voice_id >= 0 && voice_id <= 0x4C) ? kTargetVoiceRmsCombat : kTargetVoiceRmsEvent;
    const float gain = measure_voice_gain(buf, size, voice_id, target_rms);
    if (std::fabs(gain - 1.0f) > 0.001f) {
        set_channel_gain(chan, gain);
    } else {
        clear_channel_gain(chan);
    }
}

extern "C" void __stdcall apply_voice_gain_cpp(uintptr_t chan, int32_t frames) {
    if (!chan || frames <= 0) return;
    bool first_mix = false;
    const float gain = get_channel_gain(chan, &first_mix);
    if (std::fabs(gain - 1.0f) <= 0.001f) return;

    const uintptr_t vorbis = *reinterpret_cast<const uintptr_t*>(chan + 0x808);
    const int32_t channels = vorbis ? *reinterpret_cast<const int32_t*>(vorbis + 4) : 2;
    float* samples = reinterpret_cast<float*>(chan + 4);

    if (first_mix) {
        char line[96];
        size_t n = 0;
        append_str(line, n, sizeof(line), "MIX ch=");
        append_uint(line, n, sizeof(line), static_cast<uint32_t>(channels));
        append_str(line, n, sizeof(line), " fr=");
        append_uint(line, n, sizeof(line), static_cast<uint32_t>(frames));
        append_str(line, n, sizeof(line), " gain=");
        append_fixed3(line, n, sizeof(line), gain);
        append_str(line, n, sizeof(line), "\r\n");
        write_voice_log_line(line, n);
    }

    if (channels <= 1) {
        for (int32_t i = 0; i < frames; ++i) {
            samples[i * 2] = soft_limit(samples[i * 2] * gain);
        }
    } else {
        for (int32_t i = 0; i < frames * 2; ++i) {
            samples[i] = soft_limit(samples[i] * gain);
        }
    }
}

extern "C" int16_t* __stdcall mix_bus_accum_cpp(int16_t* dst, const float* src, int32_t frames, float scale) {
    if (frames <= 0) return dst;
    if (g_cbStream && dst >= g_cbStream && dst + frames * 2 <= g_cbStream + g_cbSamples) {
        const size_t base = static_cast<size_t>(dst - g_cbStream);
        for (int32_t i = 0; i < frames * 2; ++i) {
            g_cbAccum[base + static_cast<size_t>(i)] += src[i] * scale;
        }
    } else {
        for (int32_t i = 0; i < frames * 2; ++i) {
            dst[i] = clamp_pcm16(std::lrintf(static_cast<float>(dst[i]) + src[i] * scale));
        }
    }
    return dst + frames * 2;
}

extern "C" void __stdcall unregister_and_free_channel_cpp(void* chan) {
    clear_channel_gain(reinterpret_cast<uintptr_t>(chan));
    game_free(chan);
}

__attribute__((naked)) static void stub_open_char_voice_channel() {
    asm volatile(
        "push %edx\n\t"
        "mov 0x08(%esp), %eax\n\t"
        "push %eax\n\t"
        "mov $0x0059A9C0, %eax\n\t"
        "call *%eax\n\t"
        "add $4, %esp\n\t"
        "pop %edx\n\t"
        "test %eax, %eax\n\t"
        "jz 1f\n\t"
        "push %eax\n\t"
        "pushl 0x10(%ebp)\n\t"
        "push %edx\n\t"
        "mov 0x10(%esp), %ecx\n\t"
        "push %ecx\n\t"
        "push %eax\n\t"
        "call _register_voice_channel_cpp@16\n\t"
        "pop %eax\n\t"
        "1:\n\t"
        "ret\n\t"
    );
}

__attribute__((naked)) static void stub_open_npc_voice_channel() {
    asm volatile(
        "push %edx\n\t"
        "mov 0x08(%esp), %eax\n\t"
        "push %eax\n\t"
        "mov $0x0059A9C0, %eax\n\t"
        "call *%eax\n\t"
        "add $4, %esp\n\t"
        "pop %edx\n\t"
        "test %eax, %eax\n\t"
        "jz 1f\n\t"
        "push %eax\n\t"
        "push $-1\n\t"
        "push %edx\n\t"
        "mov 0x10(%esp), %ecx\n\t"
        "push %ecx\n\t"
        "push %eax\n\t"
        "call _register_voice_channel_cpp@16\n\t"
        "pop %eax\n\t"
        "1:\n\t"
        "ret\n\t"
    );
}

__attribute__((naked)) static void stub_mix_decode_samples() {
    asm volatile(
        "mov 4(%esp), %ecx\n\t"
        "push %ecx\n\t"
        "mov $0x0059A370, %edx\n\t"
        "call *%edx\n\t"
        "add $4, %esp\n\t"
        "test %eax, %eax\n\t"
        "jle 1f\n\t"
        "cmpl $0x05C8C0A8, 8(%ebp)\n\t"
        "jne 1f\n\t"
        "push %eax\n\t"
        "push %eax\n\t"
        "push %ebx\n\t"
        "call _apply_voice_gain_cpp@8\n\t"
        "pop %eax\n\t"
        "1:\n\t"
        "ret\n\t"
    );
}

__attribute__((naked)) static void stub_free_channel() {
    asm volatile(
        "push %edi\n\t"
        "call _unregister_and_free_channel_cpp@4\n\t"
        "ret\n\t"
    );
}

__attribute__((naked)) static void stub_bus_accum_mix() {
    asm volatile(
        "mov 0x28(%esp), %eax\n\t"
        "push %eax\n\t"
        "push %ebx\n\t"
        "push %esi\n\t"
        "push %edi\n\t"
        "call _mix_bus_accum_cpp@16\n\t"
        "mov %eax, %edi\n\t"
        "xor %ebx, %ebx\n\t"
        "mov $0x0059A85E, %eax\n\t"
        "jmp *%eax\n\t"
    );
}

__attribute__((naked)) static void stub_movie_accum_mix() {
    asm volatile(
        "pushl -0x8(%ebp)\n\t"
        "push %eax\n\t"
        "push %edi\n\t"
        "push %esi\n\t"
        "call _mix_bus_accum_cpp@16\n\t"
        "mov %eax, %esi\n\t"
        "mov 0x10(%ebp), %eax\n\t"
        "mov $0x0059A95A, %edx\n\t"
        "jmp *%edx\n\t"
    );
}

void init_audio() {
    InitializeCriticalSection(&g_voiceLock);
    g_voiceLockInit = true;

    hook::detour_call(game::addr::VOICE_OPEN_CHAN_CALL_1, reinterpret_cast<void*>(&stub_open_char_voice_channel));
    hook::detour_call(game::addr::VOICE_OPEN_CHAN_CALL_2, reinterpret_cast<void*>(&stub_open_npc_voice_channel));
    hook::detour_call(game::addr::AUDIO_MIX_DECODE_CALL, reinterpret_cast<void*>(&stub_mix_decode_samples));
    hook::detour_call(game::addr::AUDIO_FREE_CHAN_HOOK, reinterpret_cast<void*>(&stub_free_channel), 5);
    hook::detour_jmp(game::addr::AUDIO_BUS_ACCUM_HOOK, reinterpret_cast<void*>(&stub_bus_accum_mix), 1);
    hook::detour_jmp(game::addr::AUDIO_MOVIE_ACCUM_HOOK, reinterpret_cast<void*>(&stub_movie_accum_mix), 1);
    hook::write_u32(game::addr::AUDIO_SDL_CB_PTR_IMM, reinterpret_cast<uint32_t>(&audio_callback_hook));
}

}  // namespace subsystems
