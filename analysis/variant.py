"""Constants for the week-3 performance run.

Anything left as None still has to come from the variant sheet.
Fill those in, then run:   python -m analysis.run_all
"""

# ---- From the variant sheet ------------------------------------------------
GAMES = None                  # three titles under roms/games, e.g. ["a", "b", "c"]
DRAW_ROW_COST = None          # extra cycles charged for each row of a DXYN sprite
MISS_PENALTY = None           # cycles added on a cache miss

# ---- Fixed by the assignment -----------------------------------------------
HIT_TIME = 1                  # cycles on a hit
CLOCK_HZ = 1_000_000          # 1 MHz
PLAY_SECONDS = 120            # length of each measured session
CACHE_SIZES = [16, 32, 64, 128, 256, 512]     # bytes
BLOCK_SIZES = [2, 4, 8, 16]                   # bytes
ASSOCIATIVITIES = [1, 2, 4]                   # 1 means direct-mapped


def check():
    missing = [name for name in ("GAMES", "DRAW_ROW_COST", "MISS_PENALTY")
               if globals()[name] is None]
    if missing:
        raise SystemExit("analysis/variant.py: fill in " + ", ".join(missing)
                         + " from the variant sheet first")
