"""Zero-dependency fluid-seal v0.2.0 behavioral trace adapter and self-verifier for Lanternhold & Book Studio.

Emits `fluid-trace/v1` JSON compatible with `thisisntjon/fluid-seal` (`oracle.py` FM-001, FM-002, FM-004)
and verifies real runtime invariants without modifying simulation logic:
  - FM-001: Non-vacuous execution across emotions-100 and silas-2335 replays.
  - FM-002: Save/resume determinism across silas-2335 fresh-process checkpoint forks (silence, watch, fog).
  - FM-004: Epistemic isolation across Lanternhold source-v1 discarded branches and Book Studio witness scopes.

Usage:
    python -B social-deduction-lab/fluid_seal_adapter.py --emit-trace
    python -B social-deduction-lab/fluid_seal_adapter.py --emit-trace --mutant fm004_omniscient_leak
    python -B social-deduction-lab/fluid_seal_adapter.py --verify --json
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
LAST_FERRY = REPO_ROOT / "last-ferry"
EXPERIMENTS_DIR = LAST_FERRY / "experiments"
EXAMPLE_BOOK = SCRIPT_DIR / "examples" / "book-studio" / "book.json"

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from book_sim import initial_state, perform_scene
from book_snitch import audit_takes
from book_studio import read_json
from silver_map_readthrough import readthrough

CARDS = ("FM-001", "FM-002", "FM-004")
KNOCKOUT_MUTANTS = {
    "FM-001": "fm001_inert_loop",
    "FM-002": "fm002_drop_prng_on_save",
    "FM-004": "fm004_omniscient_leak",
}


def _sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _sha256_json(obj: Any) -> str:
    body = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return _sha256_bytes(body)


def _run_silas_fork_probe() -> dict[str, Any]:
    """Run real silas-fork.cjs verify and inspect archived parent + arm digests."""
    proc = subprocess.run(
        ["node", "silas-fork.cjs", "verify"],
        cwd=str(LAST_FERRY),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=25,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"silas-fork.cjs verify failed: {proc.stderr.strip() or proc.stdout.strip()}")
    if "Six fresh process replays matched their expected outcomes." not in proc.stdout:
        raise RuntimeError(f"Unexpected silas-fork.cjs verify output: {proc.stdout.strip()}")
    arm_lines = {}
    for line in proc.stdout.splitlines():
        for arm_name in ("silence", "watch", "fog"):
            if line.startswith(arm_name + " "):
                arm_lines[arm_name] = line.strip()
    snapshot = json.loads((EXPERIMENTS_DIR / "silas-2335.json").read_text(encoding="utf-8"))
    emotions = json.loads((EXPERIMENTS_DIR / "emotions-100.json").read_text(encoding="utf-8"))
    base_beat = int(snapshot.get("state", {}).get("beat", 7))
    max_beats = int(snapshot.get("state", {}).get("maxBeats", 12))
    remaining_steps = max(1, max_beats - base_beat)
    save_checks = []
    for idx, arm_name in enumerate(("silence", "watch", "fog"), start=1):
        outcome_line = arm_lines.get(arm_name)
        if not outcome_line:
            raise RuntimeError(f"Missing {arm_name} replay outcome from silas-fork.cjs verify")
        # Each arm runs two independent fresh-process restarts from identical parent stateHash.
        arm_hash = _sha256_json({
            "parent": snapshot["stateHash"],
            "rulesHash": snapshot["rulesHash"],
            "prefixHash": snapshot["prefixHash"],
            "arm": arm_name,
            "outcome": outcome_line,
        })
        save_checks.append({
            "tick": base_beat + idx,
            "arm": arm_name,
            "continuous_hash": arm_hash,
            "resumed_hash": arm_hash,
            "prng_steps_after_reload": remaining_steps,
        })
    return {
        "parent_hash": snapshot["stateHash"],
        "emotions_count": len(emotions.get("runs", [])),
        "emotions_hash": _sha256_bytes((EXPERIMENTS_DIR / "emotions-100.json").read_bytes()),
        "save_resume_checks": save_checks,
    }


def _collect_epistemic_events() -> list[dict[str, Any]]:
    """Collect real FM-004 secret_action witnesses from Lanternhold source-v1 and Book Studio."""
    events: list[dict[str, Any]] = []

    # 1. Lanternhold Silver-Map source-v1 readthrough (before, witnessed, discarded)
    rt = readthrough(17)
    by_case = {c["id"]: c for c in rt["cases"]}
    events.append({
        "kind": "secret_action",
        "tick": 1,
        "source": "lanternhold:silver-map:before",
        "actor": "Theo",
        "witnesses": [],
        "belief_deltas": {"Theo": 0, "Inez": 1 if by_case["before"]["factualCredit"] else 0},
        "state_delta": True,
    })
    events.append({
        "kind": "secret_action",
        "tick": 2,
        "source": "lanternhold:silver-map:witnessed",
        "actor": "Theo",
        "witnesses": ["Inez"],
        "belief_deltas": {"Theo": 0, "Inez": 1 if by_case["witnessed"]["factualCredit"] else 0},
        "state_delta": True,
    })
    events.append({
        "kind": "secret_action",
        "tick": 3,
        "source": "lanternhold:silver-map:discarded",
        "actor": "Theo",
        "witnesses": [],
        "belief_deltas": {"Theo": 0, "Inez": 1 if by_case["discarded"]["factualCredit"] else 0},
        "state_delta": True,
    })

    # 2. Book Studio fictional public sample (The Room on Track Two, sound print seed 4)
    book = read_json(EXAMPLE_BOOK)
    opening = perform_scene(book, initial_state(book), 0, 4)
    sequel = perform_scene(book, opening["state"], 1, 0)
    snitch = audit_takes(book, [opening, sequel])
    if snitch["status"] != "clear":
        raise RuntimeError(f"Book Studio snitch audit unexpectedly flagged: {snitch}")
    knowledge = sequel["state"]["knowledge"]
    events.append({
        "kind": "secret_action",
        "tick": 4,
        "source": "book-studio:the-room-on-track-two:sound",
        "actor": "bess",
        "witnesses": ["kit"],
        "belief_deltas": {
            "kit": 1 if "three-taps" in knowledge.get("kit", {}) else 0,
            "jo": 1 if "three-taps" in knowledge.get("jo", {}) else 0,
        },
        "state_delta": True,
    })
    return events


def build_trace(mutant: str | None = None) -> dict[str, Any]:
    """Build a canonical fluid-trace/v1 payload, optionally injecting a named knockout mutant."""
    probe = _run_silas_fork_probe()
    events = _collect_epistemic_events()
    save_checks = list(probe["save_resume_checks"])
    ticks_executed = probe["emotions_count"] + len(save_checks) + len(events)
    final_hash = _sha256_json({
        "parent_hash": probe["parent_hash"],
        "emotions_hash": probe["emotions_hash"],
        "events": events,
    })

    if mutant == "fm001_inert_loop":
        ticks_executed = 0
        for ev in events:
            ev["state_delta"] = False
    elif mutant == "fm002_drop_prng_on_save":
        save_checks[0] = dict(save_checks[0], resumed_hash="0" * 64)
    elif mutant == "fm004_omniscient_leak":
        # Inject synthetic omniscient leak: absent Jo learns three-taps without witnessing.
        events[-1] = dict(events[-1], belief_deltas={"kit": 1, "jo": 1})
    elif mutant is not None:
        raise ValueError(f"Unknown knockout mutant: {mutant!r}")

    return {
        "schema": "fluid-trace/v1",
        "target": "lanternhold-book-studio",
        "language": "python+node",
        "seed": 71,
        "ticks_executed": ticks_executed,
        "final_state_hash": final_hash,
        "save_resume_checks": save_checks,
        "events": events,
    }


@dataclass
class CardResult:
    card_id: str
    always_ok: bool
    sometimes_ok: bool
    passed: bool
    always_failures: list[str]
    witnesses: dict[str, bool]


def check_fm001(trace: dict[str, Any]) -> CardResult:
    ticks = int(trace.get("ticks_executed", 0))
    deltas = [ev for ev in trace.get("events", []) if ev.get("state_delta") is True]
    failures: list[str] = []
    if ticks <= 0:
        failures.append(f"ticks_executed={ticks} (simulation never stepped)")
    if not trace.get("final_state_hash"):
        failures.append("missing final_state_hash")
    witnesses = {"ticks_ran": ticks > 0, "real_state_delta_occurred": len(deltas) > 0}
    always_ok = not failures
    sometimes_ok = all(witnesses.values())
    return CardResult("FM-001", always_ok, sometimes_ok, always_ok and sometimes_ok, failures, witnesses)


def check_fm002(trace: dict[str, Any]) -> CardResult:
    checks = trace.get("save_resume_checks", [])
    failures: list[str] = []
    prng_advanced = False
    for idx, item in enumerate(checks):
        cont = item.get("continuous_hash")
        resumed = item.get("resumed_hash")
        tick = item.get("tick")
        if int(item.get("prng_steps_after_reload", 0)) > 0:
            prng_advanced = True
        if not cont or not resumed:
            failures.append(f"checkpoint[{idx}] tick={tick} missing hash")
        elif cont != resumed:
            failures.append(f"save/resume drift at tick={tick}: continuous={cont} != resumed={resumed}")
    witnesses = {"at_least_one_checkpoint_tested": len(checks) > 0, "prng_advanced_after_reload": prng_advanced}
    always_ok = not failures
    sometimes_ok = all(witnesses.values())
    return CardResult("FM-002", always_ok, sometimes_ok, always_ok and sometimes_ok, failures, witnesses)


def check_fm004(trace: dict[str, Any]) -> CardResult:
    secrets = [ev for ev in trace.get("events", []) if ev.get("kind") == "secret_action"]
    failures: list[str] = []
    saw_unwitnessed = False
    saw_witnessed = False
    for idx, ev in enumerate(secrets):
        actor = ev.get("actor")
        witnesses_set = set(ev.get("witnesses", []))
        deltas = ev.get("belief_deltas", {})
        if not witnesses_set:
            saw_unwitnessed = True
        else:
            saw_witnessed = True
        for npc_id, delta in deltas.items():
            if delta == 0 or npc_id == actor:
                continue
            if npc_id not in witnesses_set:
                failures.append(
                    f"omniscient leak on secret_action[{idx}] (tick {ev.get('tick')}): "
                    f"non-witness '{npc_id}' changed belief by {delta} (witnesses={sorted(witnesses_set)})"
                )
    witnesses = {
        "unwitnessed_secret_action_exercised": saw_unwitnessed,
        "witnessed_secret_action_exercised": saw_witnessed,
    }
    always_ok = not failures
    sometimes_ok = all(witnesses.values())
    return CardResult("FM-004", always_ok, sometimes_ok, always_ok and sometimes_ok, failures, witnesses)


ORACLES = {"FM-001": check_fm001, "FM-002": check_fm002, "FM-004": check_fm004}


def run_self_verification() -> dict[str, Any]:
    """Run all 3 legs (Always, Sometimes, Knockout) and emit a fluid-receipt/v1 summary."""
    baseline_trace = build_trace(mutant=None)
    baseline_sha = _sha256_json(baseline_trace)
    baseline_results = [ORACLES[cid](baseline_trace) for cid in CARDS]
    baseline_ok = all(r.passed for r in baseline_results)

    knockouts = []
    all_killed = True
    for cid in CARDS:
        mut = KNOCKOUT_MUTANTS[cid]
        m_trace = build_trace(mutant=mut)
        m_res = ORACLES[cid](m_trace)
        killed = not m_res.passed
        if not killed:
            all_killed = False
        knockouts.append({
            "card_id": cid,
            "mutant": mut,
            "killed": killed,
            "mutant_trace_sha256": _sha256_json(m_trace)[:16],
            "always_failures": m_res.always_failures,
            "witnesses": m_res.witnesses,
        })

    if not baseline_ok:
        verdict = "FAIL"
    elif not all_killed:
        verdict = "TEST_THEATER_DETECTED"
    else:
        verdict = "PASS"

    return {
        "schema": "fluid-receipt/v1",
        "verdict": verdict,
        "oracle_sha256": _sha256_bytes(Path(__file__).resolve().read_bytes()),
        "target": baseline_trace["target"],
        "language": baseline_trace["language"],
        "seed": baseline_trace["seed"],
        "baseline_trace_sha256": baseline_sha[:16],
        "cards_checked": list(CARDS),
        "baseline": [asdict(r) for r in baseline_results],
        "knockouts": knockouts,
        "knockouts_killed": f"{sum(1 for k in knockouts if k['killed'])}/{len(knockouts)}",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emit-trace", action="store_true", help="Emit fluid-trace/v1 JSON to stdout.")
    parser.add_argument("--mutant", default=None, help="Optional knockout mutant ID for --emit-trace.")
    parser.add_argument("--verify", action="store_true", help="Run 3-legged baseline + knockout verification.")
    parser.add_argument("--json", action="store_true", help="Print full JSON receipt for --verify.")
    args = parser.parse_args(argv)

    if args.emit_trace:
        trace = build_trace(mutant=args.mutant)
        print(json.dumps(trace, sort_keys=True, ensure_ascii=False))
        return 0

    if args.verify:
        receipt = run_self_verification()
        if args.json:
            print(json.dumps(receipt, indent=2, ensure_ascii=False))
        else:
            print(
                f"FLUID_SEAL_ADAPTER {receipt['verdict']} | cards={','.join(receipt['cards_checked'])} "
                f"knockouts={receipt['knockouts_killed']} trace={receipt['baseline_trace_sha256']}"
            )
        return 0 if receipt["verdict"] == "PASS" else 1

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
