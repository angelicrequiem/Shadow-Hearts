"""Shadow Hearts (2001, SLUS-20347) PKFINFO/MPS/K2S dialogue extractor and lookup hash spec."""

from __future__ import annotations

import collections
import re
import struct
from pathlib import Path
from typing import Any

PKF_ALPHA = ".0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ_"

PARTY_DEFAULTS = {
    "%N0": "Yuri",
    "%N1": "Alice",
    "%N2": "Zhuzhen",
    "%N3": "Margarete",
    "%N4": "Keith",
    "%N5": "Halley",
}

# Regional map prefixes for smart default NPC casting (when no named speaker matches)
ASIA_PREFIXES = {"TT", "HG", "CH", "HT", "TR", "MK", "SH", "TS", "ZH", "ZA", "ZB", "ZC", "KL", "KG"}
UK_PREFIXES = {"LO", "HA", "JA", "NM", "AN", "TM"}
EU_PREFIXES = {"PA", "PR", "VI", "LA", "LB", "LC", "LD", "GH", "WE"}

# Non-spoken pure UI / chest / tutorial patterns
SKIP_PATTERNS = [
    re.compile(r"^you(?:'ve| have)\s+received\b", re.IGNORECASE),
    re.compile(r"^obtained\b", re.IGNORECASE),
    re.compile(r"^the treasure chest is empty\.?$", re.IGNORECASE),
    re.compile(r"^do you want to save", re.IGNORECASE),
    re.compile(r"^save your progress", re.IGNORECASE),
    re.compile(r"^press the\s+button\b", re.IGNORECASE),
    re.compile(r'^"(?:normal|technical|blind|tight|fake|reverse|high|low)\s+ring"', re.IGNORECASE),
    re.compile(r"^neameeto escape point", re.IGNORECASE),
    re.compile(r"^use this yellow point to escape", re.IGNORECASE),
    re.compile(r"^jump\s*fail", re.IGNORECASE),
    re.compile(r"^test\s*even", re.IGNORECASE),
    re.compile(r"^(?:yes|no)\.?\s*(?:yes|no)\.?$", re.IGNORECASE),
    re.compile(r"^s\d+e\d+", re.IGNORECASE),  # Ring geometry strings like S40E120...
    re.compile(r"^\*{2,}.*\*{2,}$"),  # Placeholder strings like *****Empty*****
    re.compile(r"^message (?:when|after|for)\b", re.IGNORECASE),  # Dev placeholder strings in GY_00/GY_01
    re.compile(r"^the (?:fire )?seal of ", re.IGNORECASE),
    re.compile(r"^the grave has increased in size", re.IGNORECASE),
    re.compile(r"^to break this seal and obtain the soul", re.IGNORECASE),
    re.compile(r"^(?:a feeling of |a desire to |a traitorous impulse|a destructive urge|a violent impulse|a killer's instinct|an accursed feeling|sorrow overcomes you)", re.IGNORECASE),
    re.compile(r'^"equipping of souls"', re.IGNORECASE),
    re.compile(r"^the sunset is just as you remember", re.IGNORECASE),
    re.compile(r"^the gate is (?:tightly shut|sturdily locked)", re.IGNORECASE),
    re.compile(r"^from the seal of the grave", re.IGNORECASE),
    re.compile(r"^that's (?:exactly|definitely) what's carved", re.IGNORECASE),
    re.compile(r"^it looks faint, but there seems to be a name carved", re.IGNORECASE),
    re.compile(r"^(?:rest in peace,|atman, rest in peace)", re.IGNORECASE),
    re.compile(r"^(?:fight the fusion monster\?|go back\?|all recover)$", re.IGNORECASE),
]

# Non-spoken object/sign/UI speaker labels that should never be voiced
NON_SPOKEN_SPEAKERS = {
    "dirty poster",
    "notice",
    "east gate",
    "mapjump etc.",
}

# Explicit named speaker -> cast_id overrides beyond direct aliases in cast.json
EXTRA_SPEAKER_MAP = {
    "private mishima": "npc_jp_soldier_1",
    "private fujii": "npc_jp_soldier_2",
    "japanese soldier": "npc_jp_soldier_1",
    "robust japanese soldier": "npc_jp_soldier_1",
    "soldier": "npc_jp_soldier_1",
    "soldier's voice": "npc_jp_soldier_1",
    "unit commander": "npc_jp_soldier_1",
    "imperial soldier": "npc_jp_soldier_2",
    "courier subordinate": "npc_cn_sailor",
    "smuggler": "npc_cn_sailor",
    "dull-witted clerk": "npc_cn_man_2",
    "lost peddler": "npc_cn_merchant",
    "fidgety, pot-bellied man": "npc_cn_sailor",
    "bird-like scrap dealer": "npc_cn_elder_f",
    "weaselly fish seller": "npc_cn_elder_f_2",
    "cow-breast mother": "npc_cn_mother_20s",
    "man with turtle": "npc_cn_man_1",
    "man with dog": "npc_cn_man_2",
    "unemployed man": "npc_cn_man_2",
    "fish-drying woman": "npc_cn_woman_1",
    "female shopkeeper": "npc_cn_woman_2",
    "female voice": "sea_mother",
    "old innkeeper": "npc_cn_elder_m",
    "cowardly chen": "npc_cn_man_2",
    "vacant-eyed old man": "npc_cn_elder_m",
    "yen yen's older brother": "npc_cn_youth",
    "yen yen": "npc_cn_youth_f",
    "little mika": "npc_cn_youth_f",
    "busy hachi": "npc_cn_youth",
    "innkeeper's son's son": "npc_cn_youth",
    "gossiping faye": "npc_cn_woman_1",
    "disappointed sachi": "npc_cn_woman_1",
    "dissatisfied fumi": "npc_cn_woman_2",
    "sleepless liline": "npc_cn_woman_2",
    "letter from qiuhua": "qiuhua",
    "doyle letter": "father_doyle",
    "father elliot": "npc_uk_man_2",
    "cowardly ido": "npc_eu_man_2",
    "guard ladaha": "npc_eu_guard",
    "guard homas": "npc_eu_guard",
    "guard a": "npc_eu_guard",
    "guard b": "npc_eu_guard",
    "unconcerned lewis": "npc_eu_man_1",
    "pessimistic chad": "npc_eu_man_2",
    "peddler rosa": "npc_eu_woman_2",
    "compromising mary": "npc_eu_woman_1",
    "honey, or mary": "npc_eu_woman_1",
    "indignant mary": "npc_eu_woman_1",
    "newlywed jane": "npc_eu_woman_1",
    "that female voice": "npc_eu_woman_1",
    "young female voice": "npc_eu_woman_1",
    "captive mother's voice": "npc_eu_woman_2",
    "cursed doll laura": "yellow_eyed_child",
    "spooky child's voice": "yellow_eyed_child",
    "alice in the mirror": "alice",
    "alice-faced witch": "alice",
    "keith-like invisible man": "keith",
    "voice of albert": "albert",
    "voice of bacon": "albert",
    "voice of arcane olga": "arcane_olga",
    "voice of joshua": "joshua",
    "insolent jean": "npc_uk_youth_m",
    "pot-lover macken": "npc_uk_youth_m",
    "unreliable wayne": "npc_uk_youth_m",
    "liar ronny": "npc_uk_youth_m",
    "boy's voice": "npc_uk_youth_m",
    "runny-nosed kid": "npc_uk_youth_m",
    "shy sophie": "npc_uk_youth",
    "precocious nikki": "npc_uk_youth",
    "kindhearted moll": "npc_uk_woman_1",
    "man in black": "npc_uk_man_2",
    "knowledgable carl": "npc_uk_man_2",
    "rolling soul (32 year old)": "npc_uk_man_2",
    "wrinkled jim": "npc_uk_elder_m",
    "darling, or john": "npc_eu_man_1",
    "upset john": "npc_eu_man_2",
    "tiny": "tiny",
    "strange creature": "npc_spooky_spirit",
    "girl's voice": "nina",
    "dehuai inside master xiaofang": "dehuai",
    "lottery member no. 02": "lottery_member_f",
    "lottery member no. 06": "lottery_member_f",
    "lottery member no. 11": "master_xiaofang",
    "member no. 11": "master_xiaofang",
    "??": "li_li",
}


def decode_pkf_name(b8: bytes) -> str:
    h0, h1, h2, h3 = struct.unpack(">HHHH", b8)
    tops = (h0 % 40, (h0 // 40) % 40, (h0 // 1600) % 40)
    out: list[str] = []
    for t, l in zip(tops, (h1, h2, h3)):
        val = (t << 16) | l
        for div in (1, 40, 1600, 64000):
            d = (val // div) % 40
            out.append(PKF_ALPHA[d - 1] if d > 0 else "\x00")
    return "".join(out).rstrip("\x00")


def normalize_lookup_text(raw: str) -> str:
    """100% byte-for-byte identical normalization to host/sh1_voice.cpp::normalize_lookup_text."""
    out_chars: list[str] = []
    i = 0
    n = len(raw)
    while i < n:
        c = raw[i]
        if c == "%" and i + 2 < n:
            code = raw[i + 1]
            arg = raw[i + 2]
            if code in ("t", "p", "b", "c") and arg.isdigit():
                i += 3
                continue
            if code == "N" and "0" <= arg <= "5":
                names = ("yuri", "alice", "zhuzhen", "margarete", "keith", "halley")
                out_chars.append(names[ord(arg) - ord("0")])
                i += 3
                continue
        if c == "@" and i + 1 < n and raw[i + 1].isdigit():
            i += 2
            continue
        if c in ("$", "\r", "\n", "\t"):
            out_chars.append(" ")
            i += 1
            continue
        oc = ord(c)
        if 0x20 <= oc < 0x7F:
            out_chars.append(c.lower())
        else:
            out_chars.append(" ")
        i += 1
    collapsed = " ".join("".join(out_chars).split())
    return collapsed


def fnv1a64(s: str) -> int:
    h = 14695981039346656037
    for b in s.encode("utf-8", errors="ignore"):
        h ^= b
        h = (h * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return h


def fnv1a64_hex(s: str) -> str:
    return f"{fnv1a64(s):016x}"


def clean_tts_text(raw_lines: list[str]) -> str:
    """Turn raw SH1 script lines into clean natural spoken English for Gemini 3.8 TTS."""
    # Join lines preserving intra-word spacing (SH1 puts trailing space on wrapped lines)
    parts: list[str] = []
    for ln in raw_lines:
        s = ln
        # Strip %t0, %p1, %b0, %c0, @0..@9 tags
        s = re.sub(r"%[tpbc]\d", "", s)
        s = re.sub(r"@\d", "", s)
        for tok, name in PARTY_DEFAULTS.items():
            s = s.replace(tok, name)
        s = s.replace("$", "")
        s = s.replace("`", "'")
        s = s.replace("%%", "%")
        s = s.replace("\r", " ").replace("\n", " ")
        # Replace non-ASCII garble/control icons
        s = "".join(ch if 0x20 <= ord(ch) < 0x7F else " " for ch in s)
        if not s.strip():
            continue
        if parts:
            if not parts[-1].endswith(" ") and not s.startswith((" ", ".", ",", "!", "?", ";", ":", "'")):
                parts.append(" ")
        parts.append(s)
    text = re.sub(r"\s+", " ", "".join(parts)).strip()
    # Fix stray space before punctuation
    text = re.sub(r"\s+([.,!?;:])", r"\1", text)
    return text


def clean_speaker_label(raw: str) -> str:
    s = raw
    if "%p1" in s:
        s = s.split("%p1", 1)[1]
    s = re.sub(r"%[tpbc]\d", "", s)
    s = re.sub(r"@\d", "", s)
    s = s.replace("$", "").strip()
    s = "".join(ch if 0x20 <= ord(ch) < 0x7F else "" for ch in s).strip()
    return s


def should_skip_page(tts_text: str, raw_joined: str, has_speaker: bool) -> tuple[bool, str | None]:
    if not tts_text:
        return True, "empty"
    if "%s" in raw_joined or "%d" in raw_joined or "%2d" in raw_joined or "%5d" in raw_joined or "%6d" in raw_joined:
        return True, "format_template"
    if "%p0" in raw_joined or "%p5" in raw_joined:
        return True, "shop_or_ui_table"
    # Pure punctuation / ellipses / single symbol (e.g. "...", "?", "!?")
    if not re.search(r"[A-Za-z]", tts_text):
        return True, "non_lexical_punctuation"
    for pat in SKIP_PATTERNS:
        if pat.search(tts_text):
            return True, "ui_or_system"
    # Pure environmental inspection text without speaker (chest/door/locked/empty)
    if not has_speaker:
        low = tts_text.lower()
        if any(
            low.startswith(p)
            for p in (
                "it seems to be locked",
                "the door is locked",
                "the gate is sealed",
                "the door of the",
                "it's locked",
                "this door is locked",
                "there is nothing",
                "nothing unusual",
            )
        ):
            return True, "env_inspect_no_speaker"
    return False, None


def load_pkf_entries(disc_dir: Path) -> tuple[list[tuple[str, int, int]], tuple[int, int] | None]:
    """Return (list of (mps_name, byte_off, size), ebattle_k2s_(byte_off, size))."""
    tbl = (disc_dir / "PKFINFO.TBL").read_bytes()
    n_entries = (len(tbl) - 16) // 16
    entries = [
        (i, decode_pkf_name(tbl[16 + i * 16 : 24 + i * 16]), *struct.unpack_from("<II", tbl, 24 + i * 16))
        for i in range(n_entries)
    ]

    # Locate COMMON and MPS directory spans from root directory entries
    dir_starts: dict[str, int] = {}
    root_dirs: list[tuple[int, str]] = []
    for idx, name, v1, v2 in entries[:15]:
        if v2 & 0x80000000:
            start_idx = (v2 & 0x7FFFFFFF) // 16
            dir_starts[name] = start_idx
            root_dirs.append((start_idx, name))
    root_dirs.sort()

    def span_for(dir_name: str) -> tuple[int, int]:
        st = dir_starts[dir_name]
        nxt = n_entries
        for s_idx, _ in root_dirs:
            if s_idx > st:
                nxt = s_idx
                break
        return st, nxt

    c_st, c_en = span_for("COMMON")
    ebattle = None
    for _, nm, v1, v2 in entries[c_st:c_en]:
        if nm == "EBATTLE.K2S":
            ebattle = (v1 * 16, v2)
            break

    m_st, m_en = span_for("MPS")
    mps_list = [(nm, v1 * 16, v2) for _, nm, v1, v2 in entries[m_st:m_en] if nm.endswith(".MPS")]
    return mps_list, ebattle


def parse_shscript_dialogue(map_stem: str, data: bytes) -> list[dict[str, Any]]:
    """Disassemble a shscript1.03 block, resolve op=2 subroutine calls, and extract dialogue pages."""
    pos = data.find(b"shscript")
    if pos < 0:
        return []
    if pos + 60 > len(data):
        return []
    hdr = struct.unpack_from("<12s12I", data, pos)
    n_sub, sub_off = hdr[6], hdr[7]
    n_msgs, msg_off, code_off = hdr[8], hdr[9], hdr[10]
    if n_msgs == 0 or pos + msg_off + n_msgs * 4 > len(data):
        return []

    offs = struct.unpack_from(f"<{n_msgs}I", data, pos + msg_off)
    strs: list[str] = []
    for so in offs:
        if pos + so < len(data):
            end = data.find(b"\x00", pos + so)
            strs.append(data[pos + so : end].decode("ascii", "replace"))
        else:
            strs.append("")

    subs: list[int] = []
    if n_sub > 0 and pos + sub_off + n_sub * 4 <= len(data):
        subs = [code_off + x * 8 for x in struct.unpack_from(f"<{n_sub}I", data, pos + sub_off)]

    # Decode instruction stream into (rel_off, op, args)
    cmds: list[tuple[int, int, list[tuple[Any, ...]]]] = []
    pc = pos + code_off
    end_pc = pos + msg_off
    while pc + 8 <= end_pc:
        op, t0, t1, v0, v1 = struct.unpack_from("<HBBhh", data, pc)
        cmd_off = pc - pos
        pc += 8
        if op == 13:
            continue
        raw_slots: list[tuple[int, int]] = []
        extra = 0
        if (t0 >> 4) == 7:
            extra = v0
        else:
            raw_slots.append((t0, v0))
            if (t1 >> 4) == 7:
                extra = v1
            else:
                raw_slots.append((t1, v1))
        rem = extra
        while rem > 0 and pc + 8 <= end_pc:
            cop, ct0, ct1, cv0, cv1 = struct.unpack_from("<HBBhh", data, pc)
            if cop != 13:
                break
            pc += 8
            raw_slots.append((ct0, cv0))
            rem -= 1
            if rem > 0:
                raw_slots.append((ct1, cv1))
                rem -= 1
        args: list[tuple[Any, ...]] = []
        for t, v in raw_slots:
            tn = t >> 4
            if tn == 6:
                args.append(("STR", v, strs[v] if 0 <= v < len(strs) else ""))
            elif tn == 0:
                args.append(("IMM", v))
            else:
                args.append((f"T{tn}", v))
        cmds.append((cmd_off, op, args))

    # Build subroutine caller -> speaker map by scanning op=90 nameplates right before op=2 (T3, sub_id)
    sub_speaker: dict[int, str] = {}
    cur_spk_for_call = ""
    open_win = 0
    for cmd_off, op, args in cmds:
        if op == 95 and args and args[0][0] == "IMM":
            open_win = args[0][1]
        elif op == 90 and args and args[0][0] == "STR":
            s = args[0][2]
            if "%p1" in s and "%p0" not in s:
                cur_spk_for_call = clean_speaker_label(s)
        elif op == 96 and args and args[0][0] == "IMM" and args[0][1] == 2:
            cur_spk_for_call = ""
        elif op == 2 and args and args[0][0] == "T3":
            sub_id = args[0][1]
            if 0 <= sub_id < len(subs) and cur_spk_for_call:
                sub_speaker.setdefault(subs[sub_id], cur_spk_for_call)

    # Map every bytecode offset to its enclosing subroutine start (if any)
    sub_starts_sorted = sorted(set(subs))

    def sub_speaker_at(rel_off: int) -> str:
        # Find greatest sub_start <= rel_off
        best = None
        for st in sub_starts_sorted:
            if st <= rel_off:
                best = st
            else:
                break
        if best is not None and best in sub_speaker:
            return sub_speaker[best]
        return ""

    # Walk commands and assemble dialogue pages
    pages: list[dict[str, Any]] = []
    cur_lines: list[str] = []
    cur_str_ids: list[int] = []
    cur_speaker = ""
    cur_start_off = 0
    active_vda: str | None = None
    in_sub_start: int | None = None

    def flush_page(end_op: int) -> None:
        nonlocal cur_lines, cur_str_ids, cur_start_off
        if not cur_lines:
            return
        raw_joined = " ".join(cur_lines)
        tts_text = clean_tts_text(cur_lines)
        first_line_norm = ""
        for ln in cur_lines:
            n = normalize_lookup_text(ln)
            if n:
                first_line_norm = n
                break
        full_norm = normalize_lookup_text(raw_joined)
        eff_speaker = cur_speaker or sub_speaker_at(cur_start_off)
        if eff_speaker.strip().lower() in NON_SPOKEN_SPEAKERS:
            skip, skip_reason = True, "non_spoken_object"
        else:
            skip, skip_reason = should_skip_page(tts_text, raw_joined, bool(eff_speaker))
        pages.append(
            {
                "map": map_stem,
                "cmd_off": cur_start_off,
                "str_ids": list(cur_str_ids),
                "speaker_raw": eff_speaker,
                "speaker_norm": normalize_lookup_text(eff_speaker) if eff_speaker else "",
                "raw_lines": list(cur_lines),
                "text": tts_text,
                "full_norm": full_norm,
                "first_norm": first_line_norm,
                "is_choice": end_op == 93,
                "vda_hint": active_vda,
                "skip": skip,
                "skip_reason": skip_reason,
            }
        )
        cur_lines = []
        cur_str_ids = []

    for cmd_off, op, args in cmds:
        # Detect crossing into a subroutine entry point
        if cmd_off in sub_speaker:
            flush_page(0)
            cur_speaker = sub_speaker[cmd_off]
            in_sub_start = cmd_off

        if op == 196 and args and args[0][0] == "STR":
            active_vda = args[0][2]
        elif op == 95 and args and args[0][0] == "IMM":
            # Opening a new window flushes any dangling buffer
            if args[0][1] == 0:
                flush_page(95)
        elif op == 96 and args and args[0][0] == "IMM":
            flush_page(96)
            if args[0][1] == 2:
                cur_speaker = ""
                active_vda = None
        elif op == 90 and args and args[0][0] == "STR":
            str_idx, s = args[0][1], args[0][2]
            # Check if this op=90 is a speaker nameplate header
            if "%p1" in s and "%p0" not in s and len(s) <= 56:
                flush_page(90)
                cur_speaker = clean_speaker_label(s)
            else:
                if not cur_lines:
                    cur_start_off = cmd_off
                cur_lines.append(s)
                cur_str_ids.append(str_idx)
        elif op in (91, 92, 93):
            flush_page(op)
            if op == 91 and args and args[0][0] == "IMM" and args[0][1] == 1:
                # Clear all / close dialogue box
                if in_sub_start is None:
                    cur_speaker = ""
                active_vda = None
        elif op in (1, 3):  # Return / End of event
            flush_page(op)
            cur_speaker = ""
            active_vda = None
            in_sub_start = None

    flush_page(0)
    return pages


def build_alias_lookup(cast_cfg: dict[str, Any]) -> dict[str, str]:
    lookup: dict[str, str] = {}
    for cid, spec in cast_cfg.items():
        lookup[spec["display_name"].lower()] = cid
        for al in spec.get("aliases", []):
            lookup[al.lower()] = cid
            # Also add expanded party-name version
            exp = al
            for tok, nm in PARTY_DEFAULTS.items():
                exp = exp.replace(tok, nm)
            lookup[exp.lower()] = cid
    for k, v in EXTRA_SPEAKER_MAP.items():
        if v in cast_cfg:
            lookup[k.lower()] = v
    return lookup


def map_speaker_to_cast(
    speaker_raw: str,
    map_stem: str,
    cast_cfg: dict[str, Any],
    alias_lookup: dict[str, str],
) -> tuple[str, bool]:
    """Return (cast_id, needs_director)."""
    pref = map_stem[:2].upper()
    sp = speaker_raw.strip()
    if sp:
        low = sp.lower()
        # Expand %N0..%N5 if present
        exp = sp
        for tok, nm in PARTY_DEFAULTS.items():
            exp = exp.replace(tok, nm)
        exp_low = exp.lower()

        if low in alias_lookup:
            return alias_lookup[low], False
        if exp_low in alias_lookup:
            return alias_lookup[exp_low], False

        # Gender / age word-boundary helpers (avoid matching "old" inside "soldier" or "32 year old")
        is_female = bool(
            re.search(
                r"\b(?:female|woman|girl|lady|mother|mom|grandma|granny|sister|aunt|wife|maid|daughter|mrs|miss|ms|witch)\b",
                low,
            )
        )
        is_elder = bool(
            re.search(r"\b(?:old\s+(?:man|woman|lady|innkeeper|peddler|geezer)|elder|elderly|grandpa|grandma|granny|aged|ancient|wrinkled)\b", low)
        )
        is_youth = bool(re.search(r"\b(?:kid|boy|child|youth|orphan|little)\b", low))

        # Pattern-based named NPC matching
        if "lottery member" in low:
            return "lottery_member", False
        if any(w in low for w in ("innkeeper", "shopkeeper", "merchant", "owner")):
            if is_female:
                return ("npc_cn_woman_2" if pref in ASIA_PREFIXES else "npc_eu_woman_2"), False
            if is_elder:
                return ("npc_cn_elder_m" if pref in ASIA_PREFIXES else "npc_uk_elder_m"), False
            if pref in ASIA_PREFIXES:
                return "npc_cn_merchant", False
            return "npc_eu_merchant", False
        if any(w in low for w in ("private ", "sergeant ", "corporal ", "lieutenant ", "soldier")):
            if pref in ASIA_PREFIXES:
                return ("npc_jp_soldier_1" if (sum(ord(c) for c in low) % 2 == 0) else "npc_jp_soldier_2"), False
            return "npc_eu_guard", False
        if "guard" in low or "watchman" in low or "officer" in low:
            return ("npc_jp_soldier_1" if pref in ASIA_PREFIXES else "npc_eu_guard"), False
        if "patient" in low or pref == "TM":
            if is_female or "nurse" in low:
                return "straightjacket_woman", True
            return "npc_asylum_patient", True

        # Deterministic distinct gender/age/region fallback — still marked needs_director=True so
        # Gemini 4 Hydrogen can refine it with full scene context!
        h = sum(ord(c) for c in low) & 1

        if pref in ASIA_PREFIXES:
            if is_elder:
                return ("npc_cn_elder_f" if is_female else "npc_cn_elder_m"), True
            if is_youth:
                return ("npc_cn_youth_f" if is_female else "npc_cn_youth"), True
            if is_female:
                return ("npc_cn_woman_1" if h == 0 else "npc_cn_woman_2"), True
            return ("npc_cn_man_1" if h == 0 else "npc_cn_man_2"), True
        if pref in UK_PREFIXES:
            if is_elder:
                return ("npc_uk_elder_f" if is_female else "npc_uk_elder_m"), True
            if is_youth:
                return ("npc_uk_youth" if is_female else "npc_uk_youth_m"), True
            if is_female:
                return ("npc_uk_woman_1" if h == 0 else "npc_uk_woman_2"), True
            return ("npc_uk_man_1" if h == 0 else "npc_uk_man_2"), True
        # Continental Europe
        if is_elder:
            return ("npc_uk_elder_f" if is_female else "npc_uk_elder_m"), True
        if is_youth:
            return ("npc_uk_youth" if is_female else "npc_uk_youth_m"), True
        if is_female:
            return ("npc_eu_woman_1" if h == 0 else "npc_eu_woman_2"), True
        return ("npc_eu_man_1" if h == 0 else "npc_eu_man_2"), True

    # Unnamed speaker -> needs Gemini 4 Hydrogen Casting Director!
    return "unassigned", True


def extract_manifest(
    disc_dir: str | Path,
    cast_cfg: dict[str, Any],
    slice_name: str = "opening_slice",
    prefixes: list[str] | None = None,
    maps: list[str] | None = None,
    include_ebattle: bool = True,
) -> dict[str, Any]:
    disc_path = Path(disc_dir)
    mps_list, ebattle = load_pkf_entries(disc_path)
    alias_lookup = build_alias_lookup(cast_cfg)

    prefix_set = {p.upper() for p in prefixes} if prefixes else None
    map_set = {m.upper().removesuffix(".MPS") for m in maps} if maps else None

    all_lines: list[dict[str, Any]] = []
    seen_clip_keys: dict[tuple[str, str, str], str] = {}

    def ingest_pages(stem: str, pages: list[dict[str, Any]]) -> None:
        for idx, p in enumerate(pages):
            line_id = f"{stem}_{idx:04d}"
            cast_id, needs_dir = map_speaker_to_cast(p["speaker_raw"], stem, cast_cfg, alias_lookup)
            default_style = (
                cast_cfg[cast_id]["default_style"]
                if cast_id in cast_cfg
                else "grounded 1913 gothic noir delivery"
            )
            # Deduplicate identical (room_base, speaker, full_norm) across day/night/event variants
            # (e.g. CH_00_0N, CH_00_1N, CH_00_2E) so we never synthesize duplicate clips
            room_base = stem[:5]
            dedup_key = (room_base, p["speaker_norm"], p["full_norm"])
            canonical_id = line_id
            canonical_map = stem
            if not p["skip"] and dedup_key in seen_clip_keys:
                canonical_id, canonical_map = seen_clip_keys[dedup_key]
            elif not p["skip"]:
                seen_clip_keys[dedup_key] = (line_id, stem)

            entry = {
                "id": line_id,
                "canonical_id": canonical_id,
                "map": stem,
                "page_idx": idx,
                "cmd_off": p["cmd_off"],
                "speaker_label": p["speaker_raw"],
                "speaker_norm": p["speaker_norm"],
                "cast_id": cast_id,
                "needs_director": needs_dir and not p["skip"],
                "style": default_style,
                "text": p["text"],
                "full_norm": p["full_norm"],
                "first_norm": p["first_norm"],
                "is_choice": p["is_choice"],
                "vda_hint": p["vda_hint"],
                "skip": p["skip"],
                "skip_reason": p["skip_reason"],
                "rel_mp3": f"clips/{canonical_map}/{canonical_id}.mp3",
            }
            all_lines.append(entry)

    with (disc_path / "MPS.PKB").open("rb") as f:
        for nm, off, sz in sorted(mps_list):
            stem = nm.removesuffix(".MPS").upper()
            if map_set is not None and stem not in map_set:
                continue
            if prefix_set is not None and stem[:2] not in prefix_set:
                continue
            f.seek(off)
            pages = parse_shscript_dialogue(stem, f.read(sz))
            ingest_pages(stem, pages)

    if include_ebattle and ebattle is not None and (map_set is None or "EBATTLE" in map_set):
        with (disc_path / "COMMON.PKB").open("rb") as f:
            f.seek(ebattle[0])
            pages = parse_shscript_dialogue("EBATTLE", f.read(ebattle[1]))
            ingest_pages("EBATTLE", pages)

    counts = collections.Counter()
    active_n = 0
    unique_clips = set()
    for e in all_lines:
        if not e["skip"]:
            active_n += 1
            counts[e["cast_id"]] += 1
            unique_clips.add(e["canonical_id"])

    return {
        "game": "Shadow Hearts (2001) SLUS-20347",
        "slice": slice_name,
        "summary": {
            "total_pages": len(all_lines),
            "active_lines": active_n,
            "unique_clips": len(unique_clips),
            "skipped_lines": len(all_lines) - active_n,
            "by_cast": dict(counts.most_common()),
        },
        "lines": all_lines,
    }
