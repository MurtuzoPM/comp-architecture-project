# CHIP-8 Emulator — COMP 3021 Final Project

A CHIP-8 emulator written in Python. The CPU (`chip8/cpu.py`) has no graphics
code; the console window (`main.py`) uses pygame-ce.

## How to run

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

.venv/bin/python main.py roms/games/br8kout.ch8        # play a game
.venv/bin/python main.py roms/games/br8kout.ch8 --ipf 15
.venv/bin/python text_mode.py roms/tests/2-ibm-logo.ch8  # no window, screen as text
.venv/bin/python text_mode.py roms/tests/2-ibm-logo.ch8 --trace --frames 2
.venv/bin/python -m unittest -v                          # unit tests
```

Timendus test ROMs that have a menu can be started on a specific test with
`--set 0x1FF=N` in text mode, e.g. `text_mode.py roms/tests/5-quirks.ch8 --set 0x1FF=1 --frames 900`.

## Controls

| CHIP-8 keypad | Keyboard |
|---|---|
| `1 2 3 C` | `1 2 3 4` |
| `4 5 6 D` | `Q W E R` |
| `7 8 9 E` | `A S D F` |
| `A 0 B F` | `Z X C V` |

| Key | Action |
|---|---|
| Space | pause / resume |
| N | step one instruction (while paused) |
| M | step one frame (while paused) |
| Backspace | reset |
| F1 | trace on/off (printed in the terminal) |
| + / - | more / fewer instructions per frame |
| Esc | quit |

You can also drag a `.ch8` file onto the window.

## Project structure

| File | What it does |
|---|---|
| `chip8/cpu.py` | machine state, fetch / decode / execute, timers, DXYN, trace |
| `chip8/config.py` | colours, speed, keypad layout, quirks |
| `chip8/extra.py` | the extra instruction from the variant sheet |
| `main.py` | pygame console: 10×10 pixels, 60 FPS, keypad, beep, pause/step/reset |
| `text_mode.py` | runs a ROM without a window and prints the screen as text |
| `tools/make_extra_test.py` | builds `roms/extra_test.ch8` (hex test program for the extra instruction) |
| `tests/test_cpu.py` | unit tests + test ROM checks |

## Design notes

* **Main cycle**: fetch `opcode = (mem[pc] << 8) | mem[pc+1]`, `pc += 2`, decode X, Y, N, NN, NNN with
  shifts and masks, execute with a `match` on the first 4 bits.
* **Timing**: 60 frames per second, 11 instructions per frame (`--ipf` / `+ -` to change).
  Both timers decrease once per frame, not once per instruction.
* **DXYN**: sprite is XORed onto the screen, VF = 1 when a pixel is erased. The start
  position wraps, pixels past the edge are cut off.
* **Quirks** (`chip8/config.py`, original COSMAC VIP behaviour, as in the assignment table):
  8XY1/2/3 reset VF; 8XY6/8XYE shift VY; FX55/FX65 increase I; DXYN waits for the next
  frame; sprites are clipped; BNNN uses V0. FX0A finishes when the key is released.

## Test status

| Test ROM | Result |
|---|---|
| 1-chip8-logo, 2-ibm-logo | OK |
| 3-corax+ | all ✓ |
| 4-flags | all ✓ |
| 5-quirks (CHIP-8 mode) | all ✓ (vF reset, memory, display wait, clipping, shifting, jumping) |
| 6-keypad | EX9E, EXA1, FX0A OK |

## Games (roms/games, from the CHIP-8 Archive, CC0)

| Game | Suggested `--ipf` (archive tick rate) |
|---|---|
| br8kout | 7 |
| flightrunner | 15 |
| down8 | 15 |
| caveexplorer | 20 |
| superpong | 30 |
| slipperyslope | 30 |

Octo games usually use W A S D (keypad 5, 7, 8, 9) to move and E (keypad 6) for action.

## Week 3: performance analysis

```bash
# optional: record 2 minutes of real play for each game (otherwise a random-key bot plays)
.venv/bin/python main.py roms/games/br8kout.ch8 --record analysis/inputs/br8kout.json

.venv/bin/python -m analysis.run_all     # tables, CSV and graphs (~10 s)
./tools/build_report.sh                  # report/REPORT.md -> report/REPORT.pdf
```

| File | What it does |
|---|---|
| `analysis/variant.py` | games, DXYN cost per row, miss penalty (from the variant sheet) |
| `analysis/isa.py` | instruction groups, cycle costs, registers read (for hazards) |
| `analysis/profile.py` | plays a game for 2 min: IC, CPI, pipeline stalls, memory trace |
| `analysis/cache.py` | cache simulator: size, block size, direct-mapped / 2-way / 4-way, LRU |
| `analysis/run_all.py` | runs everything, writes `report/results.md` and `report/figures/` |
| `report/REPORT.md` | the performance report |

## Extra instruction (variant sheet)

**TODO:** not filled in yet. `chip8/extra.py` currently contains an *example*
(`5XY1`: VX = VX × VY low byte, VF = high byte) and `roms/extra_test.ch8` shows `A8 3`
for 0x12 × 0x34 = 0x03A8. Replace both with the instruction from our sheet.
