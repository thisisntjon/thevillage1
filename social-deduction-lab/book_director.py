"""Rehearse one book scene with a continuity briefing and an independent integrity review."""

import argparse
import json
from pathlib import Path
import sys

from book_continuity import continuity_brief, continuity_review, format_handoff
from book_snitch import audit_project, audit_save
from book_studio import load_workspace, next_record, world_of


def direct_rehearsal(project, seed):
    """Hand the director a private preview. Existing cast policies resolve the actions."""
    try:
        book, save = load_workspace(project)
    except (OSError, ValueError, KeyError, TypeError) as error:
        evidence = audit_project(project)
        return {"status": "needsReview", "message": str(error), "integrity": evidence}
    before = continuity_brief(book, save)
    if before["nextScene"] is None:
        audit = audit_save(book, save)
        return {"status": "complete" if audit["status"] == "clear" else "needsReview",
                "directorBrief": before, "integrity": audit}
    views = {actor: continuity_brief(book, save, actor) for actor in before["nextScene"]["cast"]}
    record, state = next_record(book, save, seed)
    candidate = dict(save, worlds={**save["worlds"], record["world"]: world_of(book)},
                     takes=[*save["takes"], record], state=state)
    audit = audit_save(book, candidate)
    if audit["status"] != "clear":
        return {"status": "needsReview", "directorBrief": before, "integrity": audit}
    return {"status": "preview", "directorBrief": before, "actorBriefs": views, "preview": record,
            "continuityUpdate": continuity_review(book, candidate), "integrity": audit}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        result = direct_rehearsal(args.project, args.seed)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(2, f"Director could not complete the preview: {error}\n")
    if args.json:
        print(json.dumps(result, ensure_ascii=True, indent=2, allow_nan=False))
    else:
        if "directorBrief" in result:
            print(format_handoff(result["directorBrief"]))
        if "continuityUpdate" in result:
            print(format_handoff(result["continuityUpdate"]))
        integrity = result["integrity"]
        print(f"{result['status']} | {integrity['status']} | {integrity['checkedTakes']} takes checked")
        if "message" in result:
            print(result["message"])
        for issue in integrity["findings"]:
            print(f"{issue['owner']} | {issue['code']} | {issue['event']} | {issue['dmAction']}")
        if result["status"] == "preview":
            print(f"Preview take ID: {result['preview']['takeId']}")
    return {"clear": 0, "flagged": 1, "unverified": 2}[result["integrity"]["status"]]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
