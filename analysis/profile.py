"""Play one game for two minutes and collect the week-3 counts.

Keys come from a recording (`python main.py GAME --record FILE`) when one
exists. Otherwise a fixed-seed bot holds the usual movement keys, so a
repeat run produces the same totals.
"""

import json
import os
import random
from array import array
from collections import Counter

from chip8 import Chip8, config
from . import isa, variant

ROOT = os.path.join(os.path.dirname(__file__), "..")
BOT_KEYS = [0x5, 0x7, 0x8, 0x9, 0x6, 0x4]   # keypad W A S D E Q, the usual Octo layout


def bot_inputs(frames, seed=1):
    """Synthetic play: one key, or none, held for 10 to 45 frames."""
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
        self.by_name = Counter()          # how often each opcode pattern ran
        self.by_group = Counter()         # how often each instruction group ran
        self.cycles_by_group = Counter()  # multi-cycle cost summed by group
        self.taken = 0                    # jumps, skips, calls, and returns that diverted
        self.load_use_stalls = 0
        self.trace = array("H")           # (kind << 12) | address for every touch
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
        return self.cycles / variant.CLOCK_HZ          # IC * CPI * cycle time

    @property
    def pipeline_cycles(self):
        # Five stages: four cycles to fill, then one issue per cycle plus stalls.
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

        for _ in range(ipf):                      # matches Chip8.run_frame, including the draw break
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

            # A control op is "taken" when the PC is not simply the next word.
            if group == isa.CONTROL and cpu.pc != pc + 2 and name != "0NNN":
                p.taken += 1
            # Stall when this opcode reads a register the previous one loaded.
            if prev_loads and prev_loads & isa.reads(name, op):
                p.load_use_stalls += 1
            prev_loads = isa.loads(name, op)

            if cpu.quirks.display_wait and name == "DXYN":
                break
        cpu.tick_timers()

        p.trace.extend(log)
        log.clear()

    return p
