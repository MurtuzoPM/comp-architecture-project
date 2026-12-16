# CHIP-8 Emulator

A small CHIP-8 machine for COMP 3021, Team F. Load a ROM, play it in a window, or run it in the terminal and print the screen as text. The same interpreter also feeds the week-3 study: instruction mix, CPI, a 5-stage pipeline, and a cache sweep.

The CPU lives in `chip8/cpu.py` and never draws a window. `main.py` is the pygame-ce console around it.

## Play

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

.venv/bin/python main.py roms/games/br8kout.ch8
.venv/bin/python main.py roms/games/br8kout.ch8 --ipf 15
```

On Windows, call `.venv\Scripts\python` instead of `.venv/bin/python`.

Drop a `.ch8` file onto the window to switch games. Anything else is ignored. A ROM that cannot fit above `0x200` is turned away before it is copied into memory.

## Watch it without a window

```bash
.venv/bin/python text_mode.py roms/tests/2-ibm-logo.ch8
.venv/bin/python text_mode.py roms/tests/2-ibm-logo.ch8 --trace --frames 2
.venv/bin/python text_mode.py roms/tests/5-quirks.ch8 --set 0x1FF=1 --frames 900
```

`--set ADDR=VAL` writes one byte before the run. The address must lie inside the 4 KB map, and the value must be a single byte. That is how a Timendus ROM with a menu is started on one test.

```bash
.venv/bin/python -m unittest -v
```

## Keys

The hex pad sits on the left of the keyboard.

| CHIP-8 | Keyboard |
|---|---|
| `1 2 3 C` | `1 2 3 4` |
| `4 5 6 D` | `Q W E R` |
| `7 8 9 E` | `A S D F` |
| `A 0 B F` | `Z X C V` |

| Key | What it does |
|---|---|
| Space | Pause or resume |
| N | One instruction, while paused |
| M | One frame, while paused |
| Backspace | Reset |
| F1 | Trace on or off, printed in the terminal |
| `+` / `-` | More or fewer instructions per frame |
| Esc | Quit |

Octo games usually move with W A S D (keypad 5, 7, 8, 9) and act with E (keypad 6).

## What is in the box

| Path | Role |
|---|---|
| `chip8/cpu.py` | Registers, 4 KB memory, fetch / decode / execute, timers, sprites, trace |
| `chip8/config.py` | Colours (orange on black), speed, keypad, VIP quirks, ROM size limit |
| `tools/make_extra_test.py` | Builds `roms/extra_test.ch8`, the hex test program for 8XYD |
| `main.py` | 64×32 screen at 10×10 pixels, 60 FPS, keypad, beep, pause, step, reset |
| `text_mode.py` | Headless run; the framebuffer is printed as text |
| `tests/test_cpu.py` | Instructions, ROM limits, and known-good screens |
| `tests/test_cache.py` | Direct-mapped, set-associative, and LRU checks |

## How the machine behaves

* **Fetch.** `opcode = (mem[pc] << 8) | mem[pc+1]`, then `pc` moves forward by 2. X, Y, N, NN, and NNN come out with shifts and masks. A `match` on the top nibble picks the instruction.
* **Time.** 60 frames per second, 11 instructions in each frame. Change that with `--ipf` or with `+` and `-`. The delay and sound timers count down once per frame, not once per opcode.
* **Draw.** `DXYN` XORs a sprite into the framebuffer. VF is set when a lit pixel is turned off. The anchor wraps. Pixels that would leave the screen are cut off.
* **Extra instruction (Team F).** `8XYD` sets VX = |VX − VY|, always positive. VF is left unchanged, because the variant sheet does not mention it.
* **VIP quirks,** from the assignment table in `chip8/config.py`: `8XY1/2/3` clear VF, `8XY6/8XYE` shift VY, `FX55/FX65` advance I, `DXYN` waits for the next frame, sprites clip, and `BNNN` adds V0. `FX0A` finishes when the key is released.

## Test ROMs

| ROM | Result |
|---|---|
| 1-chip8-logo, 2-ibm-logo | OK |
| 3-corax+ | all pass |
| 4-flags | all pass |
| 5-quirks (CHIP-8 mode) | all pass, locked by the unit test: VF reset, memory, display wait, clipping, shifting, jumping |
| 6-keypad | EX9E, EXA1, and FX0A are checked in the unit tests. The ROM itself waits for keys, so it is played by hand |

## Games

ROMs in `roms/games` come from the CHIP-8 Archive and are CC0. The `--ipf` values below are the archive tick rates.

| Game | `--ipf` |
|---|---|
| br8kout | 7 |
| flightrunner | 15 |
| down8 | 15 |
| caveexplorer | 20 |
| superpong | 30 |
| slipperyslope | 30 |

## Week 3: measure a session

Record two minutes of play if you want the numbers to follow your hands. With no recording, a fixed-seed bot holds the usual movement keys and the run stays repeatable.

```bash
.venv/bin/python main.py roms/games/br8kout.ch8 --record analysis/inputs/br8kout.json
.venv/bin/python -m analysis.run_all
```

The sweep takes about ten seconds and writes `report/results.md`, `report/figures/`, and one CSV per game. `./tools/build_report.sh` turns `report/REPORT.md` into `report/REPORT.pdf` (needs pandoc and Chrome).

| File | Role |
|---|---|
| `analysis/variant.py` | The three games, the DXYN cost per row, and the miss penalty |
| `analysis/isa.py` | Groups, cycle costs, and registers read for load-use hazards |
| `analysis/profile.py` | Two minutes of play: IC, CPI, pipeline stalls, memory trace |
| `analysis/cache.py` | Size, block size, direct-mapped / 2-way / 4-way, LRU |
| `analysis/run_all.py` | Runs the sweep and writes the report |

## Extra instruction test program

```bash
.venv/bin/python tools/make_extra_test.py              # rebuilds roms/extra_test.ch8 and prints its hex
.venv/bin/python main.py roms/extra_test.ch8
.venv/bin/python text_mode.py roms/extra_test.ch8 --frames 60
```

Each line on the screen is VX, VY and the result of `8XYD`:

| VX | VY | Result | Checks |
|---|---|---|---|
| 50 | 20 | 30 | VX > VY |
| 20 | 50 | 30 | VX < VY |
| 77 | 77 | 00 | equal values |
| 01 | FF | FE | largest gap, no wrap-around |

## Team F variant

| Item | Value |
|---|---|
| Extra instruction | `8XYD`: VX = \|VX − VY\| |
| DXYN cost per row | 3 cycles |
| Miss penalty | 25 cycles |
| Screen colours | orange on black |
| Games analysed | br8kout, flightrunner, superpong |

## Submission

| Item | Where |
|---|---|
| Git repository | https://github.com/MurtuzoPM/comp-architecture-project |
| Performance report | `report/REPORT.pdf` (source `report/REPORT.md`, tables `report/results.md`) |
| Extra instruction test program | `roms/extra_test.ch8`, source `tools/make_extra_test.py` |
| Arcade Day poster | `poster/arcade-day.pdf` (source `poster/arcade-day.html`) |
