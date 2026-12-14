"""Party Quiz's rooms: the game on top of amrooms (the platform's Rooms SDK).

amrooms does the seats, tokens, host, leave/rejoin, presence, long-poll and the driver loop.
This file adds the settings, starting games, answers and what the driver does: it moves the game
to its next phase when the phase's time is up, or as soon as everyone who is here has answered.

No bots: it's a party game. When a game ends its final table is kept (`results`) and `game` goes
back to None, so latecomers can join for the next one. The board (a TV or laptop) reads the
public view with no token; only seated people keep a room alive.
"""
import logging
import random
import secrets
import time

from amrooms import Room, RoomError, Rooms, env_float

from game import DEFAULTS, Game, GameError, check_settings, pick

log = logging.getLogger("quiz")

MIN_PLAYERS = 2


class QuizRoom(Room):
    max_seats = 10
    bot_levels = ()
    away_after = env_float("QUIZ_AWAY", 45)
    poll_wait = env_float("QUIZ_POLL", 20)
    bank = None                          # set by make_rooms

    def __init__(self, code, seed=None):
        super().__init__(code, seed)
        self.settings = dict(DEFAULTS)
        self.used = []                   # question ids asked in this room (fresh ones first)
        self.results = None              # the last game's final table
        self.games_played = 0

    # ---------------- lobby ----------------
    def configure(self, changes):
        if self.game is not None:
            raise RoomError(409, "The game has started.")
        try:
            self.settings.update(check_settings(self.bank, changes))
        except ValueError as e:
            raise RoomError(400, str(e))
        self.changed()

    def kick(self, i):
        self.remove_seat(i, people=True)

    # ---------------- games ----------------
    def start(self, now=None, seed=None):
        if self.game is not None:
            raise RoomError(409, "The game has already started.")
        if len(self.seats) < MIN_PLAYERS:
            raise RoomError(400, "Party Quiz needs at least 2 players: share the code.")
        rng = random.Random(secrets.randbits(32) if seed is None else seed)
        s = self.settings
        questions = pick(self.bank, s["count"], s["cat"], rng, self.used)
        if not questions:
            raise RoomError(400, "No questions for that.")
        self.used = (self.used + [q["id"] for q in questions])[-2000:]
        self.game = Game(self.bank, questions, len(self.seats), s["time"],
                         time.monotonic() if now is None else now, rng)
        self.results = None
        self.games_played += 1
        self.changed()
        self.ensure_driver()

    def answer(self, token, index, choice, now=None):
        i = self.need_present(token)
        if self.game is None:
            raise RoomError(409, "No game is running.")
        try:
            self.game.answer(i, index, choice, time.monotonic() if now is None else now)
        except GameError as e:
            raise RoomError(e.status, e.message)
        self.changed()

    def skip(self, token):
        """Host: on to the next question without waiting out the reveal."""
        self.need_host(token)
        if self.game is None or self.game.phase != "reveal":
            raise RoomError(409, "Nothing to skip.")
        self.step(time.monotonic())
        self.changed()

    def active(self, now):
        """Seats whose person is here: a question ends early once they've all answered."""
        return [i for i, s in enumerate(self.seats) if s.human and not self.away(i, now)]

    def step(self, now):
        g = self.game
        g.advance(now)
        if g.over:
            self.results = g.standings([{"name": s.name, "avatar": s.avatar} for s in self.seats])
            self.game = None

    # ---------------- the driver ----------------
    def plan(self, now):
        g = self.game
        if g is None:
            return None
        due = g.due(self.active(now))
        return None if due is None else (due, lambda: self._advance(g))

    def _advance(self, g):
        if self.game is not g:
            return False
        self.step(time.monotonic())
        return True

    # ---------------- what one person (or the board) sees ----------------
    def view(self, token=None, now=None):
        me = self.seat_of(token)
        now = time.monotonic() if now is None else now
        g = self.game
        state = "playing" if g is not None else ("over" if self.results else "lobby")
        seats = []
        for i, s in enumerate(self.seats):
            info = self.seat_info(i, me, now)
            info["score"] = g.scores[i] if g is not None and i < g.players else None
            seats.append(info)
        return {
            "code": self.code,
            "version": self.version,
            "state": state,
            "game_no": self.games_played,
            "you": me,
            "host": self.is_host(me),
            "settings": dict(self.settings),
            "seats": seats,
            "game": g.view(me, now) if g is not None else None,
            "results": self.results,
        }

    def board_summary(self):
        return {"code": self.code, "host": self.host.name if self.host else "?",
                "players": len(self.seats), "state": "playing" if self.game else "lobby",
                "touched": self.touched}


def make_rooms(bank):
    QuizRoom.bank = bank
    return Rooms(QuizRoom, max_rooms=100, idle=env_float("QUIZ_ROOM_TTL", 2 * 3600))
