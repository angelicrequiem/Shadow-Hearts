"""Idempotent patcher & rebuilder that installs the SH1 AI Voice Mod engine into Shadow Hearts: Nocturne.

Re-run this script anytime Shadow Hearts: Nocturne updates overwrite engine/nfg_ps2.exe or host/*.cpp.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

PACK_ROOT = Path(__file__).resolve().parent.parent
ENGINE_PATCH_DIR = PACK_ROOT / "engine_patch"
DEFAULT_NOCTURNE_DIR = Path(r"C:\Recomp Library\shadow-hearts-nocturne")


def patch_file(root: Path, rel: str, replacements: list[tuple[str, str]]) -> bool:
    p = root / rel
    raw = p.read_text(encoding="utf-8")
    crlf = "\r\n" in raw
    txt = raw.replace("\r\n", "\n")
    orig = txt
    for old, new in replacements:
        if new in txt:
            print(f"  [ok/already] {rel}")
            continue
        if old not in txt:
            raise RuntimeError(f"Anchor not found in {rel}:\n{old}")
        cnt = txt.count(old)
        if cnt != 1:
            raise RuntimeError(f"Anchor matched {cnt} times in {rel}:\n{old}")
        txt = txt.replace(old, new, 1)
    if txt != orig:
        out = txt.replace("\n", "\r\n") if crlf else txt
        p.write_text(out, encoding="utf-8")
        print(f"  [patched]    {rel}")
        return True
    return False


def apply_patches(nocturne_dir: Path) -> None:
    print(f"Applying SH1 Voice Mod engine patch to {nocturne_dir}...")
    for fn in ("sh1_voice.hpp", "sh1_voice.cpp"):
        shutil.copy2(ENGINE_PATCH_DIR / fn, nocturne_dir / "host" / fn)
        print(f"  [copied]     host/{fn}")

    # 1. CMakeLists.txt (nfg_ps2 target only)
    patch_file(nocturne_dir, "CMakeLists.txt", [
        (
            "            host/debug_hud.cpp\n            ${NOCTURNE_FMV_PLAYER_SRC})",
            "            host/debug_hud.cpp\n            host/sh1_voice.cpp\n            ${NOCTURNE_FMV_PLAYER_SRC})",
        ),
    ])

    # 2. host/keymap.hpp
    patch_file(nocturne_dir, "host/keymap.hpp", [
        (
            "    int bgm_volume = 100;      // 0 .. 100 (SPU2 Core 0 music/voices)\n"
            "    int sfx_volume = 100;      // 0 .. 100 (SPU2 Core 1 sound effects)",
            "    int bgm_volume = 100;      // 0 .. 100 (SPU2 Core 0 music/voices)\n"
            "    int sfx_volume = 100;      // 0 .. 100 (SPU2 Core 1 sound effects)\n"
            "    int voice_mod = 1;         // SH1 AI Voice Mod: 1 = on, 0 = off\n"
            "    int voice_volume = 100;    // SH1 AI Voice Mod volume: 25 .. 150",
        ),
    ])

    # 3. host/keymap.cpp
    patch_file(nocturne_dir, "host/keymap.cpp", [
        (
            '        if (name == "bgmvolume") { config.bgm_volume = std::clamp(std::atoi(value.c_str()), 0, 100); continue; }\n'
            '        if (name == "sfxvolume") { config.sfx_volume = std::clamp(std::atoi(value.c_str()), 0, 100); continue; }',
            '        if (name == "bgmvolume") { config.bgm_volume = std::clamp(std::atoi(value.c_str()), 0, 100); continue; }\n'
            '        if (name == "sfxvolume") { config.sfx_volume = std::clamp(std::atoi(value.c_str()), 0, 100); continue; }\n'
            '        if (name == "voicemod") {\n'
            '            const std::string v = squash(value);\n'
            '            config.voice_mod = (v == "off" || v == "no" || v == "0" || v == "false") ? 0 : 1;\n'
            '            continue;\n'
            '        }\n'
            '        if (name == "voicevolume") { config.voice_volume = std::clamp(std::atoi(value.c_str()), 25, 150); continue; }',
        ),
    ])

    # 4. host/quickmenu.hpp
    patch_file(nocturne_dir, "host/quickmenu.hpp", [
        (
            "    master_volume, volume_boost, mute, audio_device, audio_stretch, chime_volume, bgm_volume, sfx_volume,",
            "    master_volume, volume_boost, mute, audio_device, audio_stretch, chime_volume, bgm_volume, sfx_volume, voice_mod, voice_volume,",
        ),
        (
            "    int bgm_volume = 100;\n    int sfx_volume = 100;",
            "    int bgm_volume = 100;\n    int sfx_volume = 100;\n    bool voice_mod = true;\n    int voice_volume = 100;",
        ),
    ])

    # 5. host/quickmenu.cpp
    patch_file(nocturne_dir, "host/quickmenu.cpp", [
        (
            "// Settings > Audio Tab (8 items + Back = 9)\n"
            "constexpr int kAudEntries = 9;\n"
            "constexpr Command kAudCmds[kAudEntries] = {\n"
            "    Command::master_volume, Command::volume_boost, Command::mute, Command::audio_device, Command::audio_stretch, Command::chime_volume,\n"
            "    Command::bgm_volume, Command::sfx_volume, Command::none\n"
            "};",
            "// Settings > Audio Tab (10 items + Back = 11 on PS2; 9 on PS1)\n"
            "constexpr int kAudEntries = 11;\n"
            "constexpr Command kAudCmds[kAudEntries] = {\n"
            "    Command::master_volume, Command::volume_boost, Command::mute, Command::audio_device, Command::audio_stretch, Command::chime_volume,\n"
            "    Command::bgm_volume, Command::sfx_volume, Command::voice_mod, Command::voice_volume, Command::none\n"
            "};",
        ),
        (
            "        if (!supports_ring_hud && (arr[i] == Command::ring_hud || arr[i] == Command::strict_ring)) continue;\n        ++n;",
            "        if (!supports_ring_hud && (arr[i] == Command::ring_hud || arr[i] == Command::strict_ring)) continue;\n"
            "        if (prof == ConsoleProfile::ps1 && (arr[i] == Command::voice_mod || arr[i] == Command::voice_volume)) continue;\n        ++n;",
        ),
        (
            "        if (!supports_ring_hud && (arr[i] == Command::ring_hud || arr[i] == Command::strict_ring)) continue;\n        if (k++ == idx) return arr[i];",
            "        if (!supports_ring_hud && (arr[i] == Command::ring_hud || arr[i] == Command::strict_ring)) continue;\n"
            "        if (prof == ConsoleProfile::ps1 && (arr[i] == Command::voice_mod || arr[i] == Command::voice_volume)) continue;\n        if (k++ == idx) return arr[i];",
        ),
        (
            "    case Command::chime_volume: case Command::bgm_volume: case Command::sfx_volume:",
            "    case Command::chime_volume: case Command::bgm_volume: case Command::sfx_volume: case Command::voice_mod: case Command::voice_volume:",
        ),
        (
            '        case Command::sfx_volume:\n'
            '            r.label = is_ps1 ? "SFX / SPU1 Voice Volume" : "Sound Effects (SPU2 Core 1)";\n'
            '            r.kind = WidgetKind::slider;\n'
            '            r.slider_ratio = static_cast<float>(v.sfx_volume) / 100.0f;\n'
            '            r.value = std::to_string(v.sfx_volume) + "%";\n'
            '            r.help = is_ps1 ? "Independent volume control for PS1 SPU1 sound effects and menu audio."\n'
            '                            : "Independent volume control for Judgment Ring hits, spells, and menu SFX.";\n'
            '            return r;',
            '        case Command::sfx_volume:\n'
            '            r.label = is_ps1 ? "SFX / SPU1 Voice Volume" : "Sound Effects (SPU2 Core 1)";\n'
            '            r.kind = WidgetKind::slider;\n'
            '            r.slider_ratio = static_cast<float>(v.sfx_volume) / 100.0f;\n'
            '            r.value = std::to_string(v.sfx_volume) + "%";\n'
            '            r.help = is_ps1 ? "Independent volume control for PS1 SPU1 sound effects and menu audio."\n'
            '                            : "Independent volume control for Judgment Ring hits, spells, and menu SFX.";\n'
            '            return r;\n'
            '        case Command::voice_mod:\n'
            '            r.label = "Voice Mod (SH1)";\n'
            '            r.kind = WidgetKind::toggle;\n'
            '            r.toggle_on = v.voice_mod;\n'
            '            r.help = "Enables AI voice acting clips from games/sh1/mods/voices/ with automatic BGM ducking.";\n'
            '            return r;\n'
            '        case Command::voice_volume:\n'
            '            r.label = "Voice Mod Volume";\n'
            '            r.kind = WidgetKind::slider;\n'
            '            r.slider_ratio = std::clamp(static_cast<float>(v.voice_volume - 25) / 125.0f, 0.0f, 1.0f);\n'
            '            r.value = std::to_string(v.voice_volume) + "%";\n'
            '            r.help = "Playback volume for Shadow Hearts AI voice clips (25% to 150%).";\n'
            '            return r;',
        ),
    ])

    # 6. host/window.cpp
    patch_file(nocturne_dir, "host/window.cpp", [
        (
            '#include "turbo_load.hpp"',
            '#include "turbo_load.hpp"\n#include "sh1_voice.hpp"',
        ),
        (
            "    g_bgm_vol = std::clamp(config.bgm_volume, 0, 100);\n"
            "    g_sfx_vol = std::clamp(config.sfx_volume, 0, 100);",
            "    g_bgm_vol = std::clamp(config.bgm_volume, 0, 100);\n"
            "    g_sfx_vol = std::clamp(config.sfx_volume, 0, 100);\n"
            "    sh1_voice::set_enabled(config.voice_mod != 0);\n"
            "    sh1_voice::set_volume(std::clamp(config.voice_volume, 25, 150));",
        ),
        (
            "        v.bgm_volume = g_bgm_vol;\n        v.sfx_volume = g_sfx_vol;",
            "        v.bgm_volume = g_bgm_vol;\n        v.sfx_volume = g_sfx_vol;\n"
            "        v.voice_mod = sh1_voice::is_enabled();\n        v.voice_volume = sh1_voice::get_volume();",
        ),
        (
            "            for (auto &t : toasts) {\n"
            "                if (g_mod_toast_pending.size() < 8) {\n"
            "                    g_mod_toast_pending.push_back(std::move(t));\n"
            "                    g_mod_toast_has_pending.store(true, std::memory_order_release);\n"
            "                }\n"
            "            }\n"
            "        }\n"
            "        if (g_cheat_engine.active_cheat_count() > 0) {",
            "            for (auto &t : toasts) {\n"
            "                if (g_mod_toast_pending.size() < 8) {\n"
            "                    g_mod_toast_pending.push_back(std::move(t));\n"
            "                    g_mod_toast_has_pending.store(true, std::memory_order_release);\n"
            "                }\n"
            "            }\n"
            "        }\n"
            "        sh1_voice::on_frame(ps2::g_ram, ps2::kRamSize);\n"
            "        if (g_cheat_engine.active_cheat_count() > 0) {",
        ),
        (
            '    case Command::sfx_volume:\n'
            '        g_sfx_vol = std::clamp(g_sfx_vol + step * 5, 0, 100);\n'
            '        g_keys.sfx_volume = g_sfx_vol;\n'
            '        apply_audio_settings();\n'
            '        save_setting("sfx_volume", std::to_string(g_sfx_vol), "sound effects volume");\n'
            '        break;',
            '    case Command::sfx_volume:\n'
            '        g_sfx_vol = std::clamp(g_sfx_vol + step * 5, 0, 100);\n'
            '        g_keys.sfx_volume = g_sfx_vol;\n'
            '        apply_audio_settings();\n'
            '        save_setting("sfx_volume", std::to_string(g_sfx_vol), "sound effects volume");\n'
            '        break;\n'
            '    case Command::voice_mod: {\n'
            '        const bool on = !sh1_voice::is_enabled();\n'
            '        sh1_voice::set_enabled(on);\n'
            '        g_keys.voice_mod = on ? 1 : 0;\n'
            '        save_setting("voice_mod", on ? "on" : "off", "SH1 voice mod");\n'
            '        break;\n'
            '    }\n'
            '    case Command::voice_volume: {\n'
            '        const int nv = std::clamp(sh1_voice::get_volume() + step * 5, 25, 150);\n'
            '        sh1_voice::set_volume(nv);\n'
            '        g_keys.voice_volume = nv;\n'
            '        save_setting("voice_volume", std::to_string(nv), "SH1 voice mod volume");\n'
            '        break;\n'
            '    }',
        ),
        (
            "    g_ui_chimes.mix(samples, frames);\n}",
            "    sh1_voice::mix(samples, frames, g_muted, static_cast<float>(g_master_vol) / 100.0f);\n    g_ui_chimes.mix(samples, frames);\n}",
        ),
        (
            '        g_achievements.load(ps2::quick_folder("achievements.json"));\n    }',
            '        g_achievements.load(ps2::quick_folder("achievements.json"));\n    }\n    sh1_voice::init(ps2::quick_folder("mods/voices"));',
        ),
        (
            "        fmvplayer::shutdown();\n        g_achievements.flush();",
            "        sh1_voice::shutdown();\n        fmvplayer::shutdown();\n        g_achievements.flush();",
        ),
        (
            "    finish_audio();\n#ifdef __APPLE__\n    destroy_metal_view();\n#endif\n    if (g_card.state.load() == 0)",
            "    sh1_voice::shutdown();\n    finish_audio();\n#ifdef __APPLE__\n    destroy_metal_view();\n#endif\n    if (g_card.state.load() == 0)",
        ),
    ])


def build_and_deploy(nocturne_dir: Path) -> None:
    exe_dst = nocturne_dir / "engine" / "nfg_ps2.exe"
    exe_bak = nocturne_dir / "engine" / "nfg_ps2.exe.orig"
    if exe_dst.is_file():
        shutil.copy2(exe_dst, exe_bak)
        print(f"Backed up current nfg_ps2.exe -> {exe_bak.name}")

    cmd = [
        "powershell",
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-Command",
        f'Set-Location "{nocturne_dir}"; . .\\tools\\portable\\env.ps1; ninja -C build/engine nfg_ps2',
    ]
    print("Building nfg_ps2.exe with portable Clang + Ninja...", flush=True)
    res = subprocess.run(cmd, check=False)
    if res.returncode != 0:
        raise SystemExit(f"Build failed with exit code {res.returncode}")

    exe_built = nocturne_dir / "build" / "engine" / "nfg_ps2.exe"
    shutil.copy2(exe_built, exe_dst)
    print(f"Deployed rebuilt nfg_ps2.exe ({exe_dst.stat().st_size:,} bytes) -> {exe_dst}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Re-apply SH1 AI Voice Mod to Shadow Hearts: Nocturne")
    ap.add_argument("--nocturne-dir", default=str(DEFAULT_NOCTURNE_DIR))
    ap.add_argument("--patch-only", action="store_true")
    args = ap.parse_args()
    ndir = Path(args.nocturne_dir)
    apply_patches(ndir)
    if not args.patch_only:
        build_and_deploy(ndir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
