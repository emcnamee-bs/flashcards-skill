"""Server-side tests for the flashcards tile: validation and rendering in the (patched) slot-writer app.py.

Run:  python tests/test_server.py            (uses server/work/app.py if present, else $SLOT_WRITER_DIR)
The slot-writer lives outside this repo; point SLOT_WRITER_DIR at a directory holding the patched app.py (see server/DEPLOY.md).
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.environ.get("SLOT_WRITER_DIR") or os.path.join(HERE, "..", ".scratch")
os.environ.setdefault("GRAFANA_TOKEN", "test")
os.environ.setdefault("WALL_KEY", "test")
sys.path.insert(0, SRC)
import app  # noqa: E402


def spec(**over):
    s = {"project": "flashcards", "name": "Flashcards", "slot": 6,
         "flashcards": {"sets": [{"id": "canaries", "name": "Canaries",
                                  "cards": [{"front": "Canary", "back": "A scripted test player that exercises provisioning."},
                                            {"front": "Streak", "back": "Successes since the last error bucket."}]}]}}
    s.update(over)
    return s


class Validate(unittest.TestCase):
    def test_ok_and_defaults(self):
        sp = app.validate(spec())
        self.assertEqual(sp["flashcards"]["title"], "Flashcards")
        self.assertEqual(sp["flashcards"]["sets"][0]["name"], "Canaries")
        self.assertEqual(sp["slot"], 6)

    def test_name_defaults_to_id(self):
        s = spec()
        del s["flashcards"]["sets"][0]["name"]
        self.assertEqual(app.validate(s)["flashcards"]["sets"][0]["name"], "canaries")

    def test_no_sets(self):
        with self.assertRaises(ValueError):
            app.validate(spec(flashcards={"sets": []}))

    def test_overlong_back_is_refused_not_cut(self):
        s = spec()
        s["flashcards"]["sets"][0]["cards"][0]["back"] = "x" * 241
        with self.assertRaisesRegex(ValueError, "at most 240"):
            app.validate(s)

    def test_overlong_front_is_refused(self):
        s = spec()
        s["flashcards"]["sets"][0]["cards"][0]["front"] = "x" * 61
        with self.assertRaisesRegex(ValueError, "at most 60"):
            app.validate(s)

    def test_max_length_accepted(self):
        s = spec()
        s["flashcards"]["sets"][0]["cards"][0].update(front="x" * 60, back="y" * 240)
        app.validate(s)

    def test_missing_back(self):
        s = spec()
        del s["flashcards"]["sets"][0]["cards"][0]["back"]
        with self.assertRaises(ValueError):
            app.validate(s)

    def test_duplicate_and_bad_ids(self):
        s = spec()
        s["flashcards"]["sets"].append(dict(s["flashcards"]["sets"][0]))
        with self.assertRaises(ValueError):
            app.validate(s)
        s = spec()
        s["flashcards"]["sets"][0]["id"] = "Bad Id"
        with self.assertRaises(ValueError):
            app.validate(s)

    def test_not_with_grid(self):
        with self.assertRaises(ValueError):
            app.validate(spec(grid={"title": "t", "cells": [{"name": "a", "pct": 1}]}))

    def test_too_many_sets_and_cards(self):
        s = spec()
        s["flashcards"]["sets"] = [{"id": "s%d" % i, "cards": [{"front": "a", "back": "b"}]} for i in range(31)]
        with self.assertRaises(ValueError):
            app.validate(s)
        s = spec()
        s["flashcards"]["sets"][0]["cards"] = [{"front": "a", "back": "b"}] * 301
        with self.assertRaises(ValueError):
            app.validate(s)


class Render(unittest.TestCase):
    def render(self, s):
        panels, lay = app.render_tile(6, 5, app.validate(s))
        return panels, lay

    def test_tile(self):
        panels, lay = self.render(spec())
        self.assertEqual(len(panels), 1)
        self.assertEqual(lay["template"], "flashcards")
        self.assertEqual((lay["sets"], lay["cards"]), (1, 2))
        c = panels[0]["options"]["content"]
        self.assertIn("class='wl-fc'", c)
        self.assertIn("/wall/flashcards.js", c)
        self.assertNotIn("data-wl-slug", c)          # frame-reload path, not the live-morph path
        self.assertEqual(panels[0]["description"], "wall:s06:flashcards")

    def test_payload_round_trips_with_hostile_text(self):
        s = spec()
        s["flashcards"]["sets"][0]["cards"][0] = {"front": "<img src=x onerror=alert(1)> & 'q' \"d\"", "back": "café → ok"}
        c = self.render(s)[0][0]["options"]["content"]
        self.assertNotIn("<img src=x", c)
        import html
        import re
        raw = html.unescape(re.search(r"data-fc='([^']*)'", c).group(1))
        data = json.loads(raw)
        self.assertEqual(data["sets"][0]["cards"][0]["front"], "<img src=x onerror=alert(1)> & 'q' \"d\"")
        self.assertEqual(data["sets"][0]["cards"][0]["back"], "café → ok")
        self.assertEqual(data["key"], "flashcards")

    def test_too_big_is_refused(self):
        s = spec()
        s["flashcards"]["sets"] = [{"id": "s%d" % i, "cards": [{"front": "f" * 60, "back": "b" * 240}] * 300} for i in range(3)]
        with self.assertRaisesRegex(ValueError, "too large"):
            self.render(s)

    def test_static_js_served_from_disk(self):
        if os.path.exists(os.path.join(SRC, "flashcards.js")):
            self.assertIn(b"wallFlashcards", app.static_js("flashcards.js"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
