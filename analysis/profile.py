"""Play a game for 2 minutes and measure it (week 3, steps 1-4).

Input comes from a recording made with  `python main.py GAME --record FILE`
or, if there is no recording, from a simple "bot" that presses random game keys
(fixed seed, so every run gives the same numbers).
"""

import json
import os
import random
from array import array
from collections import Counter

from chip8 import Chip8, config
from . import isa, variant

ROOT = os.path.join(os.path.dirname(__file__), "..")
BOT_KEYS = [0x5, 0x7, 0x8, 0x9, 0x6, 0x4]   # W A S D E Q: the usual Octo keys


def bot_inputs(frames, seed=1):
    """Random play: hold one key (or nothing) for 10-45 frames at a time."""
    rng = random.Random(seed)
    masks = []
    while len(masks) < frames:
        key = rng.choice(BOT_KEYS) if rng.random() < 0.7 else None
        mask = 0 if key is None else 1 << key
        masks.extend([mask] * rng.randint(10, 45))
    return masks[:frames]


def load_inputs(game, frames):
    path = os.path.join(ROOT, "analysis", "inputs", f"{game}.json")
    if os.path.exists(path):
        with open(path) as f:
            rec = json.load(f)
        masks = rec["keys_per_frame"][:frames]
        masks += [0] * (frames - len(masks))
        return masks, f"recorded play ({len(rec['keys_per_frame']) / 60:.0f} s)"
    return bot_inputs(frames), "bot (random keys)"


class Profile:
    def __init__(self, game):
        self.game = game
        self.by_name = Counter()          # instruction count per opcode pattern
        self.by_group = Counter()         # instruction count per group
        self.cycles_by_group = Counter()  # multi-cycle CPU cycles per group
        self.taken = 0                    # taken jumps / skips / calls / returns
        self.load_use_stalls = 0
        self.trace = array("H")           # memory trace: (kind << 12) | address
        self.input_source = ""
        self.frames = 0

    @property
    def ic(self):
        return sum(self.by_group.values())

    @property
    def cycles(self):
        return sum(self.cycles_by_group.values())

    @property
    def cpi(self):
        return self.cycles / self.ic

    @property
    def cpu_time(self):
        return self.cycles / variant.CLOCK_HZ          # = IC * CPI * clock cycle time

    @property
    def pipeline_cycles(self):
        # 5 stages: 4 cycles to fill, then 1 instruction per cycle + lost cycles
        return 4 + self.ic + 2 * self.taken + self.load_use_stalls

    @property
    def pipeline_cpi(self):
        return self.pipeline_cycles / self.ic


def profile_game(game, ipf=config.INSTRUCTIONS_PER_FRAME):
    variant.check()
    frames = variant.PLAY_SECONDS * config.FPS
    masks, source = load_inputs(game, frames)

    cpu = Chip8(seed=0)
    cpu.load_rom_file(os.path.join(ROOT, "roms", "games", f"{game}.ch8"))
    cpu.mem_log = log = []

    p = Profile(game)
    p.input_source = source
    p.frames = frames
    prev_loads = set()
    cost_cache = {}

    for mask in masks:
        for k in range(16):
            cpu.set_key(k, bool(mask >> k & 1))

        for _ in range(ipf):                      # same as Chip8.run_frame
            pc = cpu.pc
            op = cpu.step()
            name = isa.mnemonic(op)
            group = isa.group(name)

            p.by_name[name] += 1
            p.by_group[group] += 1
            key = (name, op)
            if key not in cost_cache:
                cost_cache[key] = isa.cycles(name, op, variant.DRAW_ROW_COST)
            p.cycles_by_group[group] += cost_cache[key]

            # Pipeline: was the jump / skip taken?  (normal next pc = pc + 2)
            if group == isa.CONTROL and cpu.pc != pc + 2 and name != "0NNN":
                p.taken += 1
            # Pipeline: load-use hazard with the instruction just before
            if prev_loads and prev_loads & isa.reads(name, op):
                p.load_use_stalls += 1
            prev_loads = isa.loads(name, op)

            if cpu.quirks.display_wait and name == "DXYN":
                break
        cpu.tick_timers()

        p.trace.extend(log)
        log.clear()

    return p
