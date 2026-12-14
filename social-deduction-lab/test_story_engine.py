from copy import deepcopy
import unittest

from story_engine import run_story
from story_premises import FUNERAL, HELD_OUT


def beats(run):
    return [beat for scene in run['scenes'] for beat in scene['events']]


class PickMove:
    """Test actor whose only input is the menu delivered at its own turn."""

    def __init__(self, *priority):
        self.priority = (*priority, 'answer', 'aside', 'ask', 'recall', 'press', 'disclose', 'offer', 'yield')
        self.menus = []

    def choose(self, seat, options, rng):
        self.menus.append(deepcopy(options))
        return min(range(len(options)), key=lambda i: self.priority.index(options[i]['move']))


class StoryEngineTests(unittest.TestCase):
    def test_first_take_replays_exactly_and_every_citation_points_back(self):
        for premise in (FUNERAL, HELD_OUT):
            take = run_story(premise, 27)
            self.assertEqual(take, run_story(premise, 27))
            seen = {}
            for scene in take['scenes']:
                rows = scene['events']
                self.assertEqual(rows[0]['kind'], 'frame')
                self.assertEqual(sorted(e['actor'] for e in rows[1:5]), [0, 1, 2, 3])
                for row in rows:
                    self.assertNotIn(row['id'], seen)
                    self.assertTrue(all(ref in seen for ref in row['refs']))
                    if row['kind'] == 'answer':
                        heard = seen[row['refs'][0]]
                        self.assertEqual((heard['kind'], heard['target']), ('ask', row['actor']))
                    if row['kind'] == 'recall':
                        heard = seen[row['refs'][0]]
                        self.assertLess(heard['scene'], row['scene'])
                        self.assertNotEqual(heard['actor'], row['actor'])
                    seen[row['id']] = row
            self.assertEqual(len(take['scenes']), 3)
            self.assertEqual(beats(take)[-2]['actor'], premise['owner'])
            self.assertEqual(beats(take)[-2]['kind'], 'resolve')
            self.assertEqual(beats(take)[-1]['refs'], [beats(take)[-2]['id']])
            self.assertEqual(take['metrics']['continuity_errors'], 0)

    def test_same_funeral_has_three_legal_resolutions_through_cast_choices(self):
        casts = {
            'keep': {i: PickMove('press') if i == 0 else PickMove() for i in range(4)},
            'risk': {i: PickMove('press') if i in (1, 3) else PickMove() for i in range(4)},
            'third': {i: PickMove('disclose', 'offer') for i in range(4)},
        }
        for path, cast in casts.items():
            with self.subTest(path=path):
                take = run_story(FUNERAL, 27, cast)
                self.assertEqual(take['ending']['key'], path)
                if path == 'third':
                    cited = [e for e in beats(take) if e['id'] in take['ending']['refs']]
                    self.assertTrue(any(e.get('unlocks') for e in cited))
                    offer = next(e for e in cited if e['kind'] == 'offer')
                    self.assertIn(FUNERAL['after_offer'][offer['actor']], take['ending']['text'])
                else:
                    self.assertEqual(take['ending']['text'], FUNERAL['endings'][path]['text'])

    def test_an_unspoken_private_clue_cannot_change_a_neighbours_choices(self):
        original, changed = deepcopy(FUNERAL), deepcopy(FUNERAL)
        secret = 'My pocket contains the unopened letter.'
        changed['facts'][3]['text'] = secret
        first, second = ({i: PickMove() for i in range(4)} for _ in range(2))
        self.assertEqual(run_story(original, 27, first), run_story(changed, 27, second))
        self.assertIn(secret, str(second[3].menus))
        for seat in (0, 1, 2):
            self.assertEqual(first[seat].menus, second[seat].menus)
            self.assertNotIn(secret, str(second[seat].menus))

    def test_no_hidden_clue_or_unmade_offer_can_pay_for_the_third_route(self):
        no_clues = deepcopy(FUNERAL)
        for private in no_clues['facts']:
            private['unlock'] = False
        lacking_clue = run_story(no_clues, 27, {i: PickMove('disclose', 'offer') for i in range(4)})
        lacking_help = run_story(FUNERAL, 27, {i: PickMove('disclose', 'press', 'aside') for i in range(4)})
        self.assertFalse(any(e['kind'] == 'offer' for e in beats(lacking_help)))
        for take in (lacking_clue, lacking_help):
            self.assertNotEqual(take['ending']['key'], 'third')

    def test_dm_can_hold_the_floor_for_an_unanswered_question(self):
        cast = {i: PickMove('ask', 'answer') for i in range(4)}
        take = run_story(FUNERAL, 27, cast)
        indexed = {e['id']: e for e in beats(take)}
        protected_turns = 0
        for scene in take['scenes']:
            frame, first = scene['events'][:2]
            if frame['agenda'] == 'question':
                original = indexed[frame['refs'][0]]
                self.assertEqual(first['actor'], original['target'])
                protected_turns += 1
        self.assertGreater(protected_turns, 0)


if __name__ == '__main__':
    unittest.main()
