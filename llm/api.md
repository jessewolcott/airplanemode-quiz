# API (`app.py`)

Relative to the app root (`/quiz/` on the box). Errors: `{"error": "..."}` with the status.
POSTs need `X-Quiz: 1` (403 otherwise) and a JSON object body.

| Method, path | Body | Answer |
|---|---|---|
| `GET health` | | `{ok, questions}` |
| `GET api/meta` | | `{source, count, categories:[{id,name,blurb,count}], counts, times, defaults}` |
| `GET api/rooms` | | open games to join (lobby or finished, not full): `{rooms:[{code, host, players, humans, max, state}]}` |
| `GET api/boards` | | every live room, newest first: `{rooms:[{code, host, players, state, touched}]}` |
| `POST api/rooms` | `{name}` | `{code, token, state}` (you're the host) |
| `POST api/rooms/{code}/join` | `{name, token?}` | `{token, state}`; your seat back with the token or who's who; 409 while a game runs or when full |
| `GET api/rooms/{code}/state?token=&since=` | | the room view (see game-and-rooms.md); waits up to `QUIZ_POLL` s while `since` is the current version; no token = the board's view |
| `POST …/settings` | `{token, count?, cat?, time?}` | host, between games; 400 on a value not offered |
| `POST …/kick` | `{token, seat}` | host, between games |
| `POST …/rename` | `{token, name}` | |
| `POST …/start` | `{token}` | host; 400 with fewer than 2 players; also "Play again" |
| `POST …/answer` | `{token, index, choice}` | 409: wrong question, already answered, too late, or you left |
| `POST …/next` | `{token}` | host, during the reveal |
| `POST …/leave` | `{token}` | lobby: seat freed; game: seat stays, marked left |
| `GET /`, `GET /screen`, `GET /icon.svg` | | the pages (`Cache-Control: no-cache`) |
