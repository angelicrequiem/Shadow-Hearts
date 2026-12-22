"""AI Casting Director (2-Pass Whole-Script Context):
Pass 1: Reads the ENTIRE script in story order via Gemini 4 Hydrogen to build a
        Story & Scene Context Bible (per-map dramatic stakes, preceding events,
        character relationships, and vocal-consistency anchors).
Pass 2: Feeds the FULL map conversation + Script Bible to direct every line's
        conversational acting style (and cast any unassigned/background NPCs)
        so voices react naturally to what was just said while keeping each
        character's core voice consistent.
"""

from __future__ import annotations

import collections
import concurrent.futures
import json
import os
import threading
import time
from pathlib import Path
from typing import Any


STORY_PREFIX_ORDER = [
    "TT", "HG", "GY", "CH", "HT", "TR", "MK", "SH", "TS", "ZH", "ZA", "ZB", "ZC",
    "KL", "KG", "PA", "PR", "VI", "VA", "LA", "LB", "LC", "LD", "GH", "WE",
    "LO", "HA", "JA", "TM", "AN", "NM", "EB",
]


def _story_sort_key(map_name: str) -> tuple[int, str]:
    pref = map_name[:2].upper()
    try:
        idx = STORY_PREFIX_ORDER.index(pref)
    except ValueError:
        idx = len(STORY_PREFIX_ORDER)
    return (idx, map_name)


def _require_genai():
    from google import genai  # type: ignore

    return genai


def build_script_bible(
    manifest: dict[str, Any],
    cast_cfg: dict[str, Any],
    model: str = "gemini-4-hydrogen",
    bible_path: Path | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Pass 1: Read the entire script in story order and generate a Scene & Character Context Bible."""
    if not os.environ.get("GEMINI_API_KEY"):
        raise RuntimeError("GEMINI_API_KEY is not set.")

    by_map: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for e in manifest["lines"]:
        if e.get("skip"):
            continue
        by_map[e["map"]].append(e)

    ordered_maps = sorted(by_map.keys(), key=_story_sort_key)

    schema = {
        "type": "object",
        "properties": {
            "story_overview": {"type": "string"},
            "character_notes": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "cast_id": {"type": "string"},
                        "arc_and_relationships": {"type": "string"},
                        "vocal_consistency_rule": {"type": "string"},
                    },
                    "required": ["cast_id", "arc_and_relationships", "vocal_consistency_rule"],
                },
            },
            "map_contexts": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "map": {"type": "string"},
                        "preceding_context": {"type": "string"},
                        "scene_summary": {"type": "string"},
                        "emotional_arc": {"type": "string"},
                        "speaker_dynamics": {"type": "string"},
                    },
                    "required": [
                        "map",
                        "preceding_context",
                        "scene_summary",
                        "emotional_arc",
                        "speaker_dynamics",
                    ],
                },
            },
        },
        "required": ["story_overview", "character_notes", "map_contexts"],
    }

    # Load partial or completed bible checkpoint if present
    cumulative_overview = ""
    all_char_notes: dict[str, dict[str, Any]] = {}
    all_map_contexts: dict[str, dict[str, Any]] = {}
    if bible_path is not None and bible_path.is_file() and not force:
        try:
            cached = json.loads(bible_path.read_text(encoding="utf-8"))
            cumulative_overview = cached.get("story_overview", "")
            all_char_notes = dict(cached.get("character_notes") or {})
            all_map_contexts = dict(cached.get("map_contexts") or {})
            if cached.get("complete") and len(all_map_contexts) >= len(ordered_maps):
                print(
                    f"  [bible] Loaded completed Script Bible ({len(all_map_contexts)} maps) <- {bible_path}",
                    flush=True,
                )
                return cached
        except Exception:
            pass

    # Chunk Pass 1 chronologically (~25 maps per chunk) with incremental saving after every chunk
    # so large 400+ map games never hit HTTP idle disconnects and are 100% resumable.
    CHUNK_MAPS = 25
    map_chunks = [ordered_maps[i : i + CHUNK_MAPS] for i in range(0, len(ordered_maps), CHUNK_MAPS)]

    genai = _require_genai()

    for ci, chunk_maps in enumerate(map_chunks, 1):
        if all(m in all_map_contexts for m in chunk_maps):
            print(f"  [bible] Pass 1 ({ci}/{len(map_chunks)}): Already cached ({len(chunk_maps)} maps), skipping.", flush=True)
            continue

        transcript_blocks: list[str] = []
        for m in chunk_maps:
            lines_txt = []
            for e in by_map[m]:
                cid = e.get("cast_id", "unassigned")
                spk = e.get("speaker_label") or cast_cfg.get(cid, {}).get("display_name", cid)
                lines_txt.append(f"  [{e['id']}] {spk} ({cid}): {e['text']}")
            transcript_blocks.append(f"=== MAP {m} ({len(by_map[m])} lines) ===\n" + "\n".join(lines_txt))

        chunk_transcript = "\n\n".join(transcript_blocks)
        print(
            f"  [bible] Pass 1 ({ci}/{len(map_chunks)}): Reading {len(chunk_maps)} maps ({len(chunk_transcript):,} chars) with {model}...",
            flush=True,
        )

        prev_ctx = (
            f"STORY SO FAR (from earlier chapters):\n{cumulative_overview}\n\n"
            if cumulative_overview
            else ""
        )

        prompt = (
            "You are the Lead Voice Director for Shadow Hearts (2001, 1913 gothic occult horror / pulp noir).\n"
            "Read the chronological game script transcript below and build a concise, high-precision "
            "Story & Scene Context Bible so that every spoken voice line in Pass 2 is directed with full awareness of "
            "the story, who is speaking to whom, what just happened, and how each character's emotions evolve.\n"
            "IMPORTANT: There is NO narrator in this voice mod — environmental/tombstone/sign/system descriptions will be skipped.\n\n"
            f"{prev_ctx}"
            "Requirements:\n"
            "1. story_overview: 3-5 sentences summarizing the cumulative plot, tone, and relationships up through the end of this chunk.\n"
            "2. character_notes: For each major/recurring cast_id present, describe their emotional arc, relationships to other "
            "characters, and a vocal_consistency_rule (to ensure their pitch/age/timbre never drifts wildly across lines).\n"
            "3. map_contexts: Produce ONE entry for EVERY map listed in this transcript chunk, capturing:\n"
            "   - preceding_context: What happened right before this map/scene.\n"
            "   - scene_summary: Setting, physical action, and what is unfolding.\n"
            "   - emotional_arc: How the mood shifts across the map (e.g., playful banter -> eerie dread -> frantic ambush).\n"
            "   - speaker_dynamics: Who is talking to whom, hidden agendas (e.g., cannibal villagers pretending to be welcoming, "
            "Albert posing as Roger Bacon, Koudelka speaking telepathically to Yuri, Alice calling to unconscious Yuri in GY_02).\n\n"
            f"SCRIPT TRANSCRIPT (Chunk {ci}/{len(map_chunks)}):\n{chunk_transcript}"
        )

        parsed = None
        for attempt in range(1, 6):
            try:
                # Fresh client per attempt avoids stale keep-alive socket disconnects
                client = genai.Client(http_options={"timeout": 240000})
                interaction = client.interactions.create(
                    model=model,
                    store=False,
                    input=prompt,
                    response_format={
                        "type": "text",
                        "mime_type": "application/json",
                        "schema": schema,
                    },
                )
                parsed = json.loads(interaction.output_text)
                break
            except Exception as exc:
                if attempt == 5:
                    raise RuntimeError(f"Script Bible chunk {ci} failed: {exc}") from exc
                print(f"  [bible] Chunk {ci} attempt {attempt} error ({exc}); retrying...", flush=True)
                time.sleep(4.0 * attempt)

        cumulative_overview = parsed["story_overview"]
        for c in parsed.get("character_notes", []):
            all_char_notes[c["cast_id"]] = c
        for mc in parsed.get("map_contexts", []):
            all_map_contexts[mc["map"]] = mc
        # Guarantee every map in chunk is recorded even if model omitted a tiny 1-line map
        for m in chunk_maps:
            all_map_contexts.setdefault(
                m,
                {
                    "map": m,
                    "preceding_context": cumulative_overview,
                    "scene_summary": f"Scene in {m}",
                    "emotional_arc": "1913 gothic noir tension",
                    "speaker_dynamics": "Direct conversation matching surrounding context",
                },
            )

        if bible_path is not None:
            bible_path.parent.mkdir(parents=True, exist_ok=True)
            partial = {
                "model": model,
                "complete": ci == len(map_chunks),
                "story_overview": cumulative_overview,
                "character_notes": all_char_notes,
                "map_contexts": all_map_contexts,
            }
            tmp = bible_path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(partial, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            tmp.replace(bible_path)

    bible = {
        "model": model,
        "complete": True,
        "story_overview": cumulative_overview,
        "character_notes": all_char_notes,
        "map_contexts": all_map_contexts,
    }
    if bible_path is not None:
        bible_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = bible_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(bible, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(bible_path)
        print(
            f"  [bible] Saved Script Bible ({len(bible['map_contexts'])} maps, {len(bible['character_notes'])} characters) -> {bible_path}",
            flush=True,
        )
    return bible


def direct_manifest(
    manifest: dict[str, Any],
    cast_cfg: dict[str, Any],
    model: str = "gemini-4-hydrogen",
    only_unassigned: bool = True,
    batch_size: int = 45,
    workers: int = 4,
    save_path: Path | None = None,
    use_script_bible: bool = True,
    force_bible: bool = False,
) -> dict[str, Any]:
    """2-Pass AI Voice Director: reads whole script context, then directs every line per full map conversation."""
    if not os.environ.get("GEMINI_API_KEY"):
        raise RuntimeError("GEMINI_API_KEY is not set.")

    bible: dict[str, Any] | None = None
    if use_script_bible:
        bible_path = (
            save_path.with_name(f"{save_path.stem}_bible.json")
            if save_path is not None
            else None
        )
        bible = build_script_bible(
            manifest=manifest,
            cast_cfg=cast_cfg,
            model=model,
            bible_path=bible_path,
            force=force_bible,
        )

    genai = _require_genai()
    local = threading.local()

    def get_client():
        c = getattr(local, "client", None)
        if c is None:
            c = genai.Client(http_options={"timeout": 120000})
            local.client = c
        return c

    all_choices = sorted(cast_cfg.keys())

    by_map: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for entry in manifest["lines"]:
        if entry.get("skip"):
            continue
        by_map[entry["map"]].append(entry)

    cast_roster_desc = "\n".join(
        f"- {cid} [{cast_cfg[cid].get('role', 'npc')}, {cast_cfg[cid]['design']['gender']}]: "
        f"{cast_cfg[cid]['display_name']} — {cast_cfg[cid]['design']['prompt']}"
        for cid in all_choices
    )

    schema = {
        "type": "object",
        "properties": {
            "assignments": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "cast_id": {"type": "string", "enum": all_choices},
                        "style": {"type": "string"},
                        "skip": {"type": "boolean"},
                    },
                    "required": ["id", "cast_id", "style", "skip"],
                },
            }
        },
        "required": ["assignments"],
    }

    lock = threading.Lock()
    totals = {"updated": 0, "skipped": 0}

    def _refresh_summary() -> None:
        counts: collections.Counter[str] = collections.Counter()
        active_n = 0
        unique_clips = set()
        for e in manifest["lines"]:
            if not e.get("skip"):
                active_n += 1
                counts[e["cast_id"]] += 1
                unique_clips.add(e["canonical_id"])
        manifest["summary"] = {
            "total_pages": len(manifest["lines"]),
            "active_lines": active_n,
            "unique_clips": len(unique_clips),
            "skipped_lines": len(manifest["lines"]) - active_n,
            "by_cast": dict(counts.most_common()),
        }

    def _process_map(map_name: str, entries: list[dict[str, Any]]) -> None:
        targets = [
            e
            for e in entries
            if (not e.get("directed"))
            and ((not only_unassigned) or e.get("cast_id") == "unassigned" or e.get("needs_director"))
        ]
        if not targets:
            return

        print(
            f"  [director] Directing {map_name}: {len(targets)} line(s) (full scene context: {len(entries)} lines)...",
            flush=True,
        )

        # Gather bible context for this map + speakers present
        bible_section = ""
        if bible:
            mc = bible.get("map_contexts", {}).get(map_name)
            present_cids = sorted({e.get("cast_id", "") for e in entries if e.get("cast_id") in bible.get("character_notes", {})})
            parts = [f"OVERALL STORY CONTEXT:\n{bible.get('story_overview', '')}"]
            if mc:
                parts.append(
                    f"THIS SCENE ({map_name}):\n"
                    f"- Preceding events: {mc.get('preceding_context', '')}\n"
                    f"- Scene summary: {mc.get('scene_summary', '')}\n"
                    f"- Emotional arc: {mc.get('emotional_arc', '')}\n"
                    f"- Speaker dynamics: {mc.get('speaker_dynamics', '')}"
                )
            if present_cids:
                cnotes = "\n".join(
                    f"- {cid}: {bible['character_notes'][cid]['arc_and_relationships']} "
                    f"(Vocal rule: {bible['character_notes'][cid]['vocal_consistency_rule']})"
                    for cid in present_cids
                )
                parts.append(f"CHARACTERS IN THIS SCENE:\n{cnotes}")
            bible_section = "\n\n".join(parts) + "\n\n"

        map_updated = 0
        map_skipped = 0

        for start in range(0, len(targets), batch_size):
            batch = targets[start : start + batch_size]
            batch_ids = {e["id"] for e in batch}

            # Provide the ENTIRE map conversation as context (up to 160 lines; fallback to wide ±30 window on giant maps)
            if len(entries) <= 160:
                ctx_entries = entries
            else:
                min_p = min(e["page_idx"] for e in batch) - 30
                max_p = max(e["page_idx"] for e in batch) + 30
                ctx_entries = [e for e in entries if min_p <= e["page_idx"] <= max_p]

            context_lines = [
                {
                    "id": e["id"],
                    "page_idx": e["page_idx"],
                    "speaker_label": e.get("speaker_label"),
                    "cast_id": e["cast_id"],
                    "cast_locked": not (e.get("needs_director") or e["cast_id"] == "unassigned"),
                    "is_choice": e.get("is_choice", False),
                    "text": e["text"],
                    "needs_direction": e["id"] in batch_ids,
                }
                for e in ctx_entries
            ]

            prompt = (
                f"You are the Lead Voice Director for Shadow Hearts (2001, 1913 gothic occult horror / pulp noir, map: {map_name}).\n"
                "Return an assignment ONLY for every line where needs_direction=true.\n\n"
                f"{bible_section}"
                "Direction & Casting Rules:\n"
                "1. LOCKED CAST: If cast_locked=true, you MUST keep the exact existing cast_id and set skip=false.\n"
                "2. UNASSIGNED CAST: Only when cast_locked=false, pick the exact matching cast_id from the roster matching "
                "the speaker's gender, age, role, and 1913 region (NEVER invent a narrator — there is NO narrator!).\n"
                "3. NO NARRATOR / SKIP NON-SPOKEN TEXT: When cast_locked=false (or speaker_label is empty), set skip=true for ALL "
                "environmental descriptions, object inspections, tombstones/seals/signs/posters/notices, item pickups, menus, "
                "save/shop prompts, tutorials, and third-person narration (e.g., 'The door is locked', 'There is blood coming out of the bag', "
                "'A feeling of anger overcomes you', 'An old shutter is falling off'). ONLY voice actual spoken character dialogue "
                "or unmistakable first-person character thoughts spoken by a character (like Yuri's wry monologue).\n"
                "4. CONVERSATIONAL ACTING DIRECTION (style — 6 to 14 words): Direct EVERY spoken line specifically in reaction "
                "to the surrounding conversation! Capture emotional reaction to the previous line, pacing, and energy.\n"
                "5. STRICT VOCAL CONSISTENCY: NEVER direct a character to change their core pitch/age/timbre drastically between "
                "consecutive lines (e.g., do NOT drop a nervous mid-30s man into a booming bass voice on his next line). "
                "For yellow_eyed_child and red_eyed_child, keep delivery clearly spoken and childlike (NEVER breathy ASMR whispers).\n\n"
                f"Available Cast Roster:\n{cast_roster_desc}\n\n"
                f"Full Scene Conversation (JSON):\n{json.dumps(context_lines, ensure_ascii=False)}"
            )

            parsed = None
            for attempt in range(1, 6):
                try:
                    interaction = get_client().interactions.create(
                        model=model,
                        store=False,
                        input=prompt,
                        response_format={
                            "type": "text",
                            "mime_type": "application/json",
                            "schema": schema,
                        },
                    )
                    parsed = json.loads(interaction.output_text)
                    break
                except Exception as exc:
                    local.client = None
                    if attempt == 5:
                        print(f"  [director] WARN {map_name} batch {start} failed: {exc}", flush=True)
                    else:
                        time.sleep(3.0 * attempt)

            if not parsed:
                continue

            by_id = {item["id"]: item for item in parsed.get("assignments", [])}
            with lock:
                for e in batch:
                    pick = by_id.get(e["id"])
                    if not pick:
                        continue
                    unlocked = bool(e.get("needs_director") or e["cast_id"] == "unassigned")
                    if unlocked and pick["cast_id"] in cast_cfg:
                        e["cast_id"] = pick["cast_id"]
                        e["needs_director"] = False
                    if pick["style"].strip():
                        e["style"] = pick["style"].strip()
                    e["directed"] = True
                    if (unlocked or not e.get("speaker_label")) and pick["skip"]:
                        e["skip"] = True
                        e["skip_reason"] = "director_non_spoken"
                        map_skipped += 1
                    map_updated += 1

        with lock:
            totals["updated"] += map_updated
            totals["skipped"] += map_skipped
            _refresh_summary()
            if save_path is not None:
                tmp = save_path.with_suffix(".json.tmp")
                tmp.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                tmp.replace(save_path)
            print(f"  [director] Done {map_name} ({map_updated} directed, {map_skipped} non-spoken).", flush=True)

    ordered_maps = sorted(by_map.keys(), key=_story_sort_key)
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        futs = [pool.submit(_process_map, m, by_map[m]) for m in ordered_maps]
        for fut in concurrent.futures.as_completed(futs):
            fut.result()

    # Propagate canonical line styles to duplicate day/night variants sharing the same canonical_id
    by_id_all = {e["id"]: e for e in manifest["lines"]}
    for e in manifest["lines"]:
        if not e.get("skip") and e["canonical_id"] != e["id"]:
            canon = by_id_all.get(e["canonical_id"])
            if canon and canon.get("style"):
                e["style"] = canon["style"]

    _refresh_summary()
    print(
        f"  [director] Total directed: {totals['updated']} line(s) ({totals['skipped']} marked non-spoken).",
        flush=True,
    )
    return manifest
