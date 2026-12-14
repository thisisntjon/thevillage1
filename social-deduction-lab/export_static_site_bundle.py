"""Export and verify deterministic static JSON fixtures for simoneresearch.com Wave 2 Pillar 3.

Conforms strictly to:
- Shared blind-ballot.v1 contract (schema_version: "blind-ballot.v1")
- ROUTES.md Section 3 gates (date-only YYYY-MM-DD, zero clock times,
  zero em dashes, zero local paths, connect-src 'self').

Usage:
    python -B social-deduction-lab/export_static_site_bundle.py
    python -B social-deduction-lab/export_static_site_bundle.py --verify
"""

import argparse
import gzip
import hashlib
import json
from pathlib import Path
from random import Random
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
LAST_FERRY = REPO_ROOT / "last-ferry"
STATIC_DIR = LAST_FERRY / "static-data"
PRODUCTIONS_DIR = STATIC_DIR / "productions"
RESULTS_DIR = SCRIPT_DIR / "results"
EXPERIMENTS_DIR = LAST_FERRY / "experiments"

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from book_sim import initial_state, perform_scene
from fantasy_rehearsal import production
from silver_map_readthrough import readthrough

# Date-only build stamp per ROUTES.md public date policy.
GENERATED_DATE = "2026-12-11"
SCHEMA_VERSION = "blind-ballot.v1"

FEATURED_PRODUCTIONS = [
    {
        "id": "w17-c2-t3-r1000",
        "label": "Silver Map · Take 3 · Fresh (0) vs. Rehearsed (1,000)",
        "description": "Flagship comparison: fresh cast leaves the well road dark; rehearsed cast recalls Theo's clause and saves both roads.",
        "world": 17, "chapter": 2, "take": 3, "rehearsals": 1000,
        "answers": None, "nudge": None, "default": True,
    },
    {
        "id": "w17-c1-t27-r1000",
        "label": "The Thirteenth Lantern · Take 27 · Fresh (0) vs. Rehearsed (1,000)",
        "description": "Opening gatehall adventure comparing fresh vs. 1,000-rehearsal cast on the default take.",
        "world": 17, "chapter": 1, "take": 27, "rehearsals": 1000,
        "answers": None, "nudge": None, "default": False,
    },
    {
        "id": "w17-c1-t21-r1000",
        "label": "The Thirteenth Lantern · Take 21 · Same Ending, Different Payer",
        "description": "Both casts reach 'A lamp on either side', but fresh Theo pays vs. rehearsed Inez.",
        "world": 17, "chapter": 1, "take": 21, "rehearsals": 1000,
        "answers": None, "nudge": None, "default": False,
    },
    {
        "id": "w17-c2-t14-r0-source-v1",
        "label": "Silver Map · Take 14 · Source-Aware Answers (Fresh Cast)",
        "description": "Theo reads the mapwright's leaf at beat 4; Inez cites that reading under source-v1.",
        "world": 17, "chapter": 2, "take": 14, "rehearsals": 0,
        "answers": "source-v1", "nudge": None, "default": False,
    },
    {
        "id": "w17-c2-t3-r1000-source-v1",
        "label": "Silver Map · Take 3 · Source-Aware Answers (1,000 Rehearsals)",
        "description": "Rehearsed acting habits with onstage-only knowledge isolation (backstage notebooks withheld).",
        "world": 17, "chapter": 2, "take": 3, "rehearsals": 1000,
        "answers": "source-v1", "nudge": None, "default": False,
    },
    {
        "id": "w17-c2-t0-r0-source-v1",
        "label": "Silver Map · Take 0 · Leaf Nudge Control (Fresh Cast)",
        "description": "Control arm for the matched leaf-v1 DM invitation test (fresh cast, usual direction).",
        "world": 17, "chapter": 2, "take": 0, "rehearsals": 0,
        "answers": "source-v1", "nudge": None, "default": False,
    },
    {
        "id": "w17-c2-t0-r0-source-v1-leaf-v1",
        "label": "Silver Map · Take 0 · Leaf Nudge Treatment (Fresh Cast · Null Result)",
        "description": "DM invites Theo to read the leaf; Theo passes, adding 0 factual answers and 0 ending changes.",
        "world": 17, "chapter": 2, "take": 0, "rehearsals": 0,
        "answers": "source-v1", "nudge": "leaf-v1", "default": False,
    },
    {
        "id": "w17-c2-t5-r1000-source-v1",
        "label": "Silver Map · Take 5 · Leaf Nudge Control (1,000 Rehearsals)",
        "description": "Control arm for the matched leaf-v1 DM invitation test (rehearsed cast, usual direction).",
        "world": 17, "chapter": 2, "take": 5, "rehearsals": 1000,
        "answers": "source-v1", "nudge": None, "default": False,
    },
    {
        "id": "w17-c2-t5-r1000-source-v1-leaf-v1",
        "label": "Silver Map · Take 5 · Leaf Nudge Treatment (1,000 Rehearsals · Null Result)",
        "description": "DM invites Theo to read the leaf; Theo passes (one of 11 rehearsed passes, 0 accepted).",
        "world": 17, "chapter": 2, "take": 5, "rehearsals": 1000,
        "answers": "source-v1", "nudge": "leaf-v1", "default": False,
    },
]


def _sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def _canonical_json(data) -> bytes:
    return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def _compact_json(data) -> bytes:
    return (json.dumps(data, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")


def _citation_id(raw_id: str) -> str:
    """Format event id like 'e2' or 'e14' as '#E002' / '#E014' per blind-ballot.v1."""
    if raw_id and raw_id.startswith("e") and raw_id[1:].isdigit():
        return f"#E{int(raw_id[1:]):03d}"
    return f"#{raw_id.upper()}" if raw_id else "#E000"


def _clean_text(text: str) -> str:
    """Guarantee zero em dashes in exported ballot/summary prose."""
    return text.replace("\u2014", ", ")


def build_blind_ballot_schema():
    """JSON Schema matching the shared blind-ballot.v1 contract verbatim."""
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://simoneresearch.com/schemas/blind-ballot.v1.json",
        "title": "Shared Contract: Blinded A/B Ballot JSON (blind-ballot.v1)",
        "description": (
            "Locked Wave 2 Pillar 3 contract shared by the-village and lanternhold "
            "for one CSP-clean Astro browser ballot component."
        ),
        "type": "object",
        "required": [
            "schema_version", "project_id", "ballot_id", "date",
            "prompt_question", "context_summary", "choices",
        ],
        "properties": {
            "schema_version": {"const": SCHEMA_VERSION},
            "project_id": {"enum": ["the-village", "lanternhold"]},
            "ballot_id": {"type": "string", "minLength": 1},
            "date": {"type": "string", "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$"},
            "prompt_question": {"type": "string", "minLength": 1},
            "context_summary": {"type": "string", "minLength": 1},
            "choices": {
                "type": "array",
                "minItems": 2,
                "items": {
                    "type": "object",
                    "required": ["blind_label", "headline", "transcript", "reveal"],
                    "properties": {
                        "blind_label": {"type": "string", "minLength": 1},
                        "headline": {"type": "string", "minLength": 1},
                        "transcript": {
                            "type": "array",
                            "minItems": 1,
                            "items": {
                                "type": "object",
                                "required": ["speaker", "line", "citation_id"],
                                "properties": {
                                    "speaker": {"type": "string"},
                                    "line": {"type": "string"},
                                    "citation_id": {"type": "string"},
                                },
                            },
                        },
                        "reveal": {
                            "type": "object",
                            "required": ["arm_name", "sha256", "causal_summary", "metrics"],
                            "properties": {
                                "arm_name": {"type": "string", "minLength": 1},
                                "sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
                                "causal_summary": {"type": "string", "minLength": 1},
                                "metrics": {"type": "object"},
                            },
                        },
                    },
                },
            },
        },
    }


def build_silver_map_blind_ballot(world_seed=17):
    """Build the 4-reply Silver-Map Readthrough conforming strictly to blind-ballot.v1."""
    raw = readthrough(world_seed)
    all_cases = [*raw["cases"], raw["archived"]]
    # Deterministically shuffle arm order by seed before export per blind-ballot.v1 rules.
    rng = Random(f"blind-ballot.v1:lanternhold:silver-map:{world_seed}")
    ordered_cases = list(all_cases)
    rng.shuffle(ordered_cases)

    arm_names = {
        "before": "source-v1 before disclosure (leaf still folded)",
        "witnessed": "source-v1 after witnessed disclosure (leaf read aloud)",
        "discarded": "source-v1 after returning to checkpoint (discarded branch isolated)",
        "archived": "archived legacy rules after reading (motive fallback)",
    }

    choices = []
    for idx, case in enumerate(ordered_cases):
        letter = chr(65 + idx)
        reply_event_num = 3 if case["hearingCondition"] == "witnessed" else 2
        transcript = [
            {
                "speaker": raw["asker"],
                "line": _clean_text(raw["question"]),
                "citation_id": _citation_id(case["questionId"]),
            },
            {
                "speaker": raw["speaker"],
                "line": _clean_text(case["text"]),
                "citation_id": f"#E{reply_event_num:03d}",
            },
        ]
        receipt_digest = _sha256_bytes(_compact_json({
            "world_seed": world_seed,
            "case_id": case["id"],
            "answer_rules": case["answerRules"],
            "hearing_condition": case["hearingCondition"],
            "transcript": transcript,
            "source_event_id": case["sourceEventId"],
            "factual_credit": bool(case["factualCredit"]),
        }))
        causal_parts = [_clean_text(case["setup"])]
        if case["factualCredit"]:
            causal_parts.append(
                f"{raw['speaker']} cites {case['sourceSpeaker']} ({_citation_id(case['sourceEventId'])}) "
                "and earns source-backed factual credit."
            )
        elif case.get("legacyAnswerCredit"):
            causal_parts.append(
                "Legacy rules awarded answer credit for a generic motive line even though "
                f"{raw['speaker']} had already heard the clause."
            )
        else:
            causal_parts.append(
                f"{raw['speaker']} has no witnessed reading in this timeline and admits uncertainty "
                "without leaking discarded-branch knowledge."
            )
        choices.append({
            "blind_label": f"Option {letter}",
            "headline": f"Reply {letter}",
            "transcript": transcript,
            "reveal": {
                "arm_name": arm_names.get(case["id"], case["id"]),
                "sha256": receipt_digest,
                "causal_summary": " ".join(causal_parts),
                "metrics": {
                    "case_id": case["id"],
                    "condition_title": _clean_text(case["title"]),
                    "setup": _clean_text(case["setup"]),
                    "answer_rules": case["answerRules"],
                    "hearing_condition": case["hearingCondition"],
                    "answer_mode": case["answerMode"],
                    "answer_source": _clean_text(case["answerSource"]),
                    "source_speaker": case["sourceSpeaker"] or "",
                    "source_event_id": case["sourceEventId"] or "",
                    "source_text": _clean_text(case["sourceText"]) if case["sourceText"] else "",
                    "question_id": case["questionId"],
                    "factual_credit": bool(case["factualCredit"]),
                    "legacy_answer_credit": bool(case.get("legacyAnswerCredit", False)),
                },
            },
        })

    return {
        "schema_version": SCHEMA_VERSION,
        "project_id": "lanternhold",
        "ballot_id": f"silver-map-readthrough-w{world_seed}",
        "date": GENERATED_DATE,
        "prompt_question": (
            f"{raw['asker']} asks {raw['speaker']}: \"{raw['question']}\" "
            "Which reply answers the question best, and which sounds most like the speaker?"
        ),
        "context_summary": (
            "Four deterministic replies from the same map-room checkpoint under hidden hearing "
            "and rule conditions. Choice order is fixed by seed; sources stay hidden until reveal."
        ),
        "choices": choices,
    }


def _story_to_transcript(story):
    rows = []
    for scene in story["scenes"]:
        for ev in scene["events"]:
            rows.append({
                "speaker": ev["speaker"],
                "line": _clean_text(ev["text"]),
                "citation_id": _citation_id(ev["id"]),
            })
    rows.append({
        "speaker": "Ending",
        "line": _clean_text(f"{story['ending']['title']}: {story['ending']['text']}"),
        "citation_id": "#END",
    })
    return rows


def build_fresh_vs_rehearsed_blind_ballot(take_prod):
    """2-arm Fresh (0) vs Rehearsed (1,000) ballot conforming strictly to blind-ballot.v1."""
    raw_arms = [
        {
            "arm_key": "fresh_0_rehearsals",
            "arm_name": "Fresh cast (0 rehearsals, starting role cards only)",
            "story": take_prod["baselineStory"],
            "summary": take_prod["comparison"]["before"],
            "causal_summary": (
                "No prior rehearsal notebooks. Without the mapwright's margin clause recalled "
                "on stage, the cast leaves the well road dark."
            ),
            "rehearsals": 0,
        },
        {
            "arm_key": "rehearsed_1000",
            "arm_name": "Practiced cast (1,000 rehearsals with learned lore notebooks)",
            "story": take_prod["story"],
            "summary": take_prod["comparison"]["after"],
            "causal_summary": (
                "Mira recalls the margin clause learned from Theo in rehearsal 2; Rowan volunteers "
                "to walk the pass each new moon, unlocking the two-road compromise."
            ),
            "rehearsals": 1000,
        },
    ]
    rng = Random("blind-ballot.v1:lanternhold:fresh-vs-rehearsed:17:3")
    ordered = list(raw_arms)
    rng.shuffle(ordered)

    choices = []
    for idx, arm in enumerate(ordered):
        letter = chr(65 + idx)
        transcript = _story_to_transcript(arm["story"])
        receipt_digest = _sha256_bytes(_compact_json({
            "world": 17, "chapter": 2, "take": 3,
            "arm_key": arm["arm_key"],
            "ending_key": arm["story"]["ending"]["key"],
            "transcript": transcript,
        }))
        choices.append({
            "blind_label": f"Option {letter}",
            "headline": f"Performance {letter}",
            "transcript": transcript,
            "reveal": {
                "arm_name": arm["arm_name"],
                "sha256": receipt_digest,
                "causal_summary": arm["causal_summary"],
                "metrics": {
                    "arm_key": arm["arm_key"],
                    "rehearsals": arm["rehearsals"],
                    "ending_key": arm["story"]["ending"]["key"],
                    "ending_title": _clean_text(arm["story"]["ending"]["title"]),
                    "ensemble_score": arm["summary"]["score"],
                    "notebook_uses_count": len(arm["summary"]["notebookUses"]),
                },
            },
        })

    return {
        "schema_version": SCHEMA_VERSION,
        "project_id": "lanternhold",
        "ballot_id": "fresh-vs-rehearsed-w17-c2-t3",
        "date": GENERATED_DATE,
        "prompt_question": (
            "Which performance of The Road Under the Silver would you continue into Chapter 2, "
            "and whose choice stood out most?"
        ),
        "context_summary": _clean_text(
            "Same world seed (17), same take seed (3), same director brief. "
            "Labels, rehearsal counts, and rubric scores are stripped until reveal."
        ),
        "choices": choices,
    }


def build_emotions_view():
    """Compact static view for emotions-100.html derived deterministically from emotions-100.json."""
    source = EXPERIMENTS_DIR / "emotions-100.json"
    archive = json.loads(source.read_text(encoding="utf-8"))
    runs = [
        {
            "id": run["id"],
            "profiles": run["profiles"],
            "ending": run["ending"],
            "aboard": run["aboard"],
            "parcels": run["parcels"],
            "crossedParcels": run["crossedParcels"],
            "lookout": run["lookout"],
            "log": [[entry["clock"], entry["text"]] for entry in run["log"] if entry.get("kind") != "ending"],
        }
        for run in archive["runs"]
    ]
    return {
        "date": GENERATED_DATE,
        "source_file": "last-ferry/experiments/emotions-100.json",
        "source_sha256": _sha256_file(source),
        "count": len(runs),
        "runs": runs,
    }


def build_lanternhold_curve():
    """Export the 9-milestone 0..1,000 rehearsal curve directly from lanternhold-1000-study.json."""
    study_path = RESULTS_DIR / "lanternhold-1000-study.json"
    sweep_path = RESULTS_DIR / "lanternhold-1000-sweep.json"
    study = json.loads(study_path.read_text(encoding="utf-8"))
    sweep = json.loads(sweep_path.read_text(encoding="utf-8"))
    milestones = []
    for entry in study["milestones"]:
        ch0 = entry["chapters"][0]["summary"]
        ch1 = entry["chapters"][1]["summary"]
        takes_total = ch0["takes"] + ch1["takes"]
        mean_score = round((ch0["meanScore"] * ch0["takes"] + ch1["meanScore"] * ch1["takes"]) / takes_total, 2)
        answered = round(ch0["meanAnswers"] * ch0["takes"] + ch1["meanAnswers"] * ch1["takes"])
        asides = round(ch0["meanAsides"] * ch0["takes"] + ch1["meanAsides"] * ch1["takes"])
        notebook_takes = ch0["takesUsingNotebook"] + ch1["takesUsingNotebook"]
        silver_compromises = ch1["endings"].get("third", 0)
        milestones.append({
            "rehearsals": entry["rehearsals"],
            "mean_score": mean_score,
            "answered_questions": answered,
            "asides": asides,
            "notebook_takes": notebook_takes,
            "silver_compromises": silver_compromises,
        })
    return {
        "date": GENERATED_DATE,
        "source_study_sha256": _sha256_file(study_path),
        "source_sweep_sha256": _sha256_file(sweep_path),
        "unique_lines_total": sweep["full"]["differentLines"],
        "unique_lines_by_200": sweep["voiceAndProvenance"]["distinctLinesByRehearsal200"],
        "last_new_line_at": sweep["voiceAndProvenance"]["lastNewLineAt"],
        "all_seats_know_all_facts_after": sweep["voiceAndProvenance"]["allSeatsKnowAllFactsAfter"],
        "milestones": milestones,
    }


def build_book_studio_sample():
    """Public fictional Book Studio demo from tracked examples/book-studio/book.json only."""
    sample_path = SCRIPT_DIR / "examples" / "book-studio" / "book.json"
    book = json.loads(sample_path.read_text(encoding="utf-8"))
    start = initial_state(book)
    branches = []
    for label, seed_scene1 in (("silent_print_branch", 0), ("sound_print_branch", 4)):
        t1 = perform_scene(book, start, 0, seed_scene1, history=())
        t2 = perform_scene(book, t1["state"], 1, 0, history=(t1,))
        branches.append({
            "branch_id": label,
            "scene1_seed": seed_scene1,
            "scene2_seed": 0,
            "reel_after_scene1": t1["state"]["locations"]["booth"]["reel"],
            "jo_knows_three_taps": "three-taps" in t2["state"]["knowledge"]["jo"],
            "kit_knows_three_taps": "three-taps" in t2["state"]["knowledge"]["kit"],
            "takes": [
                {
                    "scene": t1["scene"], "title": t1["title"], "seed": t1["seed"],
                    "events": [
                        {"id": e["id"], "kind": e["kind"], "actor": e["actor"], "text": e["text"],
                         "witnesses": e["witnesses"], "refs": e["refs"]}
                        for e in t1["events"]
                    ],
                },
                {
                    "scene": t2["scene"], "title": t2["title"], "seed": t2["seed"],
                    "events": [
                        {"id": e["id"], "kind": e["kind"], "actor": e["actor"], "text": e["text"],
                         "witnesses": e["witnesses"], "refs": e["refs"]}
                        for e in t2["events"]
                    ],
                },
            ],
        })
    return {
        "date": GENERATED_DATE,
        "title": book["title"],
        "source_file": "social-deduction-lab/examples/book-studio/book.json",
        "source_sha256": _sha256_file(sample_path),
        "public_sample_note": (
            "Fictional public example proving witnessed fact transfer and epistemic isolation."
        ),
        "branches": branches,
    }


def build_study_summary():
    """Build study_summary.json keeping negative findings front and center beside positive ablations."""
    sweep_path = RESULTS_DIR / "lanternhold-1000-sweep.json"
    study_path = RESULTS_DIR / "lanternhold-1000-study.json"
    leaf_path = RESULTS_DIR / "lanternhold-leaf-nudge.json"
    mem_path = RESULTS_DIR / "social-memory.json"
    ferry_path = EXPERIMENTS_DIR / "emotions-100.json"
    silas_path = EXPERIMENTS_DIR / "silas-2335.json"

    sweep = json.loads(sweep_path.read_text(encoding="utf-8"))
    study = json.loads(study_path.read_text(encoding="utf-8"))
    leaf = json.loads(leaf_path.read_text(encoding="utf-8"))
    social_mem = json.loads(mem_path.read_text(encoding="utf-8"))
    ferry = json.loads(ferry_path.read_text(encoding="utf-8"))

    priority_pairs = [p for m in sweep["speakerPriority"] for p in m["pairs"]]
    priority_event_diffs = sum(not p["samePlayerEvents"] for p in priority_pairs)
    priority_ending_diffs = sum(p["prioritizedEnding"] != p["ordinaryEnding"] for p in priority_pairs)
    priority_answers = sum(p["prioritizedAnswers"] for p in priority_pairs)
    ordinary_answers = sum(p["ordinaryAnswers"] for p in priority_pairs)

    leaf_fresh = leaf["panels"][0]["paired"]
    leaf_rehearsed = leaf["panels"][1]["paired"]
    total_leaf_pairs = sum(len(panel["takes"]) for panel in leaf["panels"])
    total_leaf_invitations = leaf_fresh["invitations"] + leaf_rehearsed["invitations"]
    total_leaf_accepted = leaf_fresh["accepted"] + leaf_rehearsed["accepted"]
    total_leaf_changes = (
        leaf_fresh["actorDialogueChanged"] + leaf_rehearsed["actorDialogueChanged"]
        + len(leaf_fresh["endingChanged"]) + len(leaf_rehearsed["endingChanged"])
        + len(leaf_fresh["verifiedAnswerGains"]) + len(leaf_rehearsed["verifiedAnswerGains"])
    )

    ferry_transcripts = len({json.dumps(r["log"]) for r in ferry["runs"]})
    ferry_actions = len({
        json.dumps([e.get("actionId") for e in r["log"] if e.get("actionId")])
        for r in ferry["runs"]
    })
    ferry_endings = len({r["ending"] for r in ferry["runs"]})

    silver_final = study["milestones"][-1]["chapters"][1]["summary"]
    silver_craft_only = study["controls"]["craftOnly"][1]["summary"]
    transfer_before = study["transfer"]["before"]["summary"]
    transfer_after = study["transfer"]["after"]["summary"]

    return {
        "schema_version": "study-summary.v1",
        "project_id": "lanternhold",
        "date": GENERATED_DATE,
        "measurement_conditions": (
            "All archived measurements use deterministic local policies and seeded authored moves "
            "with zero LLM calls and zero human reader preference ballots."
        ),
        "negative_findings": {
            "unique_line_ceiling": {
                "headline": "1,000 rehearsals (12,000 choices) produced 1,000 action sequences from only 101 unique lines",
                "rehearsals": sweep["full"]["games"],
                "unique_actor_move_sequences": sweep["full"]["differentActorMoveSequences"],
                "unique_spoken_lines": sweep["full"]["differentLines"],
                "lines_seen_by_rehearsal_200": sweep["voiceAndProvenance"]["distinctLinesByRehearsal200"],
                "last_new_line_at_rehearsal": sweep["voiceAndProvenance"]["lastNewLineAt"],
                "distinct_answer_lines_used_across_2219_replies": sweep["full"]["lineCountsByKind"]["answer"],
                "total_answer_moves": sweep["full"]["counts"]["answer"],
            },
            "false_credit_motive_reply": {
                "headline": "Inez earned legacy answer credit 215 times replying about chalk signs after already learning the map clause",
                "question": sweep["voiceAndProvenance"]["knownMarginQuestion"],
                "irrelevant_motive_reply_count": sum(sweep["voiceAndProvenance"]["knownMarginResponses"].values()),
            },
            "leaf_v1_null_result": {
                "headline": "DM leaf-v1 invitation changed 0 answers, 0 actor lines, and 0 endings across 64 matched pairs",
                "matched_pairs": total_leaf_pairs,
                "invitations_offered": total_leaf_invitations,
                "invitations_fresh": leaf_fresh["invitations"],
                "invitations_rehearsed": leaf_rehearsed["invitations"],
                "invitations_accepted": total_leaf_accepted,
                "invitations_passed": leaf_fresh["passed"] + leaf_rehearsed["passed"],
                "total_dialogue_answer_or_ending_changes": total_leaf_changes,
            },
            "held_out_ferry_collapse": {
                "headline": "1,000-rehearsal cast collapsed to 32/32 identical tied-up endings on held-out ferry despite 3.97/4 craft",
                "takes": transfer_after["takes"],
                "fresh_mean_craft_score": transfer_before["meanScore"],
                "fresh_endings": transfer_before["endings"],
                "rehearsed_mean_craft_score": transfer_after["meanScore"],
                "rehearsed_endings": transfer_after["endings"],
            },
            "dm_speaker_priority_weak_lever": {
                "headline": "DM speaking-order priority shifted event order in 298/576 runs but changed endings only twice",
                "paired_comparisons": len(priority_pairs),
                "event_sequence_changes": priority_event_diffs,
                "ending_changes": priority_ending_diffs,
                "prioritized_answers": priority_answers,
                "ordinary_order_answers": ordinary_answers,
            },
            "human_preference_gap": {
                "headline": "0 human reader preference ballots collected to date; automated craft scores do not establish reader quality",
                "ballots_collected": 0,
            },
        },
        "positive_ablations": {
            "night_ledger_memory_ablation": {
                "headline": "Removing a cited hall exchange from the acting resident's memory changed 134/173 decisions vs. 0 when clearing peers' memories",
                "breakfast_decisions": social_mem["counts"]["breakfast_decisions"],
                "decisions_citing_hall_memory": social_mem["counts"]["decisions_citing_hall_memory"],
                "actor_memory_ablation_changes": social_mem["counts"]["different_choice_without_that_memory"],
                "peer_memory_ablation_changes": social_mem["counts"]["different_choice_without_others_private_memories"],
            },
            "borrowed_lore_causal_impact": {
                "headline": "749/1,000 rehearsals used source-traced borrowed lore; removing one borrowed fact flipped 252 endings",
                "rehearsals_using_borrowed_lore": sweep["full"]["counts"]["hasNotebook"],
                "borrowed_lines_all_source_traced": sweep["full"]["counts"]["notebookLines"],
                "continuity_errors": sweep["full"]["counts"]["continuityErrors"],
                "endings_flipped_by_removing_one_borrowed_fact": sweep["full"]["counts"]["pivotalNotebook"],
                "silver_map_two_road_compromises_craft_only": silver_craft_only["endings"].get("third", 0),
                "silver_map_two_road_compromises_with_notebooks": silver_final["endings"].get("third", 0),
                "silver_map_takes_evaluated": silver_final["takes"],
            },
            "ferry_personality_and_checkpoint_fork": {
                "headline": "100 personality-slider casts produced 91 transcripts and 41 endings; Silas checkpoint forked cleanly across 6 fresh-process replays",
                "variants_tested": len(ferry["runs"]),
                "distinct_transcripts": ferry_transcripts,
                "distinct_action_sequences": ferry_actions,
                "distinct_endings": ferry_endings,
                "silas_checkpoint_id": "silas-2335",
                "silas_verified_fresh_process_replays": 6,
                "silas_arms": ["silence", "watch", "fog"],
            },
        },
        "source_receipts": {
            "social-deduction-lab/results/lanternhold-1000-sweep.json": _sha256_file(sweep_path),
            "social-deduction-lab/results/lanternhold-1000-study.json": _sha256_file(study_path),
            "social-deduction-lab/results/lanternhold-leaf-nudge.json": _sha256_file(leaf_path),
            "social-deduction-lab/results/social-memory.json": _sha256_file(mem_path),
            "last-ferry/experiments/emotions-100.json": _sha256_file(ferry_path),
            "last-ferry/experiments/silas-2335.json": _sha256_file(silas_path),
        },
    }


def build_silas_fork_snapshot():
    """Export the verified Silas checkpoint snapshot for static live-cutaway counterfactual forks."""
    source = EXPERIMENTS_DIR / "silas-2335.json"
    snap = json.loads(source.read_text(encoding="utf-8"))
    return {
        "date": GENERATED_DATE,
        "source_file": "last-ferry/experiments/silas-2335.json",
        "source_sha256": _sha256_file(source),
        "stateHash": snap["stateHash"],
        "rulesHash": snap["rulesHash"],
        "prefixHash": snap["prefixHash"],
        "variant": snap["variant"],
        "nextActorId": snap["nextActorId"],
        "state": snap["state"],
    }


ASTRO_PUBLIC_FILES = [
    "index.html", "styles.css", "quay-stage.css", "trials.css",
    "engine.js", "variants.js", "quay-stage.js", "app.js", "trials.js", "ferry-loader.js",
    "harbor-hero.svg",
    "fantasy.html", "fantasy.css", "lanternhold-visuals.css", "blind-ballot-widget.css", "evidence-strip.css",
    "fantasy-stage.js", "lanternhold-visuals.js", "blind-ballot-widget.js", "evidence-strip.js",
    "lanternhold-hero.svg",
    "emotions-100.html", "emotions-100.css", "emotions-100.js",
]


def build_astro_pack_manifest(static_files_map):
    """Build exact allowlist manifest of public-safe files to copy into public/sim/lanternhold/."""
    entries = []
    for rel in ASTRO_PUBLIC_FILES:
        path = LAST_FERRY / rel
        raw = path.read_bytes()
        entries.append({
            "path": rel,
            "bytes": len(raw),
            "gzip_bytes": len(gzip.compress(raw, compresslevel=9)),
            "sha256": _sha256_bytes(raw),
        })
    for target, raw in sorted(static_files_map.items()):
        rel = target.relative_to(LAST_FERRY).as_posix()
        entries.append({
            "path": rel,
            "bytes": len(raw),
            "gzip_bytes": len(gzip.compress(raw, compresslevel=9)),
            "sha256": _sha256_bytes(raw),
        })
    return {
        "schema_version": "astro-pack-manifest.v1",
        "project_id": "lanternhold",
        "target_route": "/sim/lanternhold/",
        "date": GENERATED_DATE,
        "csp_policy": "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'",
        "excluded_patterns": [
            "server.py", "test_*.py", "*.cjs", "experiments/",
        ],
        "file_count": len(entries),
        "total_bytes": sum(e["bytes"] for e in entries),
        "total_gzip_bytes": sum(e["gzip_bytes"] for e in entries),
        "files": entries,
    }


def generate_bundle_files():
    """Return mapping of Path -> exact serialized UTF-8 bytes for every static artifact."""
    files = {}
    prod_entries = []
    take3_prod = None

    for spec in FEATURED_PRODUCTIONS:
        result = production(
            spec["world"], spec["take"], spec["rehearsals"], spec["chapter"],
            answer_rules=spec["answers"], director_nudge=spec["nudge"],
        )
        if spec["id"] == "w17-c2-t3-r1000":
            take3_prod = result
        rel_path = f"productions/{spec['id']}.json"
        raw = _compact_json(result)
        files[STATIC_DIR / rel_path] = raw
        prod_entries.append({
            "id": spec["id"],
            "label": spec["label"],
            "description": spec["description"],
            "world": spec["world"],
            "chapter": spec["chapter"],
            "take": spec["take"],
            "rehearsals": spec["rehearsals"],
            "answers": spec["answers"],
            "nudge": spec["nudge"],
            "default": spec["default"],
            "path": rel_path,
            "bytes": len(raw),
            "gzip_bytes": len(gzip.compress(raw, compresslevel=9)),
            "sha256": _sha256_bytes(raw),
        })

    artifacts = {
        "blind-ballot-schema.json": _canonical_json(build_blind_ballot_schema()),
        "silver-map-blind-ballot.json": _canonical_json(build_silver_map_blind_ballot(17)),
        "fresh-vs-rehearsed-blind-ballot.json": _canonical_json(build_fresh_vs_rehearsed_blind_ballot(take3_prod)),
        "emotions-100-view.json": _compact_json(build_emotions_view()),
        "book-studio-sample.json": _canonical_json(build_book_studio_sample()),
        "study_summary.json": _canonical_json(build_study_summary()),
        "silas-fork-snapshot.json": _compact_json(build_silas_fork_snapshot()),
        "lanternhold-curve.json": _canonical_json(build_lanternhold_curve()),
    }
    artifact_entries = {}
    for rel_name, raw in artifacts.items():
        files[STATIC_DIR / rel_name] = raw
        artifact_entries[rel_name] = {
            "path": rel_name,
            "bytes": len(raw),
            "gzip_bytes": len(gzip.compress(raw, compresslevel=9)),
            "sha256": _sha256_bytes(raw),
        }

    manifest = {
        "schema_version": "lanternhold-static-manifest.v1",
        "project_id": "lanternhold",
        "date": GENERATED_DATE,
        "default_production_id": "w17-c2-t3-r1000",
        "blind_ballot_schema": "blind-ballot-schema.json",
        "silver_map_ballot": "silver-map-blind-ballot.json",
        "fresh_vs_rehearsed_ballot": "fresh-vs-rehearsed-blind-ballot.json",
        "study_summary": "study_summary.json",
        "emotions_view": "emotions-100-view.json",
        "book_studio_sample": "book-studio-sample.json",
        "silas_fork_snapshot": "silas-fork-snapshot.json",
        "lanternhold_curve": "lanternhold-curve.json",
        "astro_pack_manifest": "astro-pack-manifest.json",
        "productions": prod_entries,
        "artifacts": artifact_entries,
    }
    files[STATIC_DIR / "manifest.json"] = _canonical_json(manifest)
    files[STATIC_DIR / "astro-pack-manifest.json"] = _canonical_json(build_astro_pack_manifest(files))

    # ssr-verify v1.1.1 compatible Frictionless datapackage.json + SHA256SUMS.txt
    dp_resources = []
    for target, raw in sorted(files.items()):
        rel = target.relative_to(STATIC_DIR).as_posix()
        dp_resources.append({
            "name": rel.replace("/", "_").replace(".", "_"),
            "path": rel,
            "format": "json",
            "mediatype": "application/json",
            "bytes": len(raw),
            "hash": f"sha256:{_sha256_bytes(raw)}",
        })
    datapackage = {
        "profile": "data-package",
        "name": "lanternhold-static-bundle",
        "title": "Lanternhold & Book Studio Deterministic Static Receipts",
        "description": (
            "Zero-dependency deterministic static fixtures, blind-ballot.v1 ballots, "
            "and negative-finding receipts exported from thisisntjon/thevillage1."
        ),
        "version": "1.0.0",
        "created": GENERATED_DATE,
        "licenses": [{"name": "MIT", "path": "LICENSE"}],
        "resources": dp_resources,
    }
    files[STATIC_DIR / "datapackage.json"] = _canonical_json(datapackage)

    sha_lines = [
        f"{_sha256_bytes(raw)}  {target.relative_to(STATIC_DIR).as_posix()}"
        for target, raw in sorted(files.items())
    ]
    files[STATIC_DIR / "SHA256SUMS.txt"] = ("\n".join(sha_lines) + "\n").encode("utf-8")
    return files


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Verify saved static bundle matches fresh output.")
    args = parser.parse_args(argv)
    files = generate_bundle_files()
    if args.verify:
        mismatches = []
        for target, expected in sorted(files.items()):
            if not target.is_file():
                mismatches.append(f"MISSING {target.relative_to(REPO_ROOT).as_posix()}")
            elif target.read_bytes() != expected:
                mismatches.append(f"DRIFT {target.relative_to(REPO_ROOT).as_posix()}")
        if mismatches:
            for item in mismatches:
                print(item, file=sys.stderr)
            return 1
        print(f"Verified {len(files)} deterministic static bundle files in last-ferry/static-data/.")
        return 0

    PRODUCTIONS_DIR.mkdir(parents=True, exist_ok=True)
    for target, raw in sorted(files.items()):
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    print(f"Exported {len(files)} deterministic static bundle files to last-ferry/static-data/.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
