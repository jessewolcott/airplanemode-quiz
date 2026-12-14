# Testing and release

## Unit and API tests: `tests/test_quiz.py`

A made-up bank (two offered categories of 60, one of 5 that isn't offered) written to a temp
file; `ADMIN_URL` empty; `QUIZ_POLL` 0.05. Run with the venv (Python 3.10 works) or in CI.

| Test | What |
|---|---|
| `test_no_repeats_no_twins_easy_first` | 10 picks: unique ids and group keys, easy first, hard last, mixed categories |
| `test_one_category_and_fresh_questions_first` | one category only; a second pick avoids the first's questions |
| `test_offered_categories_need_enough_questions` | the tiny category isn't offered; settings validation |
| `test_phases_and_scoring` | ready → question → reveal → … → over with a fake clock; once only; ends early when all answered; base/speed/streak points; standings |
| `test_late_answers_and_stale_taps` | after the grace: too late; inside it: counts, no speed; a tap for another question; a bad choice |
| `test_no_answer_leaks_before_the_reveal` | no `correct`, no note in any view before the reveal; `mine` only for you; `remaining` hides the grace |
| `test_points` | the formula's edges |
| `test_meta_and_health`, `test_posts_need_the_header` | |
| `test_a_whole_game` | 3 players through the API: host-only settings/start/next, no join mid-game, early end when all answered, board view at the reveal, tied ranks, latecomer joins after, fresh questions next game |
| `test_away_and_left_players_dont_hold_up_a_question` | a leaver can't answer and doesn't hold up the question; rejoin with the token |
| `test_needs_two_players_and_boards_list` | |
| `test_pages` | both pages have the home button and no absolute or external URLs |

The API tests move phases with `room.step()` instead of waiting for the driver.

## Browser check (done 2026-12-13)

A Playwright script (not checked in) against the standalone container: three phone contexts
(390×844, touch) and a 1920×1080 board played a 5-question, 15 s game: join by code, settings,
start, answers, one question left to time out, one reveal left to run out, *Next* for the rest,
final podium and table, *Play again* label. No console errors except the expected 404 for
`../api/me` (no platform standalone). The screenshots in `docs/screenshots/` come from it.

## Browser check of the TV parts (done 2026-12-14, 0.2.0)

Playwright script (not checked in) against the standalone app (uvicorn on 8776, the real bank):
a parent page framing `screen?addr=192.168.2.1:8080&tv=1&empty_after=3&done_after=4` got one
`airplanemode:tv-done` after the empty screen, none while a lobby or a game was up, one ~4 s
after each game's results, the timer restarted by a second game; `?addr=` shown, a bad `addr`
ignored, the home button hidden only when framed; nothing posted at top level. Phones with a
routed `../api/tv-out` / `PUT ../api/tv-out/app`: the panel, the PUT body and headers, *Back to
TV Board* (`null`), another app named, the 10 s poll, the 409 toast, hidden when disabled or
`quiz` isn't in `apps`, the host's reveal button (not the guest's); standalone (real 404):
hidden, asked once.

## Release

Push `vX.Y.Z` (ask Jesse first): CI runs the tests, then builds arm64 + amd64 and pushes
`ghcr.io/jessewolcott/airplanemode-quiz:X.Y.Z`. Then pin it in the platform's `compose.yaml`.
