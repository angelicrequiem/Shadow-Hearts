"""Unit tests verifying Shadow Hearts (2001) text normalization, FNV-1a hashing, PKF decoding, and cast integrity."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.batch_tts import build_batch_jsonl_line
from src.build_cast_config import OFFICIAL_PREBUILT_GENDER
from src.sh1_spec import build_alias_lookup, clean_tts_text, fnv1a64_hex, map_speaker_to_cast, normalize_lookup_text


def test_main_characters_match_dictionary() -> None:
    main_dict = json.loads((ROOT / "config" / "main_characters.json").read_text(encoding="utf-8"))
    cast_cfg = json.loads((ROOT / "config" / "cast.json").read_text(encoding="utf-8"))

    mapping = {
        "yuri": main_dict["voice_casting"]["playable_characters"]["Yuri Hyuga"],
        "alice": main_dict["voice_casting"]["playable_characters"]["Alice Elliot"],
        "zhuzhen": main_dict["voice_casting"]["playable_characters"]["Li Zhuzhen"],
        "margarete": main_dict["voice_casting"]["playable_characters"]["Margarete G. Zelle"],
        "keith": main_dict["voice_casting"]["playable_characters"]["Keith Valentine"],
        "halley": main_dict["voice_casting"]["playable_characters"]["Halley Brancket"],
        "roger": main_dict["voice_casting"]["key_npcs_and_villains"]["Roger Bacon"],
        "albert": main_dict["voice_casting"]["key_npcs_and_villains"]["Albert Simon"],
    }
    for cid, expected in mapping.items():
        assert cid in cast_cfg, f"Missing cast_id {cid}"
        assert cast_cfg[cid]["design"]["prompt"] == expected["voice_direction_prompt"]


def test_normalization_and_hash_parity() -> None:
    raw = "%t0%p1%N0 Yo there. Finally comin' to, huh?$"
    assert normalize_lookup_text(raw) == "yuri yo there. finally comin' to, huh?"
    assert clean_tts_text(["If you're lookin' for the train, $", "it's long gone.$", "$"]) == (
        "If you're lookin' for the train, it's long gone."
    )
    h = fnv1a64_hex("HG_00_0E|yuri|yo there. finally comin' to, huh?")
    assert len(h) == 16 and all(c in "0123456789abcdef" for c in h)


def test_batch_payload_shapes() -> None:
    p1 = build_batch_jsonl_line("HG_00_0E_0000", "Yo there.", "cynical smirk", "voice_abc123")
    assert p1["request"]["generationConfig"]["speechConfig"]["voiceConfig"] == {"voice": "voice_abc123"}
    p2 = build_batch_jsonl_line("HG_00_0E_0000", "Yo there.", "cynical smirk", "Fenrir")
    assert p2["request"]["generationConfig"]["speechConfig"]["voiceConfig"] == {
        "prebuiltVoiceConfig": {"voiceName": "Fenrir"}
    }


def test_cast_gender_parity() -> None:
    cast_cfg = json.loads((ROOT / "config" / "cast.json").read_text(encoding="utf-8"))
    assert "narrator" not in cast_cfg, "narrator must not be in cast.json"
    for cid, spec in cast_cfg.items():
        dg = spec["design"]["gender"].upper()
        pv = spec["prebuilt_voice"]
        pvg = OFFICIAL_PREBUILT_GENDER.get(pv)
        assert pvg is not None, f"Unknown prebuilt voice {pv!r} for {cid}"
        assert dg == pvg or pvg == "NEUTRAL", f"Gender mismatch for {cid}: design={dg} vs prebuilt={pv} ({pvg})"


def test_speaker_mapping_regression() -> None:
    cast_cfg = json.loads((ROOT / "config" / "cast.json").read_text(encoding="utf-8"))
    aliases = build_alias_lookup(cast_cfg)
    cases = [
        ("Hyuga", "TR_06_0N", "colonel_hyuga"),
        ("Wanderer Meiyuan", "CH_00_2E", "meiyuan"),
        ("Robust Japanese Soldier", "KG_01_0E", "npc_jp_soldier_1"),
        ("Rolling Soul (32 year old)", "LO_00_0E", "npc_uk_man_2"),
        ("Female Shopkeeper", "SH_01_0E", "npc_cn_woman_2"),
        ("%N1-faced witch", "VI_01_0E", "alice"),
        ("Voice of Arcane Olga", "PR_00_0E", "arcane_olga"),
        ("Insolent Jean", "JA_06_0E", "npc_uk_youth_m"),
        ("Shy Sophie", "JA_06_0E", "npc_uk_youth"),
        ("Lottery Member No. 02", "PA_00_0E", "lottery_member_f"),
        ("Dull-witted Clerk", "CH_01_0N", "npc_cn_man_2"),
        ("Lost Peddler", "CH_02_0N", "npc_cn_merchant"),
        ("Bird-like Scrap Dealer", "CH_01_0N", "npc_cn_elder_f"),
        ("Weaselly Fish Seller", "CH_02_0N", "npc_cn_elder_f_2"),
        ("Cow-breast Mother", "CH_01_0N", "npc_cn_mother_20s"),
    ]
    for spk, mp, expected in cases:
        got, _ = map_speaker_to_cast(spk, mp, cast_cfg, aliases)
        assert got == expected, f"map_speaker_to_cast({spk!r}, {mp!r}) = {got!r}, expected {expected!r}"


if __name__ == "__main__":
    test_main_characters_match_dictionary()
    test_cast_gender_parity()
    test_speaker_mapping_regression()
    test_normalization_and_hash_parity()
    test_batch_payload_shapes()
    print("All shadow-hearts-voice-pack tests passed!")
