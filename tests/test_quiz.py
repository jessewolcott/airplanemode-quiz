"""Party Quiz tests: rules and scoring (game.py), rooms (rooms.py) and the HTTP API (app.py).

Run: python tests/test_quiz.py   (needs fastapi, httpx and amrooms; CI installs them)
Uses a small made-up bank, so it needs neither the Wayfarer image nor a ZIM.
"""
import gzip
import json
import os
import random
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

CATS = [{"id": "places", "name": "Where in the world", "blurb": "Which country?"},
        {"id": "capitals", "name": "Capitals", "blurb": "Capital cities."},
        {"id": "tiny", "name": "Tiny", "blurb": "Too few to offer."}]


def fake_bank():
    qs = []
    for cat, n in (("places", 60), ("capitals", 60), ("tiny", 5)):
        for i in range(n):
            qs.append({"id": f"{cat}{i:03d}", "cat": cat, "kind": "x", "q": f"{cat} question {i}?",
                       "a": f"right{i}", "d": [f"wrong{i}a", f"wrong{i}b", f"wrong{i}c"],
                       "diff": 1 + i % 3, "cont": "Europe", "k": f"{cat}:{i // 2}",
                       "src": f"Place {i}", "path": f"Place_{i}", "x": f"Because {i}."})
    return {"version": 1, "source": {"zim": "test.zim", "license": "CC BY-SA 4.0"},
            "categories": CATS, "continents": ["Europe"], "questions": qs}


TMP = tempfile.mkdtemp()
BANK_FILE = os.path.join(TMP, "questions.json.gz")
with gzip.open(BANK_FILE, "wt", encoding="utf-8") as f:
    json.dump(fake_bank(), f)
os.environ["QUIZ_BANK"] = BANK_FILE
os.environ["ADMIN_URL"] = ""            # no who's who lookups in tests
os.environ["QUIZ_POLL"] = "0.05"

import game  # noqa: E402
from game import Bank, Game, GameError, pick, points  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
import app as quiz_app  # noqa: E402

H = {"X-Quiz": "1"}
BANK = Bank(fake_bank())


def new_game(n=3, players=2, limit=20, now=100.0):
    qs = pick(BANK, n, "any", random.Random(1))
    return Game(BANK, qs, players, limit, now, random.Random(2))


class TestPicking(unittest.TestCase):
    def test_no_repeats_no_twins_easy_first(self):
        qs = pick(BANK, 10, "any", random.Random(3))
        self.assertEqual(len(qs), 10)
        self.assertEqual(len({q["id"] for q in qs}), 10)
        self.assertEqual(len({q["k"] for q in qs}), 10, "two questions about the same thing")
        self.assertEqual(qs[0]["diff"], 1)
        self.assertEqual(qs[-1]["diff"], 3)
        self.assertGreater(len({q["cat"] for q in qs}), 1, "a mixed game mixes categories")

    def test_one_category_and_fresh_questions_first(self):
        first = pick(BANK, 10, "capitals", random.Random(4))
        self.assertTrue(all(q["cat"] == "capitals" for q in first))
        second = pick(BANK, 10, "capitals", random.Random(4), used=[q["id"] for q in first])
        self.assertFalse({q["id"] for q in first} & {q["id"] for q in second})

    def test_offered_categories_need_enough_questions(self):
        ids = [c["id"] for c in BANK.offered()]
        self.assertEqual(ids, ["places", "capitals"])
        with self.assertRaises(ValueError):
            game.check_settings(BANK, {"cat": "tiny"})
        with self.assertRaises(ValueError):
            game.check_settings(BANK, {"count": 7})
        self.assertEqual(game.check_settings(BANK, {"count": 5, "time": 30, "cat": "any"}),
                         {"count": 5, "time": 30, "cat": "any"})


class TestGame(unittest.TestCase):
    def test_phases_and_scoring(self):
        g = new_game()
        self.assertEqual(g.phase, "ready")
        self.assertEqual(g.due(), 100.0 + game.READY)
        g.advance(104.0)
        self.assertEqual((g.phase, g.index), ("question", 0))
        right = g.items[0]["correct"]
        g.answer(0, 0, right, 104.0 + 0.2)            # too fast to be human: no speed bonus
        g.answer(1, 0, (right + 1) % 4, 106.0)
        with self.assertRaises(GameError):
            g.answer(0, 0, right, 107.0)              # once only
        self.assertEqual(g.due([0, 1]), 104.0, "everyone here answered: ends now")
        g.advance(107.0)
        self.assertEqual(g.phase, "reveal")
        diff = g.items[0]["q"]["diff"]
        self.assertEqual(g.scores, [game.BASE_POINTS[diff], 0])
        g.advance(115.0)
        self.assertEqual(g.index, 1)
        right = g.items[1]["correct"]
        g.answer(0, 1, right, 115.0 + 0.4)            # fastest human answer: full speed bonus
        g.advance(140.0)
        got = g.scores[0] - game.BASE_POINTS[diff]
        self.assertEqual(got, game.BASE_POINTS[g.items[1]["q"]["diff"]] + game.SPEED_MAX + game.STREAK_STEP)
        g.advance(150.0)
        g.advance(150.0)                              # q3: nobody answers
        g.advance(180.0)
        g.advance(190.0)
        self.assertTrue(g.over)
        table = g.standings([{"name": "Ann", "avatar": None}, {"name": "Bo", "avatar": "🐢"}])
        self.assertEqual([r["name"] for r in table], ["Ann", "Bo"])
        self.assertEqual(table[0]["right"], 2)
        self.assertEqual(table[0]["best"], 2)

    def test_late_answers_and_stale_taps(self):
        g = new_game()
        g.advance(104.0)
        with self.assertRaises(GameError) as e:
            g.answer(0, 0, 0, 104.0 + 20 + game.GRACE + 0.1)
        self.assertEqual(e.exception.message, "Too late.")
        g.answer(0, 0, g.items[0]["correct"], 104.0 + 20.5)   # inside the grace: counts, no speed
        with self.assertRaises(GameError):
            g.answer(1, 1, 0, 105.0)                  # a tap meant for another question
        with self.assertRaises(GameError):
            g.answer(1, 0, 4, 105.0)
        self.assertEqual(g.due([0, 1]), 104.0 + 20 + game.GRACE, "Bo hasn't answered: wait")
        g.advance(126.0)
        self.assertEqual(g.scores[0], game.BASE_POINTS[g.items[0]["q"]["diff"]])

    def test_no_answer_leaks_before_the_reveal(self):
        g = new_game()
        g.advance(104.0)
        g.answer(0, 0, 2, 105.0)
        for me in (None, 0, 1):
            v = g.view(me, 106.0)
            text = json.dumps(v)
            self.assertNotIn("reveal", v)
            self.assertNotIn("correct", text)
            self.assertNotIn(g.items[0]["q"]["x"], text)
            self.assertEqual(v["answered"], [0])
        self.assertEqual(g.view(0, 106.0)["mine"], 2)
        self.assertIsNone(g.view(1, 106.0)["mine"])
        self.assertIsNone(g.view(None, 106.0)["mine"])
        self.assertAlmostEqual(g.view(None, 106.0)["remaining"], 18.0)
        g.advance(107.0)
        v = g.view(None, 107.0)
        self.assertEqual(v["reveal"]["correct"], g.items[0]["correct"])
        self.assertEqual(sum(v["reveal"]["counts"]), 1)

    def test_points(self):
        self.assertEqual(points(False, 3, 1.0, 20, 0), 0)
        self.assertEqual(points(True, 1, 25.0, 20, 1), 100)
        self.assertEqual(points(True, 3, 0.4, 20, 9), 150 + 50 + 50)


class TestAPI(unittest.TestCase):
    def setUp(self):
        self.c = TestClient(quiz_app.app)
        quiz_app.rooms.rooms.clear()

    def post(self, path, data, status=200):
        r = self.c.post(path, json=data, headers=H)
        self.assertEqual(r.status_code, status, r.text)
        return r.json()

    def room_with(self, *names):
        r = self.post("api/rooms", {"name": names[0]})
        code, tokens = r["code"], [r["token"]]
        for n in names[1:]:
            tokens.append(self.post(f"api/rooms/{code}/join", {"name": n})["token"])
        return code, tokens

    def test_meta_and_health(self):
        self.assertTrue(self.c.get("health").json()["ok"])
        m = self.c.get("api/meta").json()
        self.assertEqual([c["id"] for c in m["categories"]], ["places", "capitals"])
        self.assertEqual(m["defaults"]["count"], 10)

    def test_posts_need_the_header(self):
        r = self.c.post("api/rooms", json={"name": "x"})
        self.assertEqual(r.status_code, 403)

    def test_a_whole_game(self):
        old, game.MIN_HUMAN = game.MIN_HUMAN, 1e9      # no speed bonus: Ann and Cy tie exactly
        self.addCleanup(setattr, game, "MIN_HUMAN", old)
        code, (ann, bo, cy) = self.room_with("Ann", "Bo", "Cy")
        self.post(f"api/rooms/{code}/settings", {"token": bo, "count": 5}, 403)   # not the host
        st = self.post(f"api/rooms/{code}/settings", {"token": ann, "count": 5, "time": 10})
        self.assertEqual(st["settings"]["count"], 5)
        self.post(f"api/rooms/{code}/start", {"token": bo}, 403)
        self.post(f"api/rooms/{code}/start", {"token": ann})
        self.post(f"api/rooms/{code}/join", {"name": "Late"}, 409)                 # game on
        self.post(f"api/rooms/{code}/settings", {"token": ann, "count": 10}, 409)
        room = quiz_app.rooms.get(code)
        g = room.game
        room.step(time.monotonic())                    # past "get ready"
        for qi in range(5):
            st = self.c.get(f"api/rooms/{code}/state?token={ann}").json()
            self.assertEqual(st["game"]["phase"], "question")
            self.assertEqual(st["game"]["index"], qi)
            self.assertNotIn("reveal", st["game"])
            right = g.items[qi]["correct"]
            self.post(f"api/rooms/{code}/answer", {"token": ann, "index": qi, "choice": right})
            self.post(f"api/rooms/{code}/answer", {"token": bo, "index": qi, "choice": (right + 1) % 4})
            self.post(f"api/rooms/{code}/answer", {"token": ann, "index": qi, "choice": right}, 409)
            self.assertEqual(room.plan(time.monotonic())[0], g.phase_at + 10 + game.GRACE,
                             "Cy is here and hasn't answered")
            self.post(f"api/rooms/{code}/answer", {"token": cy, "index": qi, "choice": right})
            self.assertLessEqual(room.plan(time.monotonic())[0], time.monotonic(), "all answered")
            room.step(time.monotonic())                # -> reveal
            board = self.c.get(f"api/rooms/{code}/state").json()
            self.assertEqual(board["you"], None)
            self.assertEqual(board["game"]["reveal"]["correct"], right)
            self.post(f"api/rooms/{code}/next", {"token": bo}, 403)
            self.post(f"api/rooms/{code}/next", {"token": ann})
        st = self.c.get(f"api/rooms/{code}/state?token={bo}").json()
        self.assertEqual(st["state"], "over")
        self.assertEqual([r["name"] for r in st["results"]][2], "Bo")
        self.assertEqual(st["results"][0]["rank"], 1)
        self.assertEqual(st["results"][1]["rank"], 1, "Ann and Cy tie")
        # latecomers can join for the next game, and the next game has fresh questions
        self.post(f"api/rooms/{code}/join", {"name": "Late"})
        first = {it["q"]["id"] for it in g.items}
        self.post(f"api/rooms/{code}/start", {"token": ann})
        self.assertFalse(first & {it["q"]["id"] for it in room.game.items})
        self.assertEqual(room.game.players, 4)

    def test_away_and_left_players_dont_hold_up_a_question(self):
        code, (ann, bo) = self.room_with("Ann", "Bo")
        self.post(f"api/rooms/{code}/start", {"token": ann})
        room = quiz_app.rooms.get(code)
        room.step(time.monotonic())
        self.post(f"api/rooms/{code}/leave", {"token": bo})
        self.post(f"api/rooms/{code}/answer", {"token": bo, "index": 0, "choice": 0}, 409)
        self.post(f"api/rooms/{code}/answer", {"token": ann, "index": 0, "choice": 1})
        self.assertLessEqual(room.plan(time.monotonic())[0], time.monotonic())
        # Bo comes back with the token and plays on
        self.post(f"api/rooms/{code}/join", {"name": "Bo", "token": bo})
        self.assertFalse(room.seats[1].left)

    def test_needs_two_players_and_boards_list(self):
        code, (ann,) = self.room_with("Ann")
        r = self.post(f"api/rooms/{code}/start", {"token": ann}, 400)
        self.assertIn("at least 2", r["error"])
        listed = self.c.get("api/boards").json()["rooms"]
        self.assertEqual([b["code"] for b in listed], [code])
        self.assertEqual(self.c.get("api/rooms").json()["rooms"][0]["code"], code)
        self.assertEqual(self.c.get("api/rooms/ZZZZ/state").status_code, 404)

    def test_pages(self):
        for path in ("", "screen"):
            r = self.c.get(path)
            self.assertEqual(r.status_code, 200)
            self.assertIn('class="am-home', r.text)
            self.assertNotIn('src="/', r.text)
            self.assertNotIn('href="/', r.text)
            self.assertNotIn("http://", r.text.replace("http://www.w3.org", ""))
            self.assertNotIn("https://", r.text.replace("https://creativecommons.org", ""))


if __name__ == "__main__":
    unittest.main(verbosity=2)
