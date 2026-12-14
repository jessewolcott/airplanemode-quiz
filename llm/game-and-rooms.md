# game.py and rooms.py

## Picking questions (`game.pick`)

`pick(bank, n, cat, rng, used)`: from one category or all; questions not in `used` (the room's
last 2,000 asked) first, the whole pool again when too few are fresh. For each slot i: a
target difficulty `target_diff(i, n)` (first 30% easy, then medium, last 30% hard) and, for
*Any mix*, the next category of a shuffled cycle. It relaxes category, then difficulty, before
giving up on a slot. Never two questions with the same group key `k` (no "capital of Japan"
next to "Tokyo is the capital of which country?").

## A game (`game.Game`)

- Built with the questions, the number of seats (fixed while it runs), the time limit, `now`
  and an RNG that shuffles each question's options (`items[i] = {q, options, correct}`).
- Phases: `ready` (READY = 4 s) → `question` → `reveal` (REVEAL = 8 s) → `question` … → `over`.
  `due(active)` is when the phase ends: a question at `phase_at + limit + GRACE`, or at once
  when every seat in `active` has answered. `advance(now)` moves on (scoring at the reveal).
- `answer(seat, index, choice, now)`: only in `question`, only for the current `index`, once,
  `0 <= choice < 4`, and not after `limit + GRACE` ("Too late."). Kept as `(choice, elapsed)`.
- Scoring at the reveal (`points`): base 100/125/150 by `diff`; speed up to `SPEED_MAX` 50,
  from full at `MIN_HUMAN` (0.4 s, faster earns none) to 0 at the limit (answers in the grace
  get none); streak +10 per right answer in a row after the first, capped at 50.
- `view(me, now)`: phase, index, total, limit, scores, streaks, `remaining` (seconds to the
  phase's end; a question's grace is never shown). From `question`: the text, options, category,
  `answered` (seats) and `mine`. Only in `reveal`: `correct`, `note` (the bank's `x`), `counts`
  per option and every seat's `{choice, correct, points, time}`.
- `standings(names)`: rank (ties share), score, right answers, best streak.

## The room (`rooms.QuizRoom`)

- `max_seats = 10`, `bot_levels = ()` (no bots), `away_after = QUIZ_AWAY`.
- `settings` = `{count, cat, time}` (defaults 10, any, 20), changed by the host between games
  (`configure` → `check_settings`). `kick(i)` removes a person (host, between games).
- `start()`: host, at least 2 seats; picks questions, records them in `used`, makes the `Game`
  with `time.monotonic()`, starts the driver.
- `plan(now)`: `(game.due(active), advance)` with `active` = seats whose person isn't away or
  left (`Room.away`). So a locked phone or a leaver stops holding up questions after
  `QUIZ_AWAY` s; the timer always ends a question anyway.
- `step(now)`: advances; when the game is over, stores `results = standings` and sets `game`
  back to None (the driver loop ends, latecomers can join, the room shows `state: "over"`).
- `skip(token)`: host, during `reveal`: next question at once.
- `view(token)`: `state` (`lobby` / `playing` / `over`), `you`, `host`, `settings`, `seats`
  (the SDK's `seat_info` + `score`), `game` (the game's view) and `results`.
