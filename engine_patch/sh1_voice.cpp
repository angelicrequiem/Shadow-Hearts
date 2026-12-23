#include "sh1_voice.hpp"
#include "game_profile.hpp"

#include <algorithm>
#include <atomic>
#include <cctype>
#include <cmath>
#include <condition_variable>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <unordered_map>
#include <vector>

#ifdef _WIN32
#define NOMINMAX
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <objbase.h>
#include <mfapi.h>
#include <mfidl.h>
#include <mfreadwrite.h>
#include <mferror.h>
#endif

namespace sh1_voice {
namespace {

// Verified Shadow Hearts (SLUS-20347) EE RAM addresses from ELF symbol table & recompiled units.
constexpr std::uint32_t kSh1SigAddr          = 0x004CAE40u;  // "Changchun"
constexpr std::uint32_t kCmpsMpsTblAddr      = 0x00492100u;  // const char *CMPS::mpsTbl[504]
constexpr std::uint32_t kCmpsUniquePtrAddr   = 0x004D6CE8u;  // CMPS *CMPS::pUnique (+4 = mps_id)
constexpr std::uint32_t kScriptObjCtrlAddr   = 0x004D6D38u;  // ScriptObj *ScriptObj::Ctrl
constexpr std::uint32_t kScriptMsgItemVtable = 0x004D5450u;  // __vt__13ScriptMsgItem

// Verified SH1 BGM globals (SLUS_203.47 symbol table)
constexpr std::uint32_t kK2CtrlBgmNoAddr     = 0x004D6E10u;  // int[2] active BGM track ID
constexpr std::uint32_t kK2CtrlBgmStatAddr   = 0x004D6E08u;  // int[2] active BGM status
constexpr std::uint32_t kK2CtrlBgmVolAddr    = 0x004D6E30u;  // int[2] active BGM volume
constexpr std::uint32_t kK2CtrlBgmNameAddr   = 0x007EBC00u;  // char[128] active BGM name

// ScriptObj offsets
constexpr std::uint32_t kScrWinCtrlBase      = 220u;  // _msgw_ctrl[4], stride 64
constexpr std::uint32_t kScrWinCtrlStride    = 64u;
constexpr std::uint32_t kScrWinCtrlWinPtrOff = 56u;   // Window *
constexpr std::uint32_t kScrQueueBaseOff     = 480u;  // _msgw_item[256], stride 24
constexpr std::uint32_t kScrQueueReadIdxOff  = 492u;  // uint32_t read_idx
constexpr std::uint32_t kMsgwItemStride      = 24u;

// Window / WinItem offsets
constexpr std::uint32_t kWinStatusOff        = 12u;   // uint16_t (& 0xFF)
constexpr std::uint32_t kWinItemTopOff       = 56u;   // WinItem *
constexpr std::uint32_t kItemNextOff         = 0u;    // WinItem *
constexpr std::uint32_t kItemFlagsOff        = 4u;    // uint8_t (& 0x20 = MessageItem)
constexpr std::uint32_t kItemTextPtrOff      = 8u;    // char *
constexpr std::uint32_t kItemVtableOff       = 128u;  // uint32_t

constexpr std::uint32_t kSampleRate          = 48000u;
constexpr float         kDuckTarget          = 0.58f;   // -4.7 dB BGM duck while speaking
constexpr float         kDuckAttackPerFrame  = 1.0f / (0.060f * kSampleRate);  // 60 ms attack
constexpr float         kDuckReleasePerFrame = 1.0f / (0.220f * kSampleRate);  // 220 ms release
constexpr std::size_t   kFadeOutFrames       = 1680u;   // 35 ms click-free fade-out

inline std::uint8_t rd8(const std::uint8_t *ram, std::uint32_t ram_size, std::uint32_t addr) {
    addr &= 0x01FFFFFFu;
    return (addr < ram_size) ? ram[addr] : 0u;
}

inline std::uint16_t rd16(const std::uint8_t *ram, std::uint32_t ram_size, std::uint32_t addr) {
    addr &= 0x01FFFFFFu;
    if (addr + 2u > ram_size) return 0u;
    std::uint16_t v = 0;
    std::memcpy(&v, ram + addr, 2);
    return v;
}

inline std::uint32_t rd32(const std::uint8_t *ram, std::uint32_t ram_size, std::uint32_t addr) {
    addr &= 0x01FFFFFFu;
    if (addr + 4u > ram_size) return 0u;
    std::uint32_t v = 0;
    std::memcpy(&v, ram + addr, 4);
    return v;
}

inline bool is_valid_ptr(std::uint32_t addr, std::uint32_t ram_size) {
    const std::uint32_t masked = addr & 0x01FFFFFFu;
    return masked >= 0x00100000u && masked < ram_size - 16u && (addr < 0x02000000u || (addr >= 0x80100000u && addr < 0x82000000u));
}

std::string read_cstr(const std::uint8_t *ram, std::uint32_t ram_size, std::uint32_t addr, std::size_t max_len = 256) {
    if (!is_valid_ptr(addr, ram_size)) return {};
    const std::uint32_t base = addr & 0x01FFFFFFu;
    std::string out;
    out.reserve(64);
    for (std::size_t i = 0; i < max_len && base + i < ram_size; ++i) {
        const unsigned char ch = ram[base + i];
        if (ch == 0) break;
        out.push_back(static_cast<char>(ch));
    }
    return out;
}

// 100% identical text normalization to src/sh1_spec.py (normalize_lookup_text)
std::string normalize_lookup_text(const std::string &raw) {
    std::string s;
    s.reserve(raw.size());
    for (std::size_t i = 0; i < raw.size(); ++i) {
        const unsigned char c = static_cast<unsigned char>(raw[i]);
        // Strip %t0, %p1, %b0, %c0, etc.
        if (c == '%' && i + 2 < raw.size()) {
            const char code = raw[i + 1];
            const char arg  = raw[i + 2];
            if ((code == 't' || code == 'p' || code == 'b' || code == 'c') &&
                std::isdigit(static_cast<unsigned char>(arg))) {
                i += 2;
                continue;
            }
            if (code == 'N' && arg >= '0' && arg <= '5') {
                static constexpr const char *kDefaultNames[6] = {
                    "yuri", "alice", "zhuzhen", "margarete", "keith", "halley"
                };
                s += kDefaultNames[arg - '0'];
                i += 2;
                continue;
            }
        }
        // Strip @0..@9 color/control tags
        if (c == '@' && i + 1 < raw.size() && std::isdigit(static_cast<unsigned char>(raw[i + 1]))) {
            i += 1;
            continue;
        }
        if (c == '$' || c == '\r' || c == '\n' || c == '\t') {
            s.push_back(' ');
            continue;
        }
        if (c >= 0x20 && c < 0x7F) {
            s.push_back(static_cast<char>(std::tolower(c)));
        } else {
            s.push_back(' ');
        }
    }
    // Collapse whitespace and trim
    std::string out;
    out.reserve(s.size());
    bool prev_space = true;
    for (char ch : s) {
        if (ch == ' ') {
            if (!prev_space) {
                out.push_back(' ');
                prev_space = true;
            }
        } else {
            out.push_back(ch);
            prev_space = false;
        }
    }
    while (!out.empty() && out.back() == ' ') out.pop_back();
    return out;
}

std::uint64_t fnv1a64(const std::string &s) {
    std::uint64_t h = 14695981039346656037ull;
    for (unsigned char c : s) {
        h ^= c;
        h *= 1099511628211ull;
    }
    return h;
}

std::string to_upper_ascii(std::string s) {
    for (char &c : s) c = static_cast<char>(std::toupper(static_cast<unsigned char>(c)));
    return s;
}

bool check_sh1_elf(const std::uint8_t *ram, std::uint32_t ram_size) {
    static constexpr const char kSig[] = "Changchun";
    if (kSh1SigAddr + sizeof(kSig) > ram_size) return false;
    return std::memcmp(ram + kSh1SigAddr, kSig, sizeof(kSig) - 1) == 0;
}

std::string read_window_text(const std::uint8_t *ram, std::uint32_t ram_size, std::uint32_t win_ptr, std::vector<std::string> *out_lines = nullptr) {
    if (!is_valid_ptr(win_ptr, ram_size)) return {};
    const std::uint16_t status = rd16(ram, ram_size, win_ptr + kWinStatusOff) & 0xFFu;
    if (status == 0u) return {};
    std::uint32_t item = rd32(ram, ram_size, win_ptr + kWinItemTopOff);
    std::string joined;
    int guard = 0;
    while (is_valid_ptr(item, ram_size) && guard++ < 32) {
        const std::uint32_t vt = rd32(ram, ram_size, item + kItemVtableOff);
        const std::uint8_t flags = rd8(ram, ram_size, item + kItemFlagsOff);
        if (vt == kScriptMsgItemVtable || (flags & 0x20u) != 0u) {
            const std::uint32_t tptr = rd32(ram, ram_size, item + kItemTextPtrOff);
            std::string t = read_cstr(ram, ram_size, tptr, 256);
            if (!t.empty()) {
                if (out_lines) out_lines->push_back(t);
                if (!joined.empty()) joined.push_back(' ');
                joined += t;
            }
        }
        const std::uint32_t next = rd32(ram, ram_size, item + kItemNextOff);
        if (next == item) break;
        item = next;
    }
    return joined;
}

#ifdef _WIN32
bool decode_audio_mf(const std::filesystem::path &path,
                     std::vector<std::int16_t> &out_pcm,
                     const std::atomic<std::uint64_t> &cur_gen,
                     std::uint64_t my_gen) {
    out_pcm.clear();
    IMFSourceReader *reader = nullptr;
    HRESULT hr = MFCreateSourceReaderFromURL(path.wstring().c_str(), nullptr, &reader);
    if (FAILED(hr) || !reader) return false;

    IMFMediaType *pcm_type = nullptr;
    hr = MFCreateMediaType(&pcm_type);
    if (SUCCEEDED(hr) && pcm_type) {
        pcm_type->SetGUID(MF_MT_MAJOR_TYPE, MFMediaType_Audio);
        pcm_type->SetGUID(MF_MT_SUBTYPE, MFAudioFormat_PCM);
        pcm_type->SetUINT32(MF_MT_AUDIO_NUM_CHANNELS, 2);
        pcm_type->SetUINT32(MF_MT_AUDIO_SAMPLES_PER_SECOND, kSampleRate);
        pcm_type->SetUINT32(MF_MT_AUDIO_BITS_PER_SAMPLE, 16);
        pcm_type->SetUINT32(MF_MT_AUDIO_BLOCK_ALIGNMENT, 4);
        pcm_type->SetUINT32(MF_MT_AUDIO_AVG_BYTES_PER_SECOND, kSampleRate * 4);
        hr = reader->SetCurrentMediaType(MF_SOURCE_READER_FIRST_AUDIO_STREAM, nullptr, pcm_type);
        pcm_type->Release();
    }
    if (FAILED(hr)) {
        reader->Release();
        return false;
    }
    reader->SetStreamSelection(MF_SOURCE_READER_ALL_STREAMS, FALSE);
    reader->SetStreamSelection(MF_SOURCE_READER_FIRST_AUDIO_STREAM, TRUE);

    out_pcm.reserve(kSampleRate * 2 * 4);  // ~4 seconds initial capacity
    while (cur_gen.load(std::memory_order_acquire) == my_gen) {
        DWORD flags = 0;
        IMFSample *sample = nullptr;
        hr = reader->ReadSample(MF_SOURCE_READER_FIRST_AUDIO_STREAM, 0, nullptr, &flags, nullptr, &sample);
        if (FAILED(hr)) break;
        if (sample) {
            IMFMediaBuffer *buf = nullptr;
            if (SUCCEEDED(sample->ConvertToContiguousBuffer(&buf)) && buf) {
                BYTE *ptr = nullptr;
                DWORD len = 0;
                if (SUCCEEDED(buf->Lock(&ptr, nullptr, &len)) && ptr && len >= 4) {
                    const std::size_t n_samples = len / sizeof(std::int16_t);
                    const std::size_t old_sz = out_pcm.size();
                    out_pcm.resize(old_sz + n_samples);
                    std::memcpy(out_pcm.data() + old_sz, ptr, n_samples * sizeof(std::int16_t));
                    buf->Unlock();
                }
                buf->Release();
            }
            sample->Release();
        }
        if (flags & MF_SOURCE_READERF_ENDOFSTREAM) break;
    }

    reader->Release();
    return cur_gen.load(std::memory_order_acquire) == my_gen && !out_pcm.empty();
}
#endif

struct EngineState {
    std::atomic<bool> initialized{false};
    std::atomic<bool> enabled{true};
    std::atomic<int>  volume_pct{100};
    std::atomic<bool> has_pack{false};
    bool log_enabled = false;
    std::FILE *log_file = nullptr;

    std::filesystem::path voice_root;
    std::unordered_map<std::uint64_t, std::filesystem::path> index_map;

    // Frame tracker state (emulation thread only)
    std::string active_page_sig;
    std::string last_speaker;
    bool page_waited_for_key = false;
    int empty_frames = 0;
    std::uint32_t last_ridx = 0xFFFFFFFFu;

    // Background decoder thread
    std::mutex req_mtx;
    std::condition_variable req_cv;
    bool stop_worker = false;
    std::filesystem::path pending_path;
    std::uint64_t pending_gen = 0;
    bool has_pending = false;
    std::atomic<std::uint64_t> cur_gen{0};
    std::thread worker;

    // Audio playback state (shared with SDL2 audio thread)
    std::mutex audio_mtx;
    std::shared_ptr<const std::vector<std::int16_t>> active_pcm;
    std::size_t play_pos_samples = 0;  // stereo interleaved sample index (frames * 2)
    bool fading_out = false;
    std::size_t fade_rem_frames = 0;
    float duck_gain = 1.0f;

    // Custom BGM replacement state (<game_dir>/mods/music/)
    std::filesystem::path music_root;
    std::unordered_map<std::string, std::filesystem::path> bgm_map;
    std::mutex bgm_mtx;
    std::shared_ptr<const std::vector<std::int16_t>> bgm_pcm;
    std::size_t bgm_pos_samples = 0;
    bool bgm_active = false;
    bool bgm_fading_out = false;
    float bgm_gain = 0.0f;
    int last_bgm_no = -1;
    std::string last_bgm_name;
    std::atomic<std::uint64_t> bgm_gen{0};
    std::thread bgm_loader;

    void load_bgm_index() {
        bgm_map.clear();
        std::error_code ec;
        music_root = voice_root.parent_path() / "music";
        if (!std::filesystem::is_directory(music_root, ec)) return;
        const auto tsv = music_root / "bgm_index.tsv";
        std::ifstream f(tsv, std::ios::binary);
        if (f.is_open()) {
            std::string line;
            while (std::getline(f, line)) {
                while (!line.empty() && (line.back() == '\r' || line.back() == '\n')) line.pop_back();
                if (line.empty() || line[0] == '#') continue;
                const std::size_t tab = line.find('\t');
                if (tab == std::string::npos || tab == 0 || tab + 1 >= line.size()) continue;
                const std::string key = normalize_lookup_text(line.substr(0, tab));
                const std::filesystem::path fp = music_root / line.substr(tab + 1);
                if (std::filesystem::is_regular_file(fp, ec)) {
                    bgm_map[key] = fp;
                }
            }
        }
        log_line("BGM index loaded: " + std::to_string(bgm_map.size()) + " custom track(s) from " + music_root.string());
    }

    const std::filesystem::path *find_bgm_file(int bgm_no, const std::string &bgm_name) {
        if (bgm_map.empty()) {
            std::error_code ec;
            if (!std::filesystem::is_directory(music_root, ec)) return nullptr;
        }
        const std::string num_key = std::to_string(bgm_no);
        auto it = bgm_map.find(num_key);
        if (it != bgm_map.end()) return &it->second;
        if (!bgm_name.empty()) {
            const std::string nk = normalize_lookup_text(bgm_name);
            it = bgm_map.find(nk);
            if (it != bgm_map.end()) return &it->second;
        }
        // Direct filename fallback: mods/music/<bgm_no>.wav or .mp3
        static thread_local std::filesystem::path direct_hit;
        std::error_code ec;
        for (const char *ext : {".wav", ".mp3", ".flac", ".m4a"}) {
            std::filesystem::path cand = music_root / (num_key + ext);
            if (std::filesystem::is_regular_file(cand, ec)) {
                direct_hit = std::move(cand);
                return &direct_hit;
            }
        }
        return nullptr;
    }

    void request_bgm_play(const std::filesystem::path &path) {
        const std::uint64_t g = bgm_gen.fetch_add(1, std::memory_order_acq_rel) + 1;
        {
            std::lock_guard<std::mutex> lk(bgm_mtx);
            bgm_active = true;
            bgm_fading_out = false;
        }
        if (bgm_loader.joinable()) bgm_loader.detach();
        bgm_loader = std::thread([this, path, g]() {
#ifdef _WIN32
            const HRESULT co_hr = CoInitializeEx(nullptr, COINIT_MULTITHREADED);
            const HRESULT mf_hr = MFStartup(MF_VERSION, MFSTARTUP_LITE);
            if (SUCCEEDED(mf_hr)) {
                auto pcm = std::make_shared<std::vector<std::int16_t>>();
                if (decode_audio_mf(path, *pcm, bgm_gen, g)) {
                    if (bgm_gen.load(std::memory_order_acquire) == g) {
                        std::lock_guard<std::mutex> lk(bgm_mtx);
                        bgm_pcm = std::move(pcm);
                        bgm_pos_samples = 0;
                        bgm_fading_out = false;
                        bgm_active = true;
                        log_line("BGM READY: " + path.filename().string() + " (" + std::to_string(bgm_pcm->size() / 2) + " frames)");
                    }
                }
            }
            if (SUCCEEDED(mf_hr)) MFShutdown();
            if (SUCCEEDED(co_hr)) CoUninitialize();
#else
            (void)path; (void)g;
#endif
        });
    }

    void request_bgm_stop() {
        bgm_gen.fetch_add(1, std::memory_order_acq_rel);
        std::lock_guard<std::mutex> lk(bgm_mtx);
        bgm_active = false;
        bgm_fading_out = true;
    }

    void tick_bgm(const std::uint8_t *ram, std::uint32_t ram_size) {
        const int bgm_no = static_cast<int>(rd32(ram, ram_size, kK2CtrlBgmNoAddr));
        const int bgm_stat = static_cast<int>(rd32(ram, ram_size, kK2CtrlBgmStatAddr));
        const std::string bgm_name = read_cstr(ram, ram_size, kK2CtrlBgmNameAddr, 96);

        if (bgm_no != last_bgm_no || bgm_name != last_bgm_name) {
            last_bgm_no = bgm_no;
            last_bgm_name = bgm_name;
            if (bgm_no > 0 || !bgm_name.empty()) {
                log_line("BGM CHANGE no=" + std::to_string(bgm_no) + " stat=" + std::to_string(bgm_stat) + " name=\"" + bgm_name + "\"");
                if (const auto *fp = find_bgm_file(bgm_no, bgm_name)) {
                    log_line("BGM MATCH -> " + fp->filename().string());
                    request_bgm_play(*fp);
                } else {
                    request_bgm_stop();
                }
            } else {
                request_bgm_stop();
            }
        }

        // Mute PS2 sequenced BGM cleanly while a custom Suno track is active (keeps all SFX untouched!)
        bool mute_native = false;
        {
            std::lock_guard<std::mutex> lk(bgm_mtx);
            mute_native = bgm_active;
        }
        if (mute_native && kK2CtrlBgmVolAddr + 4u <= ram_size) {
            std::uint8_t *wram = const_cast<std::uint8_t *>(ram);
            std::memset(wram + kK2CtrlBgmVolAddr, 0, 4);
        }
    }

    void log_line(const std::string &msg) {
        if (!log_enabled) return;
        std::fprintf(stderr, "[sh1_voice] %s\n", msg.c_str());
        if (log_file) {
            std::fprintf(log_file, "[sh1_voice] %s\n", msg.c_str());
            std::fflush(log_file);
        }
    }

    void request_play(const std::filesystem::path &path) {
        const std::uint64_t gen = cur_gen.fetch_add(1, std::memory_order_acq_rel) + 1;
        {
            std::lock_guard<std::mutex> lk(audio_mtx);
            if (active_pcm && play_pos_samples < active_pcm->size()) {
                fading_out = true;
                fade_rem_frames = kFadeOutFrames;
            }
        }
        {
            std::lock_guard<std::mutex> lk(req_mtx);
            pending_path = path;
            pending_gen = gen;
            has_pending = true;
        }
        req_cv.notify_one();
    }

    void request_stop_fade() {
        cur_gen.fetch_add(1, std::memory_order_acq_rel);
        {
            std::lock_guard<std::mutex> lk(req_mtx);
            has_pending = false;
        }
        std::lock_guard<std::mutex> lk(audio_mtx);
        if (active_pcm && play_pos_samples < active_pcm->size() && !fading_out) {
            fading_out = true;
            fade_rem_frames = kFadeOutFrames;
        }
    }

    void worker_loop() {
#ifdef _WIN32
        const HRESULT co_hr = CoInitializeEx(nullptr, COINIT_MULTITHREADED);
        const HRESULT mf_hr = MFStartup(MF_VERSION, MFSTARTUP_LITE);
#endif
        while (true) {
            std::filesystem::path path;
            std::uint64_t gen = 0;
            {
                std::unique_lock<std::mutex> lk(req_mtx);
                req_cv.wait(lk, [&] { return stop_worker || has_pending; });
                if (stop_worker) break;
                path = std::move(pending_path);
                gen = pending_gen;
                has_pending = false;
            }
#ifdef _WIN32
            if (SUCCEEDED(mf_hr)) {
                auto pcm = std::make_shared<std::vector<std::int16_t>>();
                if (decode_audio_mf(path, *pcm, cur_gen, gen)) {
                    if (cur_gen.load(std::memory_order_acquire) == gen) {
                        std::lock_guard<std::mutex> lk(audio_mtx);
                        active_pcm = std::move(pcm);
                        play_pos_samples = 0;
                        fading_out = false;
                        fade_rem_frames = 0;
                    }
                }
            }
#else
            (void)path;
            (void)gen;
#endif
        }
#ifdef _WIN32
        if (SUCCEEDED(mf_hr)) MFShutdown();
        if (SUCCEEDED(co_hr)) CoUninitialize();
#endif
    }

    void load_index() {
        index_map.clear();
        std::error_code ec;
        if (voice_root.empty() || !std::filesystem::is_directory(voice_root, ec)) {
            has_pack.store(false, std::memory_order_release);
            return;
        }
        const auto tsv = voice_root / "voice_index.tsv";
        std::ifstream f(tsv, std::ios::binary);
        if (!f.is_open()) {
            has_pack.store(false, std::memory_order_release);
            return;
        }
        std::string line;
        std::size_t loaded = 0;
        while (std::getline(f, line)) {
            while (!line.empty() && (line.back() == '\r' || line.back() == '\n')) line.pop_back();
            if (line.empty() || line[0] == '#') continue;
            const std::size_t tab = line.find('\t');
            if (tab == std::string::npos || tab == 0 || tab + 1 >= line.size()) continue;
            const std::string key_str = line.substr(0, tab);
            const std::string rel_path = line.substr(tab + 1);
            // Key is either a 16-char hex FNV-1a hash or a raw lookup string
            std::uint64_t h = 0;
            if (key_str.size() == 16 && std::all_of(key_str.begin(), key_str.end(), [](unsigned char c) { return std::isxdigit(c) != 0; })) {
                h = std::strtoull(key_str.c_str(), nullptr, 16);
            } else {
                h = fnv1a64(key_str);
            }
            std::filesystem::path full = voice_root / std::filesystem::path(rel_path);
            if (index_map.find(h) == index_map.end()) {
                index_map.emplace(h, std::move(full));
                ++loaded;
            }
        }
        has_pack.store(loaded > 0, std::memory_order_release);
        std::fprintf(stderr, "[sh1_voice] Loaded %zu voice index keys from %s\n", loaded, tsv.string().c_str());
    }

    const std::filesystem::path *lookup_clip(const std::string &map_name,
                                             const std::string &speaker_norm,
                                             const std::string &full_norm,
                                             const std::string &first_norm,
                                             std::string &matched_tier) const {
        if (index_map.empty() || full_norm.empty()) return nullptr;
        const std::string m = to_upper_ascii(map_name);
        auto try_key = [&](const std::string &k, const char *tier) -> const std::filesystem::path * {
            auto it = index_map.find(fnv1a64(k));
            if (it != index_map.end()) {
                matched_tier = tier;
                return &it->second;
            }
            return nullptr;
        };
        if (!m.empty() && !speaker_norm.empty()) {
            if (auto *p = try_key(m + "|" + speaker_norm + "|" + full_norm, "map|spk|full")) return p;
        }
        if (!m.empty()) {
            if (auto *p = try_key(m + "|" + full_norm, "map|full")) return p;
        }
        if (!m.empty() && !first_norm.empty() && first_norm != full_norm) {
            if (!speaker_norm.empty()) {
                if (auto *p = try_key(m + "|" + speaker_norm + "|" + first_norm, "map|spk|first")) return p;
            }
            if (auto *p = try_key(m + "|" + first_norm, "map|first")) return p;
        }
        if (!speaker_norm.empty()) {
            if (auto *p = try_key(speaker_norm + "|" + full_norm, "spk|full")) return p;
        }
        if (auto *p = try_key(full_norm, "full")) return p;
        return nullptr;
    }
};

EngineState g_state;

}  // namespace

void init(const std::string &voice_dir) {
    if (nocturne::active_ps2_game() != nocturne::Ps2GameProfile::Sh1) return;
    if (g_state.initialized.exchange(true, std::memory_order_acq_rel)) return;

    const char *env_dir = std::getenv("SH1_VOICE_DIR");
    if (env_dir && env_dir[0] != '\0') {
        g_state.voice_root = std::filesystem::path(env_dir);
    } else if (!voice_dir.empty()) {
        g_state.voice_root = std::filesystem::path(voice_dir);
    }

    const char *env_log = std::getenv("SH1_VOICE_LOG");
    g_state.log_enabled = (env_log && env_log[0] != '\0' && env_log[0] != '0');
    if (g_state.log_enabled && !g_state.voice_root.empty()) {
        auto log_path = g_state.voice_root.parent_path() / "sh1_voice.log";
        g_state.log_file = std::fopen(log_path.string().c_str(), "w");
    }

    g_state.load_index();
    g_state.load_bgm_index();
    g_state.stop_worker = false;
    g_state.worker = std::thread([] { g_state.worker_loop(); });
}

void shutdown() {
    if (!g_state.initialized.exchange(false, std::memory_order_acq_rel)) return;
    g_state.cur_gen.fetch_add(1, std::memory_order_acq_rel);
    {
        std::lock_guard<std::mutex> lk(g_state.req_mtx);
        g_state.stop_worker = true;
        g_state.has_pending = false;
    }
    g_state.req_cv.notify_all();
    if (g_state.worker.joinable()) g_state.worker.join();
    {
        std::lock_guard<std::mutex> lk(g_state.audio_mtx);
        g_state.active_pcm.reset();
        g_state.play_pos_samples = 0;
    }
    if (g_state.log_file) {
        std::fclose(g_state.log_file);
        g_state.log_file = nullptr;
    }
}

void set_enabled(bool enabled) {
    const bool prev = g_state.enabled.exchange(enabled, std::memory_order_acq_rel);
    if (prev && !enabled) g_state.request_stop_fade();
}

bool is_enabled() {
    return g_state.enabled.load(std::memory_order_acquire);
}

void set_volume(int percent) {
    g_state.volume_pct.store(std::clamp(percent, 25, 150), std::memory_order_relaxed);
}

int get_volume() {
    return g_state.volume_pct.load(std::memory_order_relaxed);
}

bool has_pack() {
    return g_state.has_pack.load(std::memory_order_acquire);
}

void on_frame(const std::uint8_t *ram, std::uint32_t ram_size) {
    if (!g_state.initialized.load(std::memory_order_acquire)) return;
    if (nocturne::active_ps2_game() != nocturne::Ps2GameProfile::Sh1) return;
    if (!ram || ram_size < 0x00500000u) return;
    if (!g_state.enabled.load(std::memory_order_acquire)) return;
    if (!g_state.log_enabled && !g_state.has_pack.load(std::memory_order_acquire)) return;
    if (!check_sh1_elf(ram, ram_size)) return;

    g_state.tick_bgm(ram, ram_size);

    // 1. Read current map name from CMPS::pUnique (+4 = mps_id)
    std::string map_name;
    const std::uint32_t cmps = rd32(ram, ram_size, kCmpsUniquePtrAddr);
    if (is_valid_ptr(cmps, ram_size)) {
        const std::uint32_t mps_id = rd32(ram, ram_size, cmps + 4u);
        if (mps_id < 504u) {
            const std::uint32_t name_ptr = rd32(ram, ram_size, kCmpsMpsTblAddr + mps_id * 4u);
            map_name = read_cstr(ram, ram_size, name_ptr, 32);
        }
    }

    // 2. Read ScriptObj::Ctrl
    const std::uint32_t scr = rd32(ram, ram_size, kScriptObjCtrlAddr);
    if (!is_valid_ptr(scr, ram_size)) {
        if (!g_state.active_page_sig.empty()) {
            const bool stop_now = g_state.page_waited_for_key;
            g_state.active_page_sig.clear();
            g_state.page_waited_for_key = false;
            if (stop_now) g_state.request_stop_fade();
        }
        return;
    }

    // 3. Read speaker nameplates from BOTH Window 2 (paired with Window 0) and Window 3 (paired with Window 1).
    //    ~30% of SH1 nameplates (and half of EBATTLE.K2S boss dialogue) use Window 3 + Window 1!
    const std::uint32_t win2 = rd32(ram, ram_size, scr + kScrWinCtrlBase + 2u * kScrWinCtrlStride + kScrWinCtrlWinPtrOff);
    const std::uint32_t win3 = rd32(ram, ram_size, scr + kScrWinCtrlBase + 3u * kScrWinCtrlStride + kScrWinCtrlWinPtrOff);
    const std::string spk2 = read_window_text(ram, ram_size, win2);
    const std::string spk3 = read_window_text(ram, ram_size, win3);

    // 4. Inspect _msgw_item ring buffer at current read_idx
    const std::uint32_t qbase = rd32(ram, ram_size, scr + kScrQueueBaseOff);
    const std::uint32_t ridx  = rd32(ram, ram_size, scr + kScrQueueReadIdxOff) & 0xFFu;

    std::vector<std::string> page_lines;
    bool waiting_for_key = false;
    bool clearing_page   = false;
    int  active_text_win = -1;

    if (is_valid_ptr(qbase, ram_size)) {
        const std::uint32_t cur_item = qbase + ridx * kMsgwItemStride;
        const std::uint16_t cur_type = rd16(ram, ram_size, cur_item + 0u);
        const std::int16_t  cur_win  = static_cast<std::int16_t>(rd16(ram, ram_size, cur_item + 4u));

        if (cur_type == 3u) {
            waiting_for_key = true;
        } else if (cur_type == 2u) {
            clearing_page = true;
        } else if (cur_type == 1u && (cur_win == 0 || cur_win == 1)) {
            active_text_win = cur_win;
            // Collect all consecutive text lines of this page from ring buffer!
            for (std::uint32_t k = 0; k < 8u; ++k) {
                const std::uint32_t idx = (ridx + k) & 0xFFu;
                const std::uint32_t it = qbase + idx * kMsgwItemStride;
                const std::uint16_t tp = rd16(ram, ram_size, it + 0u);
                const std::int16_t  wn = static_cast<std::int16_t>(rd16(ram, ram_size, it + 4u));
                if (tp != 1u || wn != cur_win) break;
                const std::uint32_t tptr = rd32(ram, ram_size, it + 16u);
                std::string s = read_cstr(ram, ram_size, tptr, 256);
                if (!s.empty()) page_lines.push_back(std::move(s));
            }
        }
    }

    // 5. Complement/verify with live Window 0 / Window 1 ScriptMsgItems
    std::vector<std::string> win0_lines;
    const std::uint32_t win0 = rd32(ram, ram_size, scr + kScrWinCtrlBase + 0u * kScrWinCtrlStride + kScrWinCtrlWinPtrOff);
    read_window_text(ram, ram_size, win0, &win0_lines);
    if (win0_lines.empty()) {
        const std::uint32_t win1 = rd32(ram, ram_size, scr + kScrWinCtrlBase + 1u * kScrWinCtrlStride + kScrWinCtrlWinPtrOff);
        read_window_text(ram, ram_size, win1, &win0_lines);
        if (!win0_lines.empty() && active_text_win < 0) active_text_win = 1;
    } else if (active_text_win < 0) {
        active_text_win = 0;
    }

    // Pick paired speaker nameplate (win1 <-> win3, win0 <-> win2) with fallback to whichever is open
    const std::string &spk_raw = (active_text_win == 1 && !spk3.empty()) ? spk3 :
                                 (active_text_win == 0 && !spk2.empty()) ? spk2 :
                                 (!spk2.empty() ? spk2 : spk3);
    if (!spk_raw.empty()) {
        g_state.last_speaker = normalize_lookup_text(spk_raw);
    }

    if (clearing_page) {
        if (!g_state.active_page_sig.empty()) {
            // Player-dismissed dialogue boxes (op=92 wait-for-key seen) fade out immediately
            // when the box closes; non-interactive timed cutscene lines finish naturally.
            const bool stop_now = g_state.page_waited_for_key;
            g_state.active_page_sig.clear();
            g_state.page_waited_for_key = false;
            if (stop_now) g_state.request_stop_fade();
        }
        g_state.empty_frames = 0;
        g_state.last_ridx = ridx;
        return;
    }

    if (waiting_for_key && !win0_lines.empty()) {
        // Page is displayed and waiting for player confirmation — keep playing current clip!
        g_state.page_waited_for_key = true;
        g_state.empty_frames = 0;
        g_state.last_ridx = ridx;
        return;
    }

    // Prefer ring-buffer full page if present; otherwise use visible Window 0 lines
    const auto &chosen = !page_lines.empty() ? page_lines : win0_lines;

    if (chosen.empty()) {
        if (++g_state.empty_frames >= 4 && !g_state.active_page_sig.empty()) {
            const bool stop_now = g_state.page_waited_for_key;
            g_state.active_page_sig.clear();
            g_state.last_speaker.clear();
            g_state.page_waited_for_key = false;
            if (stop_now) g_state.request_stop_fade();
        }
        g_state.last_ridx = ridx;
        return;
    }

    g_state.empty_frames = 0;

    // Filter out pure speaker-header lines if one landed in window 0
    std::string joined_raw;
    std::string first_line_norm;
    for (const auto &ln : chosen) {
        const std::string n = normalize_lookup_text(ln);
        if (n.empty()) continue;
        if (first_line_norm.empty()) first_line_norm = n;
        if (!joined_raw.empty()) joined_raw.push_back(' ');
        joined_raw += ln;
    }
    const std::string full_norm = normalize_lookup_text(joined_raw);
    if (full_norm.empty()) {
        g_state.last_ridx = ridx;
        return;
    }

    // Build stable page signature anchored on first line so incremental line-by-line
    // typing in Window 0 does not re-trigger the same page!
    const std::string page_sig = map_name + "|" + g_state.last_speaker + "|" + first_line_norm;
    if (page_sig == g_state.active_page_sig) {
        g_state.last_ridx = ridx;
        return;
    }

    // Also guard against partial-ring-buffer advance within the same page when ridx ticks from line 0 -> line 1 -> line 2
    if (!g_state.active_page_sig.empty() && !win0_lines.empty()) {
        const std::string w0_first = normalize_lookup_text(win0_lines.front());
        const std::string w0_sig = map_name + "|" + g_state.last_speaker + "|" + w0_first;
        if (w0_sig == g_state.active_page_sig) {
            g_state.last_ridx = ridx;
            return;
        }
    }

    g_state.active_page_sig = page_sig;
    g_state.page_waited_for_key = false;
    g_state.last_ridx = ridx;

    std::string tier;
    const auto *clip = g_state.lookup_clip(map_name, g_state.last_speaker, full_norm, first_line_norm, tier);
    if (clip) {
        g_state.log_line("MATCH (" + tier + ") map=" + map_name + " spk=\"" + g_state.last_speaker +
                         "\" text=\"" + full_norm + "\" -> " + clip->filename().string());
        g_state.request_play(*clip);
    } else {
        g_state.log_line("MISS map=" + map_name + " spk=\"" + g_state.last_speaker +
                         "\" text=\"" + full_norm + "\" first=\"" + first_line_norm + "\"");
        g_state.request_stop_fade();
    }
}

void mix(std::int16_t *samples, std::size_t frames, bool muted, float master_gain) {
    if (!samples || frames == 0 || !g_state.initialized.load(std::memory_order_acquire)) return;
    if (nocturne::active_ps2_game() != nocturne::Ps2GameProfile::Sh1) return;

    std::unique_lock<std::mutex> lk(g_state.audio_mtx, std::try_to_lock);
    if (!lk.owns_lock()) return;

    const bool enabled = g_state.enabled.load(std::memory_order_relaxed) && !muted;
    const float v_gain = (static_cast<float>(g_state.volume_pct.load(std::memory_order_relaxed)) / 100.0f) *
                         std::clamp(master_gain, 0.0f, 2.0f);

    const bool has_voice = enabled && g_state.active_pcm && g_state.play_pos_samples + 1 < g_state.active_pcm->size();

    // Grab active custom BGM snapshot without blocking audio thread
    std::shared_ptr<const std::vector<std::int16_t>> bgm_snap;
    bool bgm_want = false;
    if (!muted) {
        std::unique_lock<std::mutex> blk(g_state.bgm_mtx, std::try_to_lock);
        if (blk.owns_lock()) {
            bgm_snap = g_state.bgm_pcm;
            bgm_want = g_state.bgm_active && bgm_snap && bgm_snap->size() >= 2;
        }
    }

    if (!has_voice && !bgm_want && g_state.bgm_gain <= 0.001f && g_state.duck_gain >= 0.999f) {
        g_state.duck_gain = 1.0f;
        g_state.bgm_gain = 0.0f;
        return;
    }

    const std::int16_t *pcm = has_voice ? g_state.active_pcm->data() : nullptr;
    const std::size_t pcm_len = has_voice ? g_state.active_pcm->size() : 0;
    const std::int16_t *bpcm = (bgm_snap && bgm_snap->size() >= 2) ? bgm_snap->data() : nullptr;
    const std::size_t bpcm_len = bpcm ? bgm_snap->size() : 0;
    const float bgm_master = std::clamp(master_gain, 0.0f, 2.0f) * 0.72f;

    for (std::size_t i = 0; i < frames; ++i) {
        float vl = 0.0f, vr = 0.0f;
        bool voice_active_now = false;

        if (pcm && g_state.play_pos_samples + 1 < pcm_len) {
            float env = 1.0f;
            if (g_state.fading_out) {
                if (g_state.fade_rem_frames == 0) {
                    g_state.active_pcm.reset();
                    pcm = nullptr;
                } else {
                    env = static_cast<float>(g_state.fade_rem_frames) / static_cast<float>(kFadeOutFrames);
                    --g_state.fade_rem_frames;
                }
            }
            if (pcm) {
                vl = static_cast<float>(pcm[g_state.play_pos_samples]) * v_gain * env;
                vr = static_cast<float>(pcm[g_state.play_pos_samples + 1]) * v_gain * env;
                g_state.play_pos_samples += 2;
                voice_active_now = true;
                if (g_state.play_pos_samples + 1 >= pcm_len) {
                    g_state.active_pcm.reset();
                    pcm = nullptr;
                }
            }
        }

        // Smooth BGM ducking envelope
        if (voice_active_now) {
            g_state.duck_gain = std::max(kDuckTarget, g_state.duck_gain - kDuckAttackPerFrame);
        } else {
            g_state.duck_gain = std::min(1.0f, g_state.duck_gain + kDuckReleasePerFrame);
        }

        // Custom looping BGM mix (also ducked under AI voices!)
        float bl = 0.0f, br = 0.0f;
        if (bpcm && bpcm_len >= 2) {
            const float step = 1.0f / (0.250f * kSampleRate);
            if (bgm_want) g_state.bgm_gain = std::min(1.0f, g_state.bgm_gain + step);
            else          g_state.bgm_gain = std::max(0.0f, g_state.bgm_gain - step);
            if (g_state.bgm_gain > 0.001f) {
                const float g = g_state.bgm_gain * bgm_master * g_state.duck_gain;
                bl = static_cast<float>(bpcm[g_state.bgm_pos_samples]) * g;
                br = static_cast<float>(bpcm[g_state.bgm_pos_samples + 1]) * g;
                g_state.bgm_pos_samples += 2;
                if (g_state.bgm_pos_samples + 1 >= bpcm_len) g_state.bgm_pos_samples = 0;
            }
        }

        const float gl = static_cast<float>(samples[i * 2]) * g_state.duck_gain + bl + vl;
        const float gr = static_cast<float>(samples[i * 2 + 1]) * g_state.duck_gain + br + vr;

        auto soft_clip = [](float x) -> std::int16_t {
            if (x > 32767.0f) x = 32767.0f;
            else if (x < -32768.0f) x = -32768.0f;
            return static_cast<std::int16_t>(x);
        };
        samples[i * 2]     = soft_clip(gl);
        samples[i * 2 + 1] = soft_clip(gr);
    }
}

}  // namespace sh1_voice
