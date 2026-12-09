---
title: "CHIP-8 Emulator — Week 3 Performance Report"
subtitle: "COMP 3021 Computer Architecture, Fall 2026"
---

> **DRAFT — variant values are placeholders.** The three games, the DXYN cost per row
> (2 cycles) and the miss penalty (20 cycles) are not yet the numbers from our variant
> sheet. All numbers and graphs are regenerated with `python -m analysis.run_all`.
> Full tables: `report/results.md`; raw cache data: `analysis/results/*.csv`.

## 1. Method

**Measurement.** Each game runs in our emulator for 2 minutes of game time
(7,200 frames at 60 FPS, 11 instructions per frame, DXYN waits for the next frame). The
profiler (`analysis/profile.py`) decodes every executed opcode, adds its cost, checks
pipeline hazards and records every memory access. Input comes from a recording of
real play (`main.py --record`) when there is one; otherwise a "bot" holds a random game
key (W A S D Q E) for 10–45 frames at a time. The random seed is fixed, so every run
gives the same numbers.

**Instruction groups.** *Arithmetic/logic*: 7XNN, 8XY1–8XYE, CXNN, FX1E.
*Data transfer* (registers, timers, memory, screen): 00E0, 6XNN, 8XY0, ANNN, DXYN,
FX07/15/18/29/33/55/65. *Control*: 00EE, 1NNN, 2NNN, BNNN, all skips, FX0A.

**Costs (multi-cycle CPU, 1 MHz).** Arithmetic/logic 1; jumps and skips 2; call and return 3;
FX55/FX65 1 + (X+1); FX33 1 + 3; DXYN 1 + 2·N; other data transfer 1. FX0A waits by
running itself again (PC − 2), so each repeat costs 2 cycles, like a jump back.
CPU time = IC × CPI × 1 µs.

**Pipeline.** 5 stages with forwarding: 4 cycles to fill the pipeline, then 1 cycle per instruction.
We add 2 lost cycles for every taken control transfer (taken skip, jump, call, return,
FX0A repeat) and 1 stall when an instruction reads a V register loaded from memory by FX65 just
before it. As the assignment says, DXYN rows and FX55 bytes add no extra cycles in this model.

**Cache.** The trace has one entry per byte access: two per fetch (`mem[pc]`, `mem[pc+1]`),
one per sprite row read by DXYN, one per byte of FX33/FX55/FX65. The simulator
(`analysis/cache.py`) is a unified cache with LRU and write-allocate. Sizes are 16–512 B, blocks
2–16 B, direct-mapped/2-way/4-way. AMAT = 1 + miss rate × 20.

## 2. Instruction mix, CPI and CPU time

| Game | IC (2 min) | Arith | Data | Control | Cycles | CPI | CPU time |
|---|---:|---:|---:|---:|---:|---:|---:|
| br8kout | 56,968 | 9.6% | 34.1% | 56.3% | 111,989 | 1.97 | 112.0 ms |
| flightrunner | 50,367 | 9.0% | 40.4% | 50.5% | 93,265 | 1.85 | 93.3 ms |
| caveexplorer | 75,400 | 6.3% | 6.9% | 86.9% | 148,307 | 1.97 | 148.3 ms |

![Instruction mix](figures/instruction_mix.png){width=85%}

**Control instructions are the largest group in every game.** CHIP-8 has no
"branch if" instruction. A condition is a skip (3XNN/4XNN/EXA1…) followed by a jump
or call, so one `if` costs two control instructions. Skips are 26% (br8kout) and 31%
(flightrunner) of all instructions. br8kout is also built from small subroutines:
2NNN + 00EE are 24.7% of its instructions, and each costs 3 cycles. Arithmetic is
under 10%: most of the work is comparing, branching and drawing.

**caveexplorer is a turn-based game.** It waits for every move with FX0A, and 56,674
of its 75,400 instructions (75%) are FX0A repeats while it waits for a key. This idle
loop inflates the IC and the control share. Without the FX0A repeats, caveexplorer has
IC = 18,726 and CPI = 1.87, close to the other games.

Over 2 minutes the CPU needs only 93–148 ms of the 1 MHz clock, i.e. **under 0.15%
of the available time.** A 1970s CPU this slow could run these games. The
11-instructions-per-frame limit, not the clock, sets the speed.

## 3. Pipeline

| Game | Taken transfers | Load-use stalls | Pipeline CPI | Multi-cycle CPI | Speed-up |
|---|---:|---:|---:|---:|---:|
| br8kout | 29,395 (51.6%) | 0 | 2.03 | 1.97 | 0.97× |
| flightrunner | 20,773 (41.2%) | 0 | 1.82 | 1.85 | 1.01× |
| caveexplorer | 62,544 (82.9%) | 351 | 2.66 | 1.97 | 0.74× |
| caveexplorer without FX0A waits | 5,870 (31.3%) | 351 | 1.65 | 1.87 | 1.13× |

![CPI](figures/cpi.png){width=75%}

**The pipeline gives almost no speed-up.** Between 41% and 83% of instructions are taken
control transfers, and each costs 2 lost cycles. So the ideal CPI of 1 becomes about
1.8–2.0. That is about the same as the multi-cycle CPU, where most instructions already
take only 1–2 cycles. **Load-use stalls are almost zero.** FX65 is the only
instruction that loads registers from memory. br8kout and flightrunner never run it,
and caveexplorer runs it 439 times (351 stalls). **Branch handling is what would help:** predicting skips
as "not taken" and computing the target of 1NNN/2NNN early in decode.

## 4. Cache

![Miss rate, direct-mapped](figures/miss_rate_block_direct-mapped.png)

![Miss rate by associativity, 8-byte blocks](figures/miss_rate_assoc_block8.png)

![AMAT](figures/amat.png){width=75%}

| Game | Distinct bytes used | Fetch share | DM 64 B, B=16 | 2-way 128 B, B=16 | 2-way 256 B, B=16 |
|---|---:|---:|---:|---:|---:|
| br8kout | 197 | 96.3% | 10.3% (AMAT 3.06) | 5.4% (2.08) | 0.0% (1.00) |
| flightrunner | 255 | 94.8% | 14.0% (3.80) | 6.3% (2.25) | 2.3% (1.46) |
| caveexplorer | 1,147 | 98.0% | 2.7% (1.53) | 1.5% (1.29) | 0.7% (1.14) |

**Bigger blocks lower the miss rate at every size (spatial locality).** About 95–98% of all
accesses are instruction fetches, and code runs in order. After a miss on one
instruction, the next 2–7 instructions are in the same block. With 2-byte blocks the
second byte of each fetch is the only hit, so a small cache misses about 50–65% of the time.
With 16-byte blocks a 16-byte cache already gets about 75% hits. Sprite reads (DXYN reads several
sequential rows) gain from large blocks in the same way.

**Performance jumps when the cache holds the working set (temporal locality).** The
main loops of br8kout (197 bytes in total) and flightrunner (255 bytes) run 60 times per
second. A cache of 128 B or less cannot hold the whole loop, so blocks are evicted
before they come around again. At 256 B the loop fits, and only the first (compulsory)
misses and a few conflict misses remain. The miss rate drops to 0–2.3%, and with 4 ways
to 0.0–0.3%, so AMAT ≈ the 1-cycle hit time.
caveexplorer uses 1,147 bytes, more than the largest cache, but its miss rate is low at
every size. Most of its time is spent in a tiny FX0A waiting loop with perfect
temporal locality. The rest is normal misses when a turn runs.

**Associativity helps only when blocks conflict.** For br8kout at 128 B, 4-way cuts the
miss rate from 5–9% (direct-mapped and 2-way) to 2.8–3.5%. The likely cause: two hot
code regions map to the same sets. In
small caches (16–64 B) more ways can be *worse* (br8kout 64 B, 2-byte blocks: DM 30.9%,
4-way 45.5%). The loop is larger than the cache, and LRU always evicts the block that
will be needed next. With fewer sets, more blocks compete for each set.

**Conclusion.** A 256-byte, 4-way cache with 16-byte blocks has a miss rate of at most 0.5%
in all three games (AMAT ≤ 1.10 cycles). Over 99.5% of accesses hit, and this follows from the small,
hot loops of CHIP-8 games (temporal locality) and their mostly sequential code
(spatial locality). For the CPU, branches limit performance, not data hazards.
