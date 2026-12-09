"""Numbers for the week 3 analysis.

The values set to None come from our variant sheet (not given yet).
Fill them in, then run:   python -m analysis.run_all
"""

# ---- From the variant sheet ------------------------------------------------
GAMES = None                  # the three games, e.g. ["name1", "name2", "name3"] (roms/games)
DRAW_ROW_COST = None          # DXYN = 1 cycle + DRAW_ROW_COST cycles per sprite row
MISS_PENALTY = None           # cache miss penalty in cycles

# ---- Fixed by the assignment -----------------------------------------------
HIT_TIME = 1                  # cycles
CLOCK_HZ = 1_000_000          # 1 MHz
PLAY_SECONDS = 120            # 2 minutes of play
CACHE_SIZES = [16, 32, 64, 128, 256, 512]     # bytes
BLOCK_SIZES = [2, 4, 8, 16]                   # bytes
ASSOCIATIVITIES = [1, 2, 4]                   # 1 = direct-mapped


def check():
    missing = [name for name in ("GAMES", "DRAW_ROW_COST", "MISS_PENALTY")
               if globals()[name] is None]
    if missing:
        raise SystemExit("analysis/variant.py: fill in " + ", ".join(missing)
                         + " from the variant sheet first")
