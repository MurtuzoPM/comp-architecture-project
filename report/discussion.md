# Week 3 discussion

The numbers for this study come from `python -m analysis.run_all` after `analysis/variant.py` has the three games, the DXYN cost per row, and the miss penalty from the variant sheet. Until those three values are filled in, the sweep refuses to run, and this note does not invent them.

## What is being measured

Each game is played for 120 seconds at 60 frames per second. If a recording exists in `analysis/inputs/`, those keys are replayed. Otherwise a fixed-seed bot holds the usual movement keys, so a second run produces the same counts.

Every executed opcode is placed in one of three groups:

* arithmetic and logic, including the random instruction and `I = I + VX`
* data transfer, including loads, stores, timer copies, and `DXYN`
* control, including jumps, calls, skips, and the key-wait loop

## CPI and CPU time

Cycle costs follow the assignment. Arithmetic and ordinary transfers cost 1 cycle. Jumps, skips, and `FX0A` cost 2. Call and return cost 3. `FX55` and `FX65` cost 1 plus one cycle per register. `FX33` costs 4. `DXYN` costs 1 plus the team's cost for every sprite row.

CPU time is instruction count times CPI times the cycle time of a 1 MHz clock.

## Pipeline

The 5-stage estimate assumes forwarding. Filling the pipe costs 4 cycles. After that, each instruction issues in one cycle, plus 2 lost cycles for every taken jump, skip, call, or return, and 1 stall when an instruction reads a V register that the previous instruction loaded from memory. Only `FX65` loads V registers from memory, so load-use stalls are rare unless a game immediately uses a value it just loaded.

## Cache

The trace records every byte fetched and every data byte read or written in the 4 KB memory. The screen is not part of that memory, so drawing a pixel is not a cache access. The simulator treats reads and writes the same, allocates on a miss, and replaces the least recently used line.

The sweep covers 16 to 512 byte caches, block sizes of 2, 4, 8, and 16 bytes, and direct-mapped, 2-way, and 4-way organizations. AMAT is 1 cycle plus the miss rate times the team's miss penalty.

## Locality, before the plots

Two patterns in this machine decide the plots.

Temporal locality comes from the loops games sit in. The same few dozen instructions around the program counter are fetched every frame, so a cache that can hold the inner loop stops missing on fetches. That is why miss rate should fall as the cache grows, and then flatten once the working set of code fits.

Spatial locality comes from instructions and sprites being stored in order. A fetched opcode is two adjacent bytes, and a sprite is a run of bytes at `I`. A larger block pulls those neighbours in on the miss, so the next row or the next instruction hits. If the block is larger than the run the game actually uses, the extra bytes are wasted and can evict a line that was still needed. That is the usual reason a mid-sized block beats both the smallest and the largest block.

Associativity matters when two hot addresses land in the same set: the font, a sprite, and the loop can thrash a direct-mapped cache. A second or third way keeps both lines. Once the cache is large enough to hold the working set, extra ways change the miss rate very little.

The generated tables in `report/results.md` and the figures in `report/figures/` are the place to check which size, block, and associativity actually win for the three assigned games.
