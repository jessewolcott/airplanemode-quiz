<p align="center"><img src="docs/icon.svg" width="96" alt="Party Quiz icon"></p>

# Party Quiz: quiz night on the hotspot

An [AirplaneMode](https://github.com/jessewolcott/airplanemode) app. A quiz for 2 to 10 people
in the same room: everyone answers on their own phone, and a TV or laptop shows the big board.
No internet, no accounts, no model.

<p align="center">
  <img src="docs/screenshots/board-question.png" width="600" alt="The board: a question, the four answers and who has answered">
</p>
<p align="center">
  <img src="docs/screenshots/phone-lobby.png" width="200" alt="The host's phone: the code, the players and the game settings">
  <img src="docs/screenshots/phone-locked.png" width="200" alt="A phone after answering: locked in, waiting for the others">
  <img src="docs/screenshots/phone-reveal.png" width="200" alt="A phone at the reveal: the right answer and the scores">
</p>
<p align="center">
  <img src="docs/screenshots/board-reveal.png" width="400" alt="The board at the reveal: the right answer, how many picked each, the scores">
  <img src="docs/screenshots/board-final.png" width="400" alt="The board at the end: the podium">
</p>

<sub>Screenshots from the standalone app in desktop Chromium (phones at 390×844, the board at
1920×1080), three browser contexts playing a whole game. Not yet tested on real phones, a real
TV or the box.</sub>

## How to play

1. One person taps **Start a new game** and picks the number of questions (5–20), the seconds per
   question (10–30) and a category, or *Any mix*.
2. Everyone else opens the app and types the 4-letter code, or taps the game in the list.
3. Optional: open `/quiz/screen` on a TV or laptop. It finds the game by itself (or pass
   `?code=ABCD`) and shows the code, the questions, the countdown, who has answered, the reveal
   and the scores. Phones show the question too, so the board isn't required.
   On an AirplaneMode box with a TV on its HDMI port, the lobby has **Show the board on the TV**
   (anyone may tap it; *Back to TV Board* undoes it). The TV goes back to TV Board by itself
   5 minutes after the last game, or after 10 minutes with no game at all.
4. The host taps **Start**. Each question: tap one of four answers. You can't change it.
   The question ends when time runs out or everyone has answered.
5. **Scoring** (Wayfarer's): 100 / 125 / 150 points for an easy / medium / hard question, up to
   50 more for answering fast, and +10 per answer in a row after the first (up to +50).
   Questions get harder as the game goes on.
6. At the end: a podium on the board and the final table on every phone. The host taps **Play
   again** for a new set of questions; latecomers can join between games.

## The questions

Wayfarer's bank: about 5,400 multiple-choice questions generated offline from Wikivoyage
(countries, regions, capitals, money, airport codes, phrases, practicalities, populations; see
[airplanemode-wayfarer](https://github.com/jessewolcott/airplanemode-wayfarer)'s `bank/`).
The image copies `bank/questions.json.gz` from a pinned Wayfarer release (see the `Dockerfile`),
so both apps ask the same reviewed questions. Text from Wikivoyage, CC BY-SA 4.0.

## Run it

```powershell
docker compose up -d --build          # http://localhost:8776 (board: /screen)
```

On the box it runs from the platform repo's `compose.yaml` at `/quiz/`. Settings (env): see
`app.yaml`. Memory: ~41 MB (limit 64m). Rooms live in memory; nothing is written to disk.

## Tests

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt httpx==0.28.1
.venv\Scripts\python tests\test_quiz.py
```

They use a small made-up bank, so they need neither the Wayfarer image nor a ZIM.
