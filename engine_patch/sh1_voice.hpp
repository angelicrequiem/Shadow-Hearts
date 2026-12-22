#pragma once

// Shadow Hearts (2001, SLUS-20347) AI Voice Mod Runtime Engine.
// Strictly scoped to Ps2GameProfile::Sh1; completely inactive for Koudelka, SH2, and SH3.

#include <cstddef>
#include <cstdint>
#include <string>

namespace sh1_voice {

// Initialize voice pack index from <game_dir>/mods/voices (or SH1_VOICE_DIR env override).
void init(const std::string &voice_dir);

// Clean shutdown of background decoder thread and Media Foundation resources.
void shutdown();

// Live settings (thread-safe; persisted in games/sh1/keys.ini and F1 -> Settings -> Audio).
void set_enabled(bool enabled);
bool is_enabled();
void set_volume(int percent);  // 25 .. 150 (default 100)
int get_volume();

// Returns true if a voice pack index was loaded (or voice directory exists).
bool has_pack();

// Called once per vblank (~60 Hz) from the emulation loop with EE RAM base pointer.
void on_frame(const std::uint8_t *ram, std::uint32_t ram_size);

// Called on the SDL2 48 kHz stereo audio thread inside mix_beep().
// Applies smooth BGM ducking and mixes decoded voice PCM on top of `samples`.
void mix(std::int16_t *samples, std::size_t frames, bool muted, float master_gain);

}  // namespace sh1_voice
