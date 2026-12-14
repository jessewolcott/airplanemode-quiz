# The pages

Both are single files of HTML/CSS/vanilla JS, no build step, no external assets, relative URLs.

## Phones: `static/index.html`

- Screens: **home** (name, host, join by code or from the open list, "back to your game"),
  **lobby** (also the results screen after a game: final table on top), **play** (ready
  countdown; question with a time bar and four lettered buttons A–D in four colours; locked-in
  state with "n of m answered"; the reveal with right/wrong, points, the bank's note and the top
  five + you; the host's *Next question* / *Final scores* button).
- Seat token in `localStorage` (`quiz.room`), name in `quiz.name`; the name from the platform's
  `../api/me` fills an empty name field. A saved room is re-entered on load.
- One long-poll loop (`startPolling`, `S.pollId` cancels old loops); answers post
  `{index, choice}` and render the returned view. Countdowns run locally from `remaining`.
- Leaving during a game asks first (you can rejoin with the code; the score stops meanwhile).
- The lobby shows the join address and the board's address, from the page's own location.
- **The box's TV** (platform decision 0036; the `TV` object and `tv*` functions): `tvPoll()`
  asks `../api/tv-out` on entering the lobby/play screen (`tvKick()` from `render`) and then
  every 10 s while the lobby, or the host's play screen, is open (`tvWanted()`); `TV.gen`
  drops a stale answer. A 404 (standalone, no platform) sets `TV.gone`: hidden, never asked
  again. Usable when `kiosk`, `connected`, `enabled` are true and `apps` lists `quiz`; then the
  lobby's *The box's TV* panel says what's on (this board / another app / TV Board, with who put
  it there) and offers *Show the board on the TV* or *Back to TV Board*, and the host's reveal
  has a *Show the board on the TV* button while the board isn't on. `tvSet()` sends
  `PUT ../api/tv-out/app {"app": "quiz" | null}` with `X-AirplaneMode: 1`; 409 / 404 / other
  failures show a short toast, then it asks again.

## The board: `static/screen.html`

- Sized in `--u` = `min(1vw, 1.78vh)` (1% of a 16:9 screen), so it fills a 1080p TV or a laptop.
- Which game: `?code=` if given and live, else the newest room from `api/boards`; with none, a
  "start a game on your phone" screen that checks every 3 s. While following a room that isn't
  playing, it checks every second poll for a newer room and switches (unless `?code=` pinned it).
  A 404 sends it back to picking.
- Screens: lobby (join address + giant code, players popping in, the settings), ready (big
  countdown, first category), question (number, category, timer, text, 2×2 answers, chips that
  light up as people answer: only *who*, never *what*), reveal (right answer outlined, counts per
  answer, the note, who got it, the score table with +points), final (podium for the top three,
  chips for the rest, "play again" line).
- The question screen re-renders only the chips while the question is the same (`S.key`), so the
  countdown doesn't restart on every answer.
- `?addr=` sets the address phones should type when it matches `^[A-Za-z0-9.:-]{1,64}$` (TV
  Board's pattern; the kiosk browses as `proxy` and opens `screen?addr=<LAN_IP:port>&tv=1`);
  otherwise the page's own host.
- **On the box's TV** (`ON_TV`: `?tv=1` and framed, `window.parent !== window`): the home button
  is hidden, and `setIdle()` tracks whether there's anything to show: `null` while a room's
  lobby (no results yet) or a game is up, `"over"` once a game's results are shown (deadline
  `DONE_AFTER`, 5 min, `?done_after=` s), `"empty"` on the "start a game" screen (`EMPTY_AFTER`,
  10 min, `?empty_after=` s; coming from `"over"` keeps the earlier deadline). A 1 s check
  posts `{type: "airplanemode:tv-done"}` to `parent` with `location.origin` once per idle
  stretch; the kiosk shell then puts TV Board back. An abandoned lobby is swept by `amrooms`
  (everyone away ~1 min), which lands on the empty screen.
