from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from book_sim import initial_state, perform_scene, validate_book
from book_snitch import audit_project, audit_takes
from book_studio import load_workspace, select
from test_book_studio import example


def packet():
    book = example()
    scene = book["scenes"][1]
    for role in ("kit", "jo"):
        card = next(a for a in book["cast"] if a["id"] == role)
        card["priorities"].update({"ask": 0, "explain": 0, "decline": 0})
    book["locations"][0]["conditions"]["turn"] = "question"
    alternatives = [
        {"id": "needs-help", "text": "I think the audience needs help.", "evidence": [{"action": "tell-kit", "weight": 0.5}]},
        {"id": "wants-space", "text": "I think the audience wants space.", "evidence": []},
    ]
    scene["interpretations"] = [{"actor": actor, "alternatives": deepcopy(alternatives)} for actor in ("kit", "jo")]
    scene["beats"] = [{"pressure": "Kit looks at the seats."}, {"pressure": "Jo turns.",
                      "cue": {"requires": {"turn": "asked"}, "set": {"turn": "answer"}, "text": "She can answer."}}]
    scene["actions"] = [{"id": "ask-" + a["id"], "actor": "kit", "tag": "ask", "text": "Kit asks " + a["id"],
                         "requires": {"turn": "question"}, "set": {"turn": "asked"},
                         "requiresInterpretation": a["id"]} for a in alternatives]
    scene["actions"].extend({"id": tag, "actor": "jo", "tag": tag, "text": "Jo will " + tag,
                             "requires": {"turn": "answer"}} for tag in ("explain", "decline"))
    scene["heardResponses"] = [{"actor": "jo", "heardAction": "ask-needs-help", "tag": "explain", "weight": 1},
                              {"actor": "jo", "heardAction": "ask-wants-space", "tag": "decline", "weight": 1}]
    return book


def opening(book):
    return perform_scene(book, initial_state(book), 0, 4)


def continue_take(book, first, seed):
    return perform_scene(book, first["state"], 1, seed, history=[first])


class InterpretationTests(unittest.TestCase):
    def test_private_inferences_use_witnessed_evidence_and_never_publish_motives(self):
        book = packet()
        first = opening(book)
        heard = next(e for e in first["events"] if e.get("action") == "tell-kit")
        take = continue_take(book, first, 6)
        beliefs = take["state"]["interpretations"]
        self.assertEqual([e["event"] for e in beliefs["kit"]["consideredEvidence"]], [heard["id"]])
        self.assertEqual(beliefs["jo"]["consideredEvidence"], [])
        self.assertNotIn("interpretations", first["state"])
        private_strings = [v["text"] for v in book["scenes"][1]["interpretations"][0]["alternatives"]]
        for text in private_strings:
            self.assertNotIn(text, json.dumps(take["events"]))
        self.assertEqual(take["state"]["knowledge"], first["state"]["knowledge"])
        self.assertEqual(take, continue_take(book, first, 6))
        self.assertEqual(audit_takes(book, [first, take])["status"], "clear")
        altered = deepcopy(take)
        altered["state"]["interpretations"]["jo"]["consideredEvidence"] = beliefs["kit"]["consideredEvidence"]
        self.assertEqual(audit_takes(book, [first, altered])["status"], "flagged")
        with self.assertRaisesRegex(ValueError, "ordered selected history"):
            perform_scene(book, first["state"], 1, 6)
        other = perform_scene(book, initial_state(book), 0, 0)
        with self.assertRaisesRegex(ValueError, "another branch state"):
            perform_scene(book, first["state"], 1, 6, history=[other])

    def test_forcing_a_question_preserves_private_reading_and_ablation_erases_reply_effect(self):
        book = packet()
        first = opening(book)
        controlled = {}
        for question in ("needs-help", "wants-space"):
            version = deepcopy(book)
            scene = version["scenes"][1]
            for action in scene["actions"][:2]:
                del action["requiresInterpretation"]
                if action["id"] != "ask-" + question:
                    action["requires"]["turn"] = "unused"
            controlled[question] = version
        for seed in (0, 4, 6):
            free = continue_take(book, first, seed)
            opinions = free["state"]["interpretations"]
            lifted = []
            for question, version in controlled.items():
                result = continue_take(version, first, seed)
                self.assertEqual(result["state"]["interpretations"], opinions)
                spoken, answer = [e for e in result["events"] if e["kind"] == "act"]
                self.assertIn(spoken["id"], answer["refs"])
                self.assertEqual(answer["heardResponses"][0]["event"], spoken["id"])
                self.assertEqual(answer["action"], "explain" if question == "needs-help" else "decline")
                if opinions["kit"]["id"] == question:
                    self.assertEqual(free, result)
                if seed == 0 and question == "needs-help":
                    tagged = deepcopy(result)
                    public_reply = next(e for e in tagged["events"] if e.get("action") == "explain")
                    prior_unheard = next(e for e in first["events"] if e.get("action") == "tell-kit")
                    public_reply["heardResponses"][0]["event"] = prior_unheard["id"]
                    public_reply["refs"].append(prior_unheard["id"])
                    findings = audit_takes(version, [first, tagged])["findings"]
                    self.assertIn("unheard_response", {entry["code"] for entry in findings})
                neutral = deepcopy(version)
                neutral["scenes"][1].pop("heardResponses")
                take = continue_take(neutral, first, seed)
                lifted.append([e["action"] for e in take["events"] if e["actor"] == "jo" and e["kind"] == "act"])
            self.assertEqual(lifted[0], lifted[1])

    def test_studio_restart_world_extension_and_audit_preserve_branches(self):
        with TemporaryDirectory() as folder:
            p = Path(folder)
            book = packet()
            def write():
                (p / "book.json").write_text(json.dumps(book), encoding="utf8")
            write()
            select(p, 4, None)
            select(p, 6, None)
            _, before = load_workspace(p)
            self.assertEqual(audit_project(p)["status"], "clear")
            book["locations"].append({"id": "stairs", "name": "The stairs", "conditions": {}})
            book["scenes"].append({"id": "later", "title": "Later", "location": "stairs", "cast": ["jo"],
                                   "opening": "Jo waits.", "question": "Who arrives?", "beats": [{"pressure": "Silence."}],
                                   "actions": [{"id": "leave", "actor": "jo", "tag": "leave", "text": "Jo goes home."}]})
            write()
            select(p, 6, None)
            _, after = load_workspace(p)
            self.assertEqual(before["state"]["interpretations"], after["state"]["interpretations"])
            self.assertEqual(audit_project(p)["status"], "clear")

    def test_policy_validation(self):
        cases = [
            ("interpretations", lambda s: s["interpretations"][0]["alternatives"][0]["evidence"][0].update(action="not-yet")),
            ("belongs", lambda s: s["actions"][0].update(requiresInterpretation="someone-elses-hypothesis")),
            ("wrong tag", lambda s: s["interpretations"][0]["alternatives"][0].update(questionTag="other")),
            ("weight", lambda s: s["heardResponses"][0].update(weight=float("nan"))),
            ("self", lambda s: s["heardResponses"][0].update(actor="kit")),
        ]
        for name, change in cases:
            with self.subTest(name=name):
                book = packet()
                change(book["scenes"][1])
                with self.assertRaises(ValueError):
                    validate_book(book)
