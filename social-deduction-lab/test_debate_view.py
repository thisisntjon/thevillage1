"""The spectator gets private testimony only after seeing that round's public vote."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from debate_view import export_clip

try:
    from village_view import Playback
except ModuleNotFoundError as error:
    if error.name != "pygame":
        raise
    Playback = None


class MeetingSpectatorTests(unittest.TestCase):
    @unittest.skipUnless(Playback, "Pygame is installed with the village viewer")
    def test_public_ballot_opens_only_its_own_review_and_rewind_closes_it(self):
        common = {"day": 1, "match_day": 1, "audience": "public"}
        remark = {**common, "type": "game_debate", "uid": "d1-1", "actor": 1, "to": 0,
                  "text": "Who did you vote for?", "minute": 12}
        votes = {**common, "type": "game_votes", "minute": 14, "text": "Ballots", "votes": {1: 0}, "majority": 2}
        private = {"day": 1, "turns": [], "ballots": {1: 0}, "secret": "I meant to deceive."}
        review = {**common, "type": "game_debate_review", "minute": 14, "round": private,
                  "text": "Review", "audience": "spectator"}
        second_review = {**review, "match_day": 2}
        view = Playback({"frames": [{"minute": 0}, {"minute": 20}], "events": [remark, review, second_review, votes],
                         "people": [{"id": 0, "name": "Mira"}, {"id": 1, "name": "Rowan"}]})
        self.assertEqual(len(view.hall_groups), 2)
        view.minute = 14
        view.hall = view.hall_groups[:1]
        self.assertIsNone(view.review_for((1, 1)))
        self.assertEqual(view.debate_turns((1, 1))[0]["spoken_text"], remark["text"])
        self.assertNotIn("secret", str(view.feed("hall")))
        view.hall = list(view.hall_groups)
        self.assertEqual(view.review_for((1, 1)), private)
        self.assertIsNone(view.review_for((1, 2)))
        view.minute = 13
        self.assertIsNone(view.review_for((1, 1)))
        self.assertIsNone(view.debate_key(completed=True))

    def test_clip_serializes_text_as_data_and_requires_a_real_ballot(self):
        turn = {"public": {"uid": "d1-1", "actor": 1, "text": "</script><script>extra()</script>"},
                "private": {"intent": "private aim"}, "listeners": []}
        payload = {"names": {}, "round": {"day": 1, "turns": [turn], "ballots": {1: 0}}}
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "clip.html"
            export_clip(payload, path)
            html = path.read_text(encoding="utf-8")
            self.assertNotIn("<script>extra()", html)
            data = html.split('id="recorded">', 1)[1].split("</script>", 1)[0]
            self.assertEqual(json.loads(data)["round"]["turns"], [turn])
            with self.assertRaisesRegex(ValueError, "ballot"):
                export_clip({"round": {"turns": [turn], "ballots": {}}}, path)


if __name__ == "__main__":
    unittest.main()
