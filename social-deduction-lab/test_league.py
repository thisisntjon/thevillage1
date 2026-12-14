"""Controls for hidden role allocation and independent learning credit."""

import unittest
from pathlib import Path
from unittest.mock import patch

from game import play_individual
from individuals import FACTIONS, Individual, _Settings, _fit_faction
from league import evaluate, read_roster
from policy import baseline
from test_blind import BASE_DEAL, DECISION_SEED, matched_public_actions


class LeagueTest(unittest.TestCase):
    def test_shipped_policies_ignore_unseen_role_swaps(self):
        weights = read_roster(Path(__file__).parent / "results" / "individuals.json")

        def choices(deal, rotation):
            decisions = [[] for _ in weights]

            def player(seat):
                identity = (seat + rotation) % len(weights)
                competitor = Individual(identity, weights[identity])

                def observe(obs, rng):
                    decisions[seat].append((obs["phase"], competitor(obs, rng)))
                    # Keep later public evidence identical across the paired worlds.
                    return matched_public_actions(obs)

                return observe

            play_individual(deal, [player(s) for s in range(8)], decision_seed=DECISION_SEED, max_days=2)
            return decisions

        compared = 0
        for rotation in range(8):
            original = choices(BASE_DEAL, rotation)
            for altered_deal, observers in [(337, (1, 3, 4, 5, 6, 7)), (2071, (0, 2, 4, 6, 7))]:
                altered = choices(altered_deal, rotation)
                for seat in observers:
                    self.assertEqual(original[seat], altered[seat])
                    compared += len(original[seat])
        self.assertEqual(compared, 416)

    def test_identical_players_tie_with_roles_and_seats_rotated(self):
        policies = [{f: baseline(f) for f in FACTIONS} for _ in range(8)]
        result = evaluate(policies, blocks=2, seed=310108)
        for entry in result["standings"]:
            self.assertEqual(entry["rank"], 1)
            self.assertEqual(entry["gain_vs_own_start"], 0)
            self.assertEqual(entry["league_score"], result["reference_score_vs_starting_peers"])

    def test_training_cannot_improve_with_constant_personal_feedback(self):
        focal = 4
        weights = {f: baseline(f) for f in FACTIONS}
        roster = [Individual(i, weights) for i in range(8)]
        settings = _Settings(seed=310109, generations=1, screening_games=6, confirmation_games=6, workers=1)

        def constant_reward(deal, players, *, decision_seed):
            # Deliver only the focal player's receipt. The trainer must still
            # complete when the referee provides no global results at all.
            candidate = next(player for player in players if player.identity == focal)
            candidate.on_result(0.5)
            return {}

        with patch("individuals.play_individual", side_effect=constant_reward):
            for faction in FACTIONS:
                trained, details = _fit_faction(focal, faction, roster, settings, generation=0)
                self.assertEqual(trained, weights[faction])
                self.assertEqual(details["selected_proposal"], 0)


if __name__ == "__main__":
    unittest.main()
