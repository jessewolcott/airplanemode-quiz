# Party Quiz (AirplaneMode app): notes for Claude

A quiz for 2-10 people on the hotspot: phones are the buzzers, a TV or laptop is the board
(`/quiz/screen`). FastAPI backend, two pages (`static/index.html` for phones,
`static/screen.html` for the board), everything in memory (no volume, no model).

Part of AirplaneMode: the platform repo is `../airplanemode`. Read its `CLAUDE.md` for the
environment notes and `docs/app-contract.md` for the rules.

## Files

- `game.py`: the bank (Wayfarer's `questions.json.gz`, read as is), `pick()` (fresh questions
  first, no two with the same group key `k`, easy to hard, mixed categories), `points()`
  (Wayfarer's formula with the game's time limit) and `Game`: phases ready → question → reveal →
  ... → over. Pure; the clock is passed in.
- `rooms.py`: `QuizRoom` on `amrooms` (the platform's Rooms SDK, decision 0022). No bots. The
  driver's `plan()` ends a phase when its time is up, or a question as soon as every person who
  is here (not left, not away for `QUIZ_AWAY` s) has answered. A finished game's table goes to
  `results` and `game` back to None, so latecomers can join for the next game.
- `app.py`: the HTTP API (list in its docstring). POSTs need `X-Quiz: 1`.
- The bank is **not in git**: the `Dockerfile` copies it from the pinned Wayfarer image. For a
  local run outside Docker, point `QUIZ_BANK` at `../airplanemode-wayfarer/bank/questions.json.gz`.

## Commands

```powershell
docker compose up -d --build                 # standalone: http://localhost:8776 (board: /screen)
.venv\Scripts\python tests\test_quiz.py      # rules, rooms, API with a made-up bank; CI runs it
```

## Rules the code depends on

- **The server holds the answers.** Until the reveal, views carry the question and the four
  shuffled options only, plus who has answered (not what). The phone sends the option index
  and the question's number (a tap meant for an old question is refused). Scored with the
  server's clock; `GRACE` (1.5 s) after the limit, then "Too late". Tests check for leaks.
- The board reads the public view (no token). It never keeps a room alive: only seated people do.
- Phones and the board count down locally from `remaining` (seconds, worked out on the server),
  never from absolute times: the box's and phones' clocks differ.
- To take newer questions, bump the Wayfarer tag in the `Dockerfile`. Never edit the bank here.
- Page: relative URLs only, no external assets (a test checks). The board's join address is
  `?addr=` (the kiosk's address, like TV Board) or the page's own host.

## Ideas, not done

- The shared model writing a few questions about the destination (Wayfarer's bank stays the
  fallback, `llm: optional` then).
- Showing the board on the box's HDMI TV (the kiosk shows TV Board today; it could switch to
  `/quiz/screen` while a game runs).
- Joining a game in progress (the SDK refuses new seats while a game runs; today you wait for
  the next game).

## Untested

- Real phones, a real TV and the box. Played with three phone-sized browser contexts and a
  1080p board in desktop Chromium against the standalone app (not through the platform's Caddy).
- Who's who names and emoji on seats (rests on the platform's MAC lookup, decision 0021).
- Memory on arm64 (~41 MB RssAnon on amd64 after games).

## Releasing

Push a `vX.Y.Z` tag. CI tests, then publishes `ghcr.io/jessewolcott/airplanemode-quiz:X.Y.Z`
(arm64 + amd64). **Ask Jesse before pushing a release tag.** Released: 0.1.0 (pinned in the platform).
