# Party Quiz: how it's built (LLM / engineer reference)

Checked-in notes, written from the code (2026-12-13, before the first release). Kept out of the
image by `.dockerignore` (it drops `llm` and `*.md`). If the code and these notes disagree, the
code wins; fix the notes.

## Overview

Party Quiz is an AirplaneMode app: a quiz for 2 to 10 people in one room on the travel router's
hotspot. Each phone is a buzzer (four big answer buttons, and the question text too); a TV or
laptop can open `/quiz/screen` as the big board. No internet, no accounts, no model, no volume:
rooms and games live in the memory of one uvicorn process and are lost on restart.

The questions are Wayfarer's bank (~5,400 four-option questions generated offline from
Wikivoyage), copied at build time from a pinned Wayfarer image. The server picks a game's
questions, shuffles the options, times every answer with its own clock and scores them with
Wayfarer's formula; phones learn the answer only at the reveal. Multiplayer is the platform's
Rooms SDK (`amrooms`, decision 0022): a 4-letter code, a secret seat token in the browser,
long-polling (`state?since=<version>`, ~20 s), who's who names and emoji on seats.

## Files in this folder

| File | What it covers |
|---|---|
| [architecture.md](architecture.md) | The pieces, where the bank comes from, platform wiring, config, memory |
| [game-and-rooms.md](game-and-rooms.md) | `game.py` (picking, phases, scoring, views) and `rooms.py` (the driver, presence, results) |
| [api.md](api.md) | `app.py`: every endpoint and its shapes |
| [pages.md](pages.md) | `static/index.html` (phones) and `static/screen.html` (the board) |
| [testing-and-release.md](testing-and-release.md) | The tests, the browser check, releasing |
