"""Stage the silver-map question from the same checkpoint under three hearing conditions."""

from random import Random

from fantasy_rehearsal import _available_premise
from fantasy_world import make_plan
from story_answers import answer_options, factual_credit
from story_engine import NAMES, _brief, _metrics, _options


def _checkpoint(world_seed):
    plan = make_plan(world_seed, 2)
    premise = _available_premise(plan, [{} for _ in NAMES])
    premise["answerRules"] = "source-v1"
    clause = next(fact for fact in plan["world"]["facts"] if fact["id"].endswith("/fact/map-margin"))
    wizard, ranger = clause["keeper"], premise["owner"]
    question = {
        "id": "e1", "scene": 2, "kind": "ask", "refs": [],
        "actor": wizard, "speaker": NAMES[wizard], "target": ranger,
        "questionTopic": "map-margin", "text": premise["questions"][wizard],
    }
    disclosure = {
        "id": "e2", "scene": 2, "kind": "disclose", "refs": [],
        "actor": wizard, "speaker": NAMES[wizard], "text": clause["text"],
        "factId": clause["id"], "loreSource": clause["source"], "unlocks": True,
        "witnesses": list(range(len(NAMES))),
    }
    return premise, question, disclosure


def _archived_reply(premise, question, ledger):
    legacy = dict(premise)
    del legacy["answerRules"]
    seat = question["target"]
    # The archived engine offers exactly one response to an outstanding question.
    # Hold the choice to answer fixed, just as in the experimental readings.
    options = _options(_brief(legacy, seat), ledger, question["scene"], Random(0))
    reply = next(option for option in options if option["move"] == "answer")
    return {
        "text": reply["text"], "refs": reply["refs"], "answerMode": "motive",
        "answerSource": "the ranger’s assigned motive in the archived story rules",
        "answerVisibility": "role-card", "answerFactId": None,
        "sourceEventId": None, "sourceSpeaker": NAMES[seat],
        "questionId": question["id"], "questionTopic": question["questionTopic"],
    }


def _read_case(case_id, title, setup, premise, question, ledger):
    seat = question["target"]
    # Keep the delivery choice fixed. Each reading uses the first available
    # reply to the question, with the archived response matched on hearing.
    archived = case_id == "archived"
    reply = (_archived_reply(premise, question, ledger) if archived
             else answer_options(_brief(premise, seat), question, ledger)[0])
    answer = {**reply, "id": f"e{len(ledger)+1}", "scene": question["scene"],
              "kind": "answer", "actor": seat, "speaker": NAMES[seat]}
    source = next((event for event in ledger if event["id"] == reply["sourceEventId"]), None)
    result = {
        "id": case_id, "title": title, "setup": setup,
        "answerRules": "archive" if archived else "source-v1",
        "hearingCondition": "witnessed" if archived else case_id,
        **reply, "factualCredit": factual_credit(answer, question, ledger, premise),
        "sourceText": source["text"] if source is not None else None,
    }
    if archived:
        result["legacyAnswerCredit"] = bool(_metrics((*ledger, answer), premise["owner"])["answered_questions"])
    return result


def readthrough(world_seed=17):
    """Return matched readings of one question using only the current continuation's events."""
    premise, question, disclosure = _checkpoint(world_seed)
    speaker, asker = NAMES[question["target"]], question["speaker"]
    checkpoint = (question,)
    before = _read_case(
        "before", "Before the leaf is read",
        f"{asker} holds the folded leaf. {speaker} answers before anyone reads it aloud.",
        premise, question, checkpoint,
    )
    heard = (*checkpoint, disclosure)
    heard_setup = f"{asker} unfolds the leaf and reads the mapwright’s words. {speaker} is at the table."
    witnessed = _read_case("witnessed", "After the reading", heard_setup, premise, question, heard)
    archived = _read_case("archived", "After the reading, archived rules", heard_setup, premise, question, heard)
    discarded = _read_case(
        "discarded", "After returning to the checkpoint",
        f"The take where {asker} read the leaf has been set aside. Here, the leaf is still folded.",
        premise, question, checkpoint,
    )
    return {"worldSeed": world_seed, "question": question["text"], "speaker": speaker,
            "asker": asker, "cases": [before, witnessed, discarded], "archived": archived}
