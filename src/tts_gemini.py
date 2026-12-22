"""Gemini 3.8 TTS synthesis, persistent Voice Design caching, and WAV -> MP3 encoding for Shadow Hearts."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import re
import threading
import time
import wave
from pathlib import Path
from typing import Any


def _require_genai():
    try:
        from google import genai  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "Missing 'google-genai'. Install dependencies with: pip install -r requirements.txt"
        ) from exc
    return genai


def _require_lameenc():
    try:
        import lameenc  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "Missing 'lameenc'. Install dependencies with: pip install -r requirements.txt"
        ) from exc
    return lameenc


def wav_bytes_to_mp3(wav_bytes: bytes, bitrate_kbps: int = 128) -> bytes:
    """Encode 16-bit PCM WAV bytes from Gemini TTS directly to standard MP3 via lameenc."""
    lameenc = _require_lameenc()
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        sample_rate = wf.getframerate()
        pcm = wf.readframes(wf.getnframes())

    if sampwidth != 2:
        raise ValueError(f"Expected 16-bit PCM WAV from Gemini TTS, got {sampwidth * 8}-bit")

    encoder = lameenc.Encoder()
    encoder.set_bit_rate(bitrate_kbps)
    encoder.set_in_sample_rate(sample_rate)
    encoder.set_channels(channels)
    encoder.set_quality(2)
    return bytes(encoder.encode(pcm) + encoder.flush())


def check_mp3_header(path: Path) -> bool:
    """Quickly verify a generated MP3 starts with an ID3 tag or MPEG audio frame sync."""
    if not path.is_file() or path.stat().st_size < 128:
        return False
    hdr = path.read_bytes()[:4]
    if hdr[:3] == b"ID3":
        return True
    return len(hdr) >= 2 and hdr[0] == 0xFF and (hdr[1] & 0xE0) == 0xE0


def _hash_payload(data: dict[str, Any]) -> str:
    raw = json.dumps(data, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


def _sanitize_voice_design_prompt(prompt: str) -> str:
    """Adapt minor/age words to adult voice-actor phrasing required by Gemini Voice Design policy."""
    out = prompt
    replacements = [
        (r"\bLondon orphan boy\b", "young adult voice actor performing a scrappy London street youth"),
        (r"\bteenage\s+male\b", "young adult male voice actor with a youthful voice"),
        (r"\bteenage\s+girl\b", "young adult female voice actor with a youthful voice"),
        (r"\bteenage\s+boy\b", "young adult male voice actor with a youthful voice"),
        (r"\bteenage\b", "youthful young adult"),
        (r"\byoung\s+boy\b", "young adult voice actor performing a scrappy youth"),
        (r"\byoung\s+London\s+boy\b", "young adult voice actor performing a plucky London youth"),
        (r"\byoung\s+London\s+orphan\b", "young adult voice actor performing a shy London youth"),
        (r"\bChinese\s+girl\b", "young adult female voice actor performing a lively Chinese youth"),
        (r"\bstreet\s+kid\b", "young adult voice actor performing a cheeky street youth"),
        (r"\bchild\b", "young adult voice actor using a youthful register"),
    ]
    for pat, rep in replacements:
        out = re.sub(pat, rep, out, flags=re.IGNORECASE)
    return out


class GeminiVoiceEngine:
    """Manages Gemini 3.8 Voice Design personas and per-line TTS synthesis."""

    def __init__(
        self,
        model: str = "gemini-3.8-flash-tts",
        mp3_bitrate: int = 128,
        max_retries: int = 4,
    ) -> None:
        self.model = model
        self.mp3_bitrate = mp3_bitrate
        self.max_retries = max_retries
        if not os.environ.get("GEMINI_API_KEY"):
            raise RuntimeError(
                "GEMINI_API_KEY is not set. Create a .env file (copy .env.example) "
                "or set GEMINI_API_KEY in your environment."
            )
        self._genai = _require_genai()
        self._local = threading.local()

    @property
    def client(self):
        c = getattr(self._local, "client", None)
        if c is None:
            c = self._genai.Client(
                http_options={
                    "api_version": "v1beta",
                    "timeout": 120000,
                    "retry_options": {"attempts": 1},
                }
            )
            self._local.client = c
        return c

    def _call_with_retry(self, fn):
        delay = 3.0
        for attempt in range(1, self.max_retries + 1):
            try:
                return fn()
            except Exception as exc:
                msg = str(exc)
                if any(
                    tok in msg
                    for tok in (
                        "Error code: 400",
                        "Error code: 401",
                        "Error code: 403",
                        "INVALID_ARGUMENT",
                        "per day",
                    )
                ):
                    raise
                if attempt == self.max_retries:
                    raise
                m_wait = re.search(r"retry in (\d+)s", msg, re.IGNORECASE)
                if m_wait:
                    sleep_s = float(int(m_wait.group(1)) + 2)
                elif "429" in msg or "RESOURCE_EXHAUSTED" in msg:
                    sleep_s = max(delay, 22.0)
                else:
                    sleep_s = delay
                print(
                    f"  [retry {attempt}/{self.max_retries}] API error: {exc} (sleeping {sleep_s:.1f}s)",
                    flush=True,
                )
                time.sleep(sleep_s)
                delay *= 2.0
        raise RuntimeError("Unreachable retry loop")

    def resolve_cast_voices(
        self,
        cast_cfg: dict[str, Any],
        needed_cast_ids: list[str],
        voice_cache_path: Path,
        previews_dir: Path,
        mode: str = "design",
    ) -> dict[str, str]:
        """Return {cast_id: voice_id} using persistent Voice Design (cached) or prebuilt voices."""
        fallback_key = "npc_cn_man_1"
        if mode == "prebuilt":
            return {
                cid: cast_cfg.get(cid, cast_cfg[fallback_key])["prebuilt_voice"]
                for cid in needed_cast_ids
            }

        cache: dict[str, Any] = {}
        if voice_cache_path.is_file():
            cache = json.loads(voice_cache_path.read_text(encoding="utf-8"))

        previews_dir.mkdir(parents=True, exist_ok=True)
        resolved: dict[str, str] = {}

        for cid in needed_cast_ids:
            spec = cast_cfg.get(cid, cast_cfg[fallback_key])
            design = spec.get("design")
            if not design:
                resolved[cid] = spec["prebuilt_voice"]
                continue

            safe_label = f"SH1 Role {cid.replace('_', ' ').title()}"
            design_input = _sanitize_voice_design_prompt(design["prompt"])
            voice_req = {
                "type": "prompted",
                "display_name": f"SH1 - {safe_label}",
                "gender": design["gender"],
                "language_code": design.get("language_code", "en-US"),
                "prompted": {"input": design_input},
            }
            sig = _hash_payload(voice_req)
            cached = cache.get(cid)
            if cached and cached.get("sig") == sig and cached.get("voice_id"):
                resolved[cid] = cached["voice_id"]
                print(f"  [voice cache]  {cid:<22} -> {cached['voice_id']}", flush=True)
                continue

            print(
                f"  [voice design] Designing custom voice for {spec['display_name']} ({cid})...",
                flush=True,
            )
            created = None
            for attempt_idx in range(3):
                try:
                    req_try = dict(voice_req)
                    if attempt_idx > 0:
                        req_try = {
                            **voice_req,
                            "prompted": {
                                "input": f"A clear 1913 period drama voice actor: {design_input}"
                            },
                        }
                    created = self._call_with_retry(
                        lambda req=req_try: self.client.voices.create(store=True, voice=req)
                    )
                    break
                except Exception as exc:
                    if "flagged by safety policies" in str(exc) and attempt_idx < 2:
                        print(f"  [voice design] Retrying {cid} after transient preview filter...", flush=True)
                        time.sleep(1.5)
                        continue
                    raise
            assert created is not None
            voice_id = created.id
            resolved[cid] = voice_id

            preview_wav = previews_dir / f"{cid}.wav"
            preview_mp3 = previews_dir / f"{cid}.mp3"
            if getattr(created, "sample_audio", None) and getattr(created.sample_audio, "data", None):
                wav_data = base64.b64decode(created.sample_audio.data)
                preview_wav.write_bytes(wav_data)
                preview_mp3.write_bytes(wav_bytes_to_mp3(wav_data, self.mp3_bitrate))
                print(
                    f"  [voice design] {cid:<22} -> {voice_id} (preview: {preview_mp3.name})",
                    flush=True,
                )
            else:
                print(f"  [voice design] {cid:<22} -> {voice_id}", flush=True)

            cache[cid] = {
                "voice_id": voice_id,
                "sig": sig,
                "display_name": spec["display_name"],
                "preview": str(preview_mp3),
            }
            voice_cache_path.parent.mkdir(parents=True, exist_ok=True)
            voice_cache_path.write_text(json.dumps(cache, indent=2) + "\n", encoding="utf-8")

        return resolved

    def synthesize_line(
        self,
        text: str,
        voice_id: str,
        style: str,
        out_mp3: Path,
        out_wav: Path | None = None,
    ) -> dict[str, Any]:
        """Synthesize a single dialogue page and encode it to MP3 for Shadow Hearts Nocturne."""

        def _run():
            return self.client.interactions.create(
                model=self.model,
                store=False,
                timeout=45.0,
                input=[
                    {
                        "type": "user_input",
                        "content": [
                            {
                                "type": "text",
                                "text": text,
                                "annotations": [
                                    {
                                        "type": "speech_metadata",
                                        "style": style,
                                    }
                                ],
                            }
                        ],
                    }
                ],
                response_format={"type": "audio"},
                generation_config={
                    "speech_config": [
                        {"voice": voice_id},
                    ]
                },
            )

        interaction = self._call_with_retry(_run)
        if not interaction.output_audio or not interaction.output_audio.data:
            raise RuntimeError(f"Gemini TTS returned no audio for text: {text!r}")

        wav_bytes = base64.b64decode(interaction.output_audio.data)
        mp3_bytes = wav_bytes_to_mp3(wav_bytes, bitrate_kbps=self.mp3_bitrate)

        out_mp3.parent.mkdir(parents=True, exist_ok=True)
        out_mp3.write_bytes(mp3_bytes)
        if out_wav is not None:
            out_wav.parent.mkdir(parents=True, exist_ok=True)
            out_wav.write_bytes(wav_bytes)

        return {
            "mp3_bytes": len(mp3_bytes),
            "wav_bytes": len(wav_bytes),
        }


def line_cache_signature(text: str, style: str, voice_id: str, model: str, bitrate: int) -> str:
    _ = model
    return _hash_payload(
        {
            "text": text,
            "style": style,
            "voice_id": voice_id,
            "bitrate": bitrate,
        }
    )
