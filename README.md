# Offline Chess

A small desktop chess app that runs fully offline: play against a ladder of bots
from beginner to Stockfish strength, and get plain-English coaching while you play.

No account, no internet, no telemetry. Everything runs on this computer.

![Offline Chess](docs/screenshot.png)

## Run it

Double-click **`run.bat`** (or from a terminal):

```bat
cd /d D:\chess
python -m app.main
```

The first start takes a couple of seconds while the engine wakes up.

## What works today (v1.0)

- Click-click board with legal-move dots, last-move highlight, check highlight,
  coordinates, flip board and a promotion picker.
- **15 bots** from ~250 to 2850 Elo (`Pip` ... `Stockfish`), each with a short
  description. Low levels make deliberate human-like mistakes; high levels use
  Stockfish's `UCI_Elo` limiter.
- Play as White or Black, take back moves, resign, new game.
- **Coach panel**: after each of your moves it tells you Best / Good /
  Inaccuracy / Mistake / Blunder, what was better, and which piece you left
  hanging. It also warns you about loose pieces.
- **Hint** button (arrow on the board).
- Live evaluation bar.
- Games are saved automatically as PGN in `games\`.
- Fully offline - Stockfish runs from `engine\stockfish.exe`.

## Plan and time to finish

The remaining features (game review, lessons, puzzles, openings, rating) are
planned in **[PLAN.md](PLAN.md)** with time estimates: about **8-10 hours** in
total, i.e. one full day or two short sessions.

## Setup on a new machine

Only needed if you move the project somewhere else:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

It installs `chess` + `Pillow` and downloads the Stockfish binary into `engine\`.
The ~98 MB engine binary is not stored in git; run `setup.ps1` once per machine.

## Layout

```
app\        the application (tkinter UI, engine wrapper, coach, bots)
assets\     generated piece images
data\       settings / future lessons and openings
docs\       screenshot
engine\     stockfish.exe
games\      saved PGN games
tools\      smoke tests
PLAN.md     roadmap and design notes
run.bat     launcher
setup.ps1   first-time setup
```

## Credits

Engine: [Stockfish](https://stockfishchess.org/) (GPLv3).
Move generation and rules: [python-chess](https://python-chess.readthedocs.io/).
Piece glyphs are rendered from the system font at first launch.
