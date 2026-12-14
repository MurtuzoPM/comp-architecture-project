# CHIP-8 Emulator — COMP 3021 Final Project

Python CHIP-8 machine for the architecture course. The interpreter in
`chip8/cpu.py` only tracks machine state. The window in `main.py` is pygame-ce.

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

Menu-driven Timendus ROMs can be pointed at one test with `--set` in text mode,
for example `text_mode.py roms/tests/5-quirks.ch8 --set 0x1FF=1 --frames 900`.
The address has to sit inside the 4 KB map, and the value has to be a single byte.
A ROM larger than the space above `0x200` is refused before it is installed.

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

A `.ch8` file can be dropped onto the window. Other file types are ignored.

## Project structure

| File | What it does |
|---|---|
| `chip8/cpu.py` | registers, memory, fetch / decode / execute, timers, DXYN, trace |
| `chip8/config.py` | colours, speed, keypad, quirks, maximum ROM size |
| `main.py` | pygame window: 10×10 pixels, 60 FPS, keypad, beep, pause/step/reset |
| `text_mode.py` | runs a ROM with no window and prints the screen as text |
| `tests/test_cpu.py` | instruction checks, ROM size checks, and test-ROM screens |

## Design notes

* **Main cycle**: read `opcode = (mem[pc] << 8) | mem[pc+1]`, advance `pc` by 2,
  split out X, Y, N, NN, and NNN with shifts and masks, then `match` on the top nibble.
* **Timing**: 60 frames per second and 11 instructions per frame (`--ipf`, or `+` / `-`).
  Both timers step down once per frame, not once per opcode.
* **DXYN**: the sprite is XORed into the framebuffer and VF becomes 1 if a lit pixel
  is cleared. The anchor wraps; pixels that would leave the screen are dropped.
* **Quirks** (`chip8/config.py`, COSMAC VIP, as in the assignment table):
  8XY1/2/3 clear VF; 8XY6/8XYE shift VY; FX55/FX65 advance I; DXYN waits for the next
  frame; sprites are clipped; BNNN adds V0. FX0A completes when the key goes up.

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

.venv/bin/python -m analysis.run_all     # tables, CSV and graphs in report/ (~10 s)
```

| File | What it does |
|---|---|
| `analysis/variant.py` | games, DXYN cost per row, miss penalty (from the variant sheet, not filled in yet) |
| `analysis/isa.py` | instruction groups, cycle costs, registers read (for hazards) |
| `analysis/profile.py` | plays a game for 2 min: IC, CPI, pipeline stalls, memory trace |
| `analysis/cache.py` | cache model: size, block size, direct-mapped / 2-way / 4-way, LRU |
| `analysis/run_all.py` | runs the sweep and writes `report/results.md` plus `report/figures/` |

## Still waiting on the variant sheet

* the extra instruction and its hex test program (week 1, step 7)
* the team's screen colours (`chip8/config.py` is still white on black)
* the three games, the DXYN per-row cost, and the miss penalty (`analysis/variant.py`), then the report
