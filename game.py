"""Party Quiz's rules: the question bank, picking a game's questions, phases and scoring.

Pure Python, no I/O except loading the bank, and the clock is always passed in, so the tests can
drive everything. Phones never see an answer before the reveal: a question goes out as text plus
four shuffled options, a phone sends back the option index it chose, and the score is worked out
here with the server's clock.

A game runs through phases:  ready (READY s) -> question (time limit) -> reveal (REVEAL s)
-> question -> ... -> over. A question ends early once every player who is here has answered.
"""
import gzip
import json
import random
from pathlib import Path

READY = 4.0                # "get ready" before the first question
REVEAL = 8.0               # the answer and who got it, before the next question
GRACE = 1.5                # network + tap slack after the time limit; later = too late
MIN_HUMAN = 0.4            # answers faster than this earn no speed bonus

COUNTS = (5, 10, 15, 20)
TIMES = (10, 15, 20, 30)
DEFAULTS = {"count": 10, "cat": "any", "time": 20}

BASE_POINTS = {1: 100, 2: 125, 3: 150}
SPEED_MAX = 50
STREAK_STEP = 10
STREAK_CAP = 50
MIN_CATEGORY = 30          # a category needs this many questions to be offered


class BankError(Exception):
    pass


class Bank:
    """Wayfarer's question bank (bank/questions.json.gz in that repo), read as is."""

    def __init__(self, data):
        self.source = data["source"]
        self.categories = data["categories"]
        self.questions = [q for q in data["questions"] if len(q.get("d") or ()) == 3]
        self.by_cat = {}
        for q in self.questions:
            self.by_cat.setdefault(q["cat"], []).append(q)
        if not self.questions:
            raise BankError("the bank has no questions")

    @classmethod
    def load(cls, path):
        path = Path(path)
        opener = gzip.open if path.suffix == ".gz" else open
        with opener(path, "rt", encoding="utf-8") as f:
            return cls(json.load(f))

    def offered(self):
        """Categories with enough questions to offer, with their counts."""
        return [{"id": c["id"], "name": c["name"], "blurb": c.get("blurb", ""),
                 "count": len(self.by_cat.get(c["id"], ()))}
                for c in self.categories if len(self.by_cat.get(c["id"], ())) >= MIN_CATEGORY]

    def cat_name(self, cat):
        return next((c["name"] for c in self.categories if c["id"] == cat), cat)

    def meta(self):
        return {"source": self.source, "count": len(self.questions), "categories": self.offered(),
                "counts": list(COUNTS), "times": list(TIMES), "defaults": DEFAULTS}


def check_settings(bank, settings):
    """Clean a settings change; raises ValueError with a message for the person."""
    out = {}
    if "count" in settings:
        if settings["count"] not in COUNTS:
            raise ValueError("Pick 5, 10, 15 or 20 questions.")
        out["count"] = settings["count"]
    if "time" in settings:
        if settings["time"] not in TIMES:
            raise ValueError("Pick 10, 15, 20 or 30 seconds.")
        out["time"] = settings["time"]
    if "cat" in settings:
        if settings["cat"] != "any" and settings["cat"] not in {c["id"] for c in bank.offered()}:
            raise ValueError("Unknown category.")
        out["cat"] = settings["cat"]
    return out


def target_diff(i, n):
    """Easy questions first, the hard ones last."""
    f = i / max(1, n - 1)
    return 1 if f < 0.3 else 2 if f < 0.7 else 3


def pick(bank, n, cat, rng, used=()):
    """n questions: from one category or a mix, none used in this room before (until they run
    out), no two about the same thing (the bank's group key `k`), easy to hard."""
    pool = bank.questions if cat == "any" else bank.by_cat.get(cat, [])
    used = set(used)
    fresh = [q for q in pool if q["id"] not in used]
    if len(fresh) < n:                       # a long evening: start over
        fresh = list(pool)
    cats = sorted({q["cat"] for q in fresh})
    rng.shuffle(cats)
    out, keys, ids = [], set(), set()
    for i in range(n):
        want_cat = cats[i % len(cats)] if cat == "any" and cats else None
        want_diff = target_diff(i, n)
        free = [q for q in fresh if q["id"] not in ids and q["k"] not in keys]
        choice = None
        for need_cat, need_diff in ((True, True), (False, True), (True, False), (False, False)):
            c = [q for q in free if (not need_cat or want_cat is None or q["cat"] == want_cat)
                 and (not need_diff or q["diff"] == want_diff)]
            if c:
                choice = rng.choice(c)
                break
        if choice is None:
            break
        out.append(choice)
        ids.add(choice["id"])
        keys.add(choice["k"])
    return out


def points(correct, diff, elapsed, limit, streak_after):
    """Points for one answer (Wayfarer's formula, with the game's time limit)."""
    if not correct:
        return 0
    base = BASE_POINTS.get(diff, 100)
    speed = 0
    if MIN_HUMAN <= elapsed < limit:
        speed = round(SPEED_MAX * (limit - elapsed) / (limit - MIN_HUMAN))
    streak = min(STREAK_CAP, STREAK_STEP * max(0, streak_after - 1))
    return base + speed + streak


class GameError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message


class Game:
    def __init__(self, bank, questions, players, limit, now, rng=None):
        rng = rng or random.Random()
        self.bank = bank
        self.limit = float(limit)
        self.players = players
        self.items = []
        for q in questions:
            options = [q["a"], *q["d"]]
            order = list(range(4))
            rng.shuffle(order)
            self.items.append({"q": q, "options": [options[k] for k in order],
                               "correct": order.index(0)})
        self.index = -1
        self.phase = "ready"
        self.phase_at = now
        self.scores = [0] * players
        self.streaks = [0] * players
        self.best = [0] * players
        self.right = [0] * players
        self.picks = {}                 # seat -> (choice, elapsed) for the current question
        self.last = None                # the current question's results, once revealed

    @property
    def over(self):
        return self.phase == "over"

    @property
    def total(self):
        return len(self.items)

    # -------- time
    def due(self, active=()):
        """When the current phase ends. A question ends at once when every active seat answered."""
        if self.phase == "ready":
            return self.phase_at + READY
        if self.phase == "question":
            if active and all(i in self.picks for i in active):
                return self.phase_at
            return self.phase_at + self.limit + GRACE
        if self.phase == "reveal":
            return self.phase_at + REVEAL
        return None

    def advance(self, now):
        if self.phase == "question":
            self._reveal()
            self.phase, self.phase_at = "reveal", now
        elif self.phase in ("ready", "reveal"):
            if self.index + 1 >= len(self.items):
                self.phase, self.phase_at = "over", now
            else:
                self.index += 1
                self.picks = {}
                self.last = None
                self.phase, self.phase_at = "question", now

    def answer(self, seat, index, choice, now):
        if self.phase != "question" or index != self.index:
            raise GameError(409, "That question is over.")
        if not isinstance(choice, int) or isinstance(choice, bool) or not 0 <= choice < 4:
            raise GameError(400, "Pick one of the four answers.")
        if seat in self.picks:
            raise GameError(409, "You've already answered.")
        elapsed = now - self.phase_at
        if elapsed > self.limit + GRACE:
            raise GameError(409, "Too late.")
        self.picks[seat] = (choice, elapsed)

    def _reveal(self):
        item = self.items[self.index]
        results = []
        for seat in range(self.players):
            choice, elapsed = self.picks.get(seat, (None, None))
            correct = choice == item["correct"]
            if correct:
                self.streaks[seat] += 1
                self.right[seat] += 1
                self.best[seat] = max(self.best[seat], self.streaks[seat])
            else:
                self.streaks[seat] = 0
            got = points(correct, item["q"]["diff"], elapsed or 0, self.limit, self.streaks[seat])
            self.scores[seat] += got
            results.append({"seat": seat, "choice": choice, "correct": correct, "points": got,
                            "time": None if elapsed is None else round(elapsed, 1)})
        self.last = results

    # -------- what a phone or the board sees
    def view(self, me, now):
        out = {"phase": self.phase, "index": self.index, "total": self.total, "limit": self.limit,
               "scores": list(self.scores), "streaks": list(self.streaks)}
        due = self.due()
        if due is not None:
            shown = due - GRACE if self.phase == "question" else due   # the grace is never shown
            out["remaining"] = round(max(0.0, shown - now), 2)
        if self.phase == "ready":
            out["next_cat"] = self.bank.cat_name(self.items[0]["q"]["cat"])
        if self.phase in ("question", "reveal"):
            item = self.items[self.index]
            q = item["q"]
            out["question"] = {"text": q["q"], "options": item["options"], "diff": q["diff"],
                               "cat": self.bank.cat_name(q["cat"])}
            out["answered"] = sorted(self.picks)
            out["mine"] = self.picks[me][0] if me in self.picks else None
        if self.phase == "reveal":
            item = self.items[self.index]
            counts = [0, 0, 0, 0]
            for r in self.last:
                if r["choice"] is not None:
                    counts[r["choice"]] += 1
            out["reveal"] = {"correct": item["correct"], "note": item["q"].get("x"),
                             "src": item["q"].get("src"), "path": item["q"].get("path"),
                             "counts": counts, "results": self.last}
        return out

    def standings(self, names):
        """Final table: rank (ties share), score, right answers, best streak."""
        rows = [{"seat": i, "name": names[i]["name"], "avatar": names[i]["avatar"],
                 "score": self.scores[i], "right": self.right[i], "best": self.best[i]}
                for i in range(self.players)]
        rows.sort(key=lambda r: (-r["score"], -r["right"], r["name"].lower()))
        for k, r in enumerate(rows):
            r["rank"] = rows[k - 1]["rank"] if k and rows[k - 1]["score"] == r["score"] else k + 1
        return rows
