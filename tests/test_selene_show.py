import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import selene_show


class PlaylistTests(unittest.TestCase):
    def test_default_playlist_file_loads(self):
        playlist = selene_show.load_playlist(os.path.join(ROOT, "playlists", "selene.json"))
        self.assertEqual(playlist["show"], "Selene")
        self.assertEqual([song["mode"] for song in playlist["songs"]], ["terminal", "scope", "heartbeat"])

    def test_rejects_unknown_mode(self):
        with self.assertRaises(selene_show.ShowError):
            selene_show.normalize_playlist(
                {"show": "Selene", "songs": [{"id": "x", "title": "X", "mode": "radar"}]}
            )

    def test_find_song_by_id_title_and_index(self):
        playlist = selene_show.default_playlist()
        self.assertEqual(selene_show.find_song(playlist, "scoop")["mode"], "scope")
        self.assertEqual(selene_show.find_song(playlist, "Hartslag")["id"], "hartslag")
        self.assertEqual(selene_show.find_song(playlist, 0)["id"], "opstart")
        self.assertIsNone(selene_show.find_song(playlist, 9))

    def test_step_song_wraps(self):
        playlist = selene_show.default_playlist()
        self.assertEqual(selene_show.step_song(playlist, "hartslag", 1)["id"], "opstart")
        self.assertEqual(selene_show.step_song(playlist, "opstart", -1)["id"], "hartslag")


class OscTests(unittest.TestCase):
    def test_known_triggers(self):
        self.assertEqual(selene_show.parse_osc("/selene/kick"), {"type": "kick"})
        self.assertEqual(selene_show.parse_osc("/selene/mode", ["scope"]), {"type": "mode", "mode": "scope"})
        self.assertEqual(selene_show.parse_osc("/selene/song", ["scoop"])["token"], "scoop")
        self.assertEqual(selene_show.parse_osc("/selene/fx/barrel", [1]), {"type": "barrel", "on": True})
        self.assertEqual(selene_show.parse_osc("/selene/power", [0]), {"type": "power", "on": False})

    def test_unknown_and_zero_triggers_are_ignored(self):
        self.assertIsNone(selene_show.parse_osc("/selene/radar"))
        self.assertIsNone(selene_show.parse_osc("/selene/kick", [0]))
        self.assertIsNone(selene_show.parse_osc("/selene/mode", ["radar"]))

    def test_keys(self):
        self.assertEqual(selene_show.parse_key("2"), {"type": "mode", "mode": "scope"})
        self.assertEqual(selene_show.parse_key("k"), {"type": "kick"})
        self.assertIsNone(selene_show.parse_key("z"))


if __name__ == "__main__":
    unittest.main()
