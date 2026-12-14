import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from personality import default_profiles
from personality_lab import ReplayServer, config, read_saved_cast


class CastServerTests(unittest.TestCase):
    def test_new_village_seed_replay_saving_and_original_cast(self):
        with TemporaryDirectory() as tmp:
            saved = Path(tmp) / "cast.json"
            with ReplayServer(config(seed=73), cast_path=saved) as server:
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    def post(path, values):
                        req = Request(server.url + "/api/" + path, data=json.dumps(values).encode(),
                                      headers={"Content-Type": "application/json"})
                        with urlopen(req, timeout=10) as response:
                            return json.load(response)

                    first, second = (post("village", {}) for _ in range(2))
                    self.assertNotEqual(first["seed"], second["seed"])
                    self.assertNotEqual(first["roster"], second["roster"])
                    repeated = post("village", {"seed": first["seed"]})
                    self.assertEqual(first, repeated)
                    with urlopen(f"{server.url}/api/config?seed={first['seed']}&day=3", timeout=10) as link:
                        bookmarked = json.load(link)
                    self.assertEqual((bookmarked["roster"], bookmarked["day"]), (first["roster"], 3))
                    first["profiles"]["2"]["assertiveness"] = 83
                    post("cast", {k: first[k] for k in ("roster", "profiles")})
                    loaded = post("village", {"seed": first["seed"], "saved": True})
                    self.assertEqual(loaded["people"], first["people"])
                    self.assertEqual(loaded["profiles"], first["profiles"])
                    untouched = post("village", {"seed": second["seed"]})
                    self.assertEqual(untouched, second)
                    replay = post("replay", {**loaded, "mode": "assertiveness", "assertiveness": 83})
                    self.assertEqual(replay["branches"][0], replay["branches"][1])
                    self.assertIn(loaded["people"][2]["name"], replay["branches"][0]["label"])
                    original = post("village", {"original": True})
                    self.assertEqual((original["roster"], original["seed"], original["people"][2]["name"]),
                                     (None, "27", "Inez"))
                    with self.assertRaises(HTTPError) as caught:
                        post("cast", {"profiles": first["profiles"], "roster": []})
                    caught.exception.close()
                    self.assertEqual(read_saved_cast(saved)[1][2]["assertiveness"], 83)
                    saved.write_text(json.dumps(default_profiles()), encoding="utf-8")
                    legacy = post("village", {"saved": True, "seed": "354"})
                    self.assertEqual((legacy["roster"], legacy["people"][2]["name"], legacy["seed"]),
                                     (None, "Inez", "354"))
                finally:
                    server.shutdown()
                    thread.join(5)
