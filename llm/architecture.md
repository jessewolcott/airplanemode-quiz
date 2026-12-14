# Architecture

```
phone ──┐                       ┌─ GET /            static/index.html  (phones)
phone ──┼─ Caddy /quiz/* ─────► │  GET /screen      static/screen.html (the board)
TV/laptop┘  (prefix stripped)   │  /api/...         app.py ─ rooms.py (amrooms) ─ game.py
                                └─ bank/questions.json.gz (from the Wayfarer image)
```

- **One process**, `uvicorn app:app` on port 8000, user `quiz` (uid 10001). Rooms in a module-
  level `Rooms` registry (max 100 rooms, idle ones forgotten after `QUIZ_ROOM_TTL`, 2 h).
  `rooms.sweep_forever(5)` runs in the lifespan; one driver task per room with a game.
- **The bank**: `Dockerfile` stage `FROM ghcr.io/jessewolcott/airplanemode-wayfarer:0.2.2 AS
  wayfarer`, then `COPY --from=wayfarer /app/bank/questions.json.gz bank/`. `bank/` is git-
  ignored. `QUIZ_BANK` overrides the path. `Bank` keeps only questions with exactly three wrong
  answers and groups them by category; a category is offered with at least 30 questions.
- **who's who**: `amrooms.whois(request)` asks `ADMIN_URL` (default `http://admin:8000`) for
  `/api/me` before create/join, for the seat's name and emoji. Empty `ADMIN_URL` turns it off
  (standalone compose, tests).
- **Memory**: ~41 MB RssAnon on amd64 with the bank loaded, before and after games; limit 64m.

## Config (env)

| Var | Default | What |
|---|---|---|
| `QUIZ_AWAY` | 45 | s without a request before a phone stops holding up a question |
| `QUIZ_POLL` | 20 | s a long-poll waits |
| `QUIZ_ROOM_TTL` | 7200 | s before an idle room is forgotten |
| `QUIZ_BANK` | `bank/questions.json.gz` | the bank file |
| `ADMIN_URL` | `http://admin:8000` | who's who; empty = off |

## Platform wiring (not done in this repo)

Service `quiz` in the platform's `compose.yaml` (pinned tag, `mem_limit: 64m`, network
`airplanemode`), a `handle_path /quiz/*` route in the `Caddyfile`, an entry in
`portal/apps.json` (`uses_llm: false`). No profile: it runs on the GL.iNet lite profile too.
