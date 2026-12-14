"""Party Quiz: phones as buzzers, a TV or laptop as the board, for 2 to 10 people on the hotspot.

Questions come from Wayfarer's bank (generated offline from Wikivoyage; the image copies it from
a pinned Wayfarer image). Rules and scoring: game.py; rooms, seats and long-polling: rooms.py.

API (relative to the app's root; the platform serves it at /quiz/):
  GET  health
  GET  api/meta                                categories, choices, defaults, the bank's source
  GET  api/rooms                               open games (lobby or finished) to join
  GET  api/boards                              every live game, newest first (the board's picker)
  POST api/rooms {name}                        -> {code, token, state}
  POST api/rooms/{code}/join {name, token?}    a new seat (not while a game runs), or yours back
  GET  api/rooms/{code}/state?token=&since=    long-poll: returns when the version moves (or
                                               QUIZ_POLL s, default 20). No token: the board's view
  POST api/rooms/{code}/settings {token, count?, cat?, time?}   host, between games
  POST api/rooms/{code}/kick {token, seat}     host, between games
  POST api/rooms/{code}/rename {token, name}
  POST api/rooms/{code}/start {token}          host; also starts the next game after one ends
  POST api/rooms/{code}/answer {token, index, choice}   index: the question's number (0-based)
  POST api/rooms/{code}/next {token}           host: skip the rest of the reveal
  POST api/rooms/{code}/leave {token}          lobby: frees the seat; game: scores stop
POSTs need the header "X-Quiz: 1" (blocks cross-site form posts).
"""
import asyncio
import contextlib
import logging
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse

from amrooms import RoomError, whois

from game import Bank
from rooms import make_rooms

log = logging.getLogger("quiz")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

HERE = Path(__file__).parent
BANK_PATH = os.getenv("QUIZ_BANK", str(HERE / "bank" / "questions.json.gz"))
POLL_SECONDS = float(os.getenv("QUIZ_POLL", 20))

bank = Bank.load(BANK_PATH)
log.info("bank: %d questions from %s", len(bank.questions), bank.source.get("zim"))
rooms = make_rooms(bank)


@contextlib.asynccontextmanager
async def lifespan(_app):
    task = asyncio.create_task(rooms.sweep_forever(5))
    yield
    task.cancel()


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


@app.exception_handler(RoomError)
async def room_error(_request, exc: RoomError):
    return JSONResponse({"error": exc.message}, status_code=exc.status)


@app.exception_handler(HTTPException)
async def http_error(_request, exc: HTTPException):
    return JSONResponse({"error": exc.detail}, status_code=exc.status_code)


async def body(request: Request):
    if request.headers.get("x-quiz") != "1":
        raise HTTPException(403, "Missing X-Quiz header.")
    try:
        data = await request.json()
    except ValueError:
        raise HTTPException(400, "Send JSON.")
    if not isinstance(data, dict):
        raise HTTPException(400, "Send a JSON object.")
    return data


def int_or_400(v, what="Which one?"):
    if isinstance(v, bool) or not isinstance(v, int):
        raise HTTPException(400, what)
    return v


@app.get("/health")
def health():
    return {"ok": True, "questions": len(bank.questions)}


@app.get("/api/meta")
def meta():
    return bank.meta()


@app.get("/api/rooms")
async def list_rooms():
    return {"rooms": [{**r.summary(), "state": "over" if r.results else "lobby"}
                      for r in rooms.open_lobbies(20)]}


@app.get("/api/boards")
async def boards():
    rooms.sweep()
    live = [r for r in rooms.rooms.values() if not r.closed and not r.empty()]
    live.sort(key=lambda r: -r.touched)
    return {"rooms": [r.board_summary() for r in live[:20]]}


@app.post("/api/rooms")
async def create_room(request: Request):
    data = await body(request)
    who = await whois(request)            # before create: no await between create and join
    room = rooms.create()
    token = room.join(data.get("name"), who=who)
    return {"code": room.code, "token": token, "state": room.view(token)}


@app.post("/api/rooms/{code}/join")
async def join_room(code: str, request: Request):
    data = await body(request)
    who = await whois(request)
    room = rooms.get(code)
    token = room.join(data.get("name"), data.get("token"), who=who)
    return {"token": token, "state": room.view(token)}


@app.get("/api/rooms/{code}/state")
async def room_state(code: str, token: str = "", since: int = 0):
    room = rooms.get(code)
    room.seen(token)
    room.ensure_driver()
    await room.wait(since, POLL_SECONDS)
    room.seen(token)
    return room.view(token)


@app.post("/api/rooms/{code}/settings")
async def settings(code: str, request: Request):
    data = await body(request)
    room = rooms.get(code)
    room.need_host(data.get("token"))
    room.configure({k: data[k] for k in ("count", "cat", "time") if k in data})
    return room.view(data.get("token"))


@app.post("/api/rooms/{code}/kick")
async def kick(code: str, request: Request):
    data = await body(request)
    room = rooms.get(code)
    room.need_host(data.get("token"))
    room.kick(int_or_400(data.get("seat"), "Which seat?"))
    return room.view(data.get("token"))


@app.post("/api/rooms/{code}/rename")
async def rename(code: str, request: Request):
    data = await body(request)
    room = rooms.get(code)
    room.rename(room.need_seat(data.get("token")), data.get("name"))
    return room.view(data.get("token"))


@app.post("/api/rooms/{code}/start")
async def start(code: str, request: Request):
    data = await body(request)
    room = rooms.get(code)
    room.need_host(data.get("token"))
    room.start()
    return room.view(data.get("token"))


@app.post("/api/rooms/{code}/answer")
async def answer(code: str, request: Request):
    data = await body(request)
    room = rooms.get(code)
    room.seen(data.get("token"))
    room.answer(data.get("token"), int_or_400(data.get("index"), "Which question?"),
                int_or_400(data.get("choice"), "Pick one of the four answers."))
    return room.view(data.get("token"))


@app.post("/api/rooms/{code}/next")
async def skip(code: str, request: Request):
    data = await body(request)
    room = rooms.get(code)
    room.skip(data.get("token"))
    return room.view(data.get("token"))


@app.post("/api/rooms/{code}/leave")
async def leave(code: str, request: Request):
    data = await body(request)
    room = rooms.get(code)
    room.leave(data.get("token"))
    rooms.sweep()
    return {"ok": True}


def page(name):
    return FileResponse(HERE / "static" / name, headers={"Cache-Control": "no-cache"})


@app.get("/")
def index():
    return page("index.html")


@app.get("/screen")
def screen():
    return page("screen.html")


@app.get("/icon.svg")
def icon():
    return FileResponse(HERE / "static" / "icon.svg", media_type="image/svg+xml")
