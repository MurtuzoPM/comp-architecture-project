---
title: "CHIP-8 Emulator — Week 3 Performance Report"
subtitle: "COMP 3021 Computer Architecture, Fall 2026 · Team F"
---

**Team F variant:** extra instruction 8XYD (VX = |VX − VY|), DXYN cost 3 cycles per row, miss penalty
25 cycles, orange on black. We chose to analyse **br8kout, flightrunner and superpong**. All numbers below
come from `python -m analysis.run_all`. Full tables are in `report/results.md`, and the raw cache results
are in `analysis/results/*.csv`.

## 1. Method

**Measurement.** Each game runs for 2 minutes of game time: 7,200 frames at 60 FPS and 11 instructions per
frame, with DXYN waiting for the next frame. The profiler (`analysis/profile.py`) decodes every executed
opcode, adds its cost, checks pipeline hazards and records every memory access. Input comes from a
fixed-seed "bot" that holds a random game key (W A S D Q E) for 10–45 frames at a time, so every run gives
the same numbers. Real play can be recorded with `main.py --record` and is then replayed instead.

**Instruction groups.** *Arithmetic/logic*: 7XNN, 8XY1–8XYE, 8XYD, CXNN, FX1E. *Data transfer*
(registers, timers, memory, screen): 00E0, 6XNN, 8XY0, ANNN, DXYN, FX07/15/18/29/33/55/65. *Control*:
00EE, 1NNN, 2NNN, BNNN, all skips, FX0A.

**Costs (multi-cycle CPU, 1 MHz).**

| Instruction | Cycles |
|---|---|
| Arithmetic/logic, including 8XYD | 1 |
| Other data transfer | 1 |
| Jumps and skips | 2 |
| Call and return | 3 |
| FX55/FX65 | 1 + (X+1) |
| FX33 | 1 + 3 |
| DXYN | 1 + 3·N |

FX0A waits by running itself again (PC − 2), so each repeat costs 2 cycles, like a jump back.
CPU time = IC × CPI × 1 µs.

**Pipeline.** 5 stages with forwarding: 4 cycles to fill the pipeline, then 1 cycle per instruction. We
add 2 lost cycles for every taken control transfer (taken skip, jump, call, return, FX0A repeat). We add 1
stall when an instruction reads a V register that FX65 loaded from memory just before it. As the
assignment specifies, DXYN rows and FX55 bytes add no extra cycles in this model.

**Cache.** The trace has one entry per byte access:

- two per fetch (`mem[pc]` and `mem[pc+1]`);
- one per sprite row read by DXYN;
- one per byte of FX33, FX55 and FX65.

The simulator (`analysis/cache.py`) is a unified cache with LRU replacement and write-allocate. Sizes are
16–512 B, blocks 2–16 B, direct-mapped, 2-way or 4-way. AMAT = 1 + miss rate × 25.

## 2. Instruction mix, CPI and CPU time

| Game | IC (2 min) | Arith | Data | Control | Cycles | CPI | CPU time |
|---|---:|---:|---:|---:|---:|---:|---:|
| br8kout | 56,968 | 9.6% | 34.1% | 56.3% | 116,410 | 2.04 | 116.4 ms |
| flightrunner | 50,367 | 9.0% | 40.4% | 50.5% | 98,790 | 1.96 | 98.8 ms |
| superpong | 48,587 | 6.4% | 20.3% | 73.3% | 126,884 | 2.61 | 126.9 ms |

![Instruction mix](figures/instruction_mix.png){width=85%}

**Control instructions are the largest group in every game.** CHIP-8 has no "branch if" instruction. A
condition is a skip (3XNN, 4XNN, EXA1 and so on) followed by a jump or call, so one `if` costs two control
instructions.

- Skips are 26% of instructions in br8kout and 31% in flightrunner.
- br8kout is built from small subroutines: 2NNN + 00EE are 24.7% of its instructions, at 3 cycles each.
- Arithmetic is under 10%: most of the work is comparing, branching and drawing.

**superpong spends 55% of its instructions waiting.** It shows a title screen and stops between points
with FX0A ("press a key"). 26,658 of its 48,587 instructions are FX0A repeats. Without them, superpong has
IC = 21,929 and **CPI = 3.36**, the highest of the three, because of drawing. Its sprites are 3.4 rows tall
on average (br8kout: 1.0, flightrunner: 1.4). At 3 cycles per row, DXYN takes 60% of superpong's active
cycles, against 15% in br8kout and 21% in flightrunner. Our DXYN cost per row matters most for games with
tall sprites.

**8XYD is never executed** by these games: it is our team's own instruction, and archive games do not use
it. We tested it with our own program (section 5).

Over 2 minutes the CPU needs only 99–127 ms of the 1 MHz clock: **about 0.1% of the available time.** The
limit of 11 instructions per frame, not the clock, sets the speed of the games.

## 3. Pipeline

| Game | Taken transfers | Load-use stalls | Pipeline CPI | Multi-cycle CPI | Speed-up |
|---|---:|---:|---:|---:|---:|
| br8kout | 29,395 (51.6%) | 0 | 2.03 | 2.04 | 1.01× |
| flightrunner | 20,773 (41.2%) | 0 | 1.82 | 1.96 | 1.07× |
| superpong | 33,556 (69.1%) | 0 | 2.38 | 2.61 | 1.10× |
| superpong without FX0A waits | 6,898 (31.5%) | 0 | 1.63 | 3.36 | 2.06× |

![CPI](figures/cpi.png){width=75%}

**The pipeline gives almost no speed-up for these games.** 41–69% of instructions are taken control
transfers, and each costs 2 lost cycles, so the ideal CPI of 1 becomes 1.8–2.4. That is close to the
multi-cycle CPU, where most instructions take only 1–2 cycles.

**Superpong's active code is the exception, at 2.06×.** This model does not charge 3 cycles per sprite
row, so the pipeline removes most of superpong's drawing cost. A real pipeline would also need several
memory cycles for a 3–5-row sprite, so this speed-up is an upper bound.

**There are no load-use stalls.** FX65 is the only instruction that loads registers from memory.
br8kout and flightrunner never run it. Superpong runs it 77 times, but never uses a loaded register in the
next instruction.

**Branch handling would help most:** predicting skips as "not taken", and computing the target of 1NNN or
2NNN early in decode.

## 4. Cache

![Miss rate, direct-mapped](figures/miss_rate_block_direct-mapped.png)

![Miss rate by associativity, 8-byte blocks](figures/miss_rate_assoc_block8.png)

![AMAT](figures/amat.png){width=75%}

| Game | Distinct bytes | Fetch share | DM 64 B, B=16 | 2-way 128 B, B=16 | 2-way 256 B, B=16 | 2-way 512 B, B=16 |
|---|---:|---:|---:|---:|---:|---:|
| br8kout | 197 | 96.3% | 10.3% (3.57) | 5.4% (2.35) | 0.0% (1.00) | 0.0% (1.00) |
| flightrunner | 255 | 94.8% | 14.0% (4.50) | 6.3% (2.56) | 2.3% (1.57) | 0.0% (1.00) |
| superpong | 510 | 87.6% | 10.3% (3.58) | 3.1% (1.77) | 1.3% (1.33) | 0.1% (1.02) |

Each cell is the miss rate, with AMAT in cycles in brackets.

**Spatial locality: bigger blocks lower the miss rate.** 88–96% of all accesses are instruction fetches,
and code runs in order. After a miss, the next instructions are in the same block: up to 7 more with
16-byte blocks. With 2-byte blocks, only the second byte of each fetch can hit, so a 16-byte direct-mapped
cache misses 58–66% of the time in br8kout and flightrunner. With 16-byte blocks the same cache misses
22–26% of the time. Sprite reads, a few rows stored one after another, gain in the same way.

**Temporal locality: the miss rate collapses when the working set fits.** Each game runs the same loop 60
times per second. br8kout uses 197 bytes and flightrunner 255, so in a cache of 128 B or less, blocks are
evicted before the loop comes around again. At 256 B the loop fits and only the first (compulsory) misses
remain: br8kout drops to 0.0%. Flightrunner, at 255 bytes, fills a 256 B cache almost exactly, so it keeps
some conflict misses (2.3% at 2-way). With 4 ways that falls to 0.2%.

Superpong uses 510 bytes, so it needs 512 B for the same effect: there it falls to 0.1% (2-way). It still
has the lowest miss rates in small caches. Its FX0A wait is a one-instruction loop with perfect temporal
locality, and that loop is 55% of its instructions.

**Associativity helps when code and data conflict.** Superpong reads more data than the other games (12%
of its accesses are sprite reads). Its sprites and code likely map to the same sets of a direct-mapped cache. At
64 B with 16-byte blocks, 2-way cuts its miss rate from 10.3% to 4.5%; at 512 B with 8-byte blocks, from
2.6% to 0.1%.

In very small caches, more ways can be *worse*: br8kout at 64 B with 2-byte blocks misses 30.9%
direct-mapped and 45.5% 4-way. The loop is larger than the cache, so LRU always evicts the block that will
be needed next. With fewer sets, more blocks compete for each set.

**Conclusion.**

- **Best cache:** 512 B, 2-way, 16-byte blocks. It keeps the miss rate at or below 0.1% in all three games
  (AMAT ≤ 1.02 cycles), even with our 25-cycle miss penalty.
- **Half the size:** 256 B, 4-way, 8-byte blocks still gives AMAT ≤ 1.24.
- **Why it works:** CHIP-8 games have small, hot loops (temporal locality) and mostly sequential code
  (spatial locality).
- **For the CPU,** branches limit performance, not data hazards. In games with tall sprites, the DXYN cost
  per row matters too.

## 5. Extra instruction: 8XYD

**8XYD sets VX = |VX − VY|**, the difference between VX and VY, always positive (`_alu` in `chip8/cpu.py`).
The sheet does not mention VF, so VF is left unchanged. It is grouped as arithmetic/logic, costs 1 cycle,
and reads VX and VY for the hazard check.

The test program `roms/extra_test.ch8` (hex listing and source in `tools/make_extra_test.py`) runs 8XYD on
four pairs. It prints one line per pair, VX, VY and the result:

| VX | VY | Result | What it checks |
|---|---|---|---|
| 50 | 20 | 30 | VX > VY |
| 20 | 50 | 30 | VX < VY (8XY5 would give D0) |
| 77 | 77 | 00 | equal values |
| 01 | FF | FE | largest gap (8XY5 would give 02) |

Six unit tests check the same values, and that VF stays unchanged.
