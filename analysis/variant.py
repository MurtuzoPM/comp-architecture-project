"""VARIANT: numbers for the week 3 analysis.

TODO: every value marked PLACEHOLDER must be replaced with the number from our
variant sheet. After changing them, run:   python -m analysis.run_all
"""

# The three games we analyse (file names in roms/games).       PLACEHOLDER
GAMES = ["br8kout", "flightrunner", "caveexplorer"]

# DXYN costs 1 cycle + DRAW_ROW_COST cycles per sprite row.     PLACEHOLDER
DRAW_ROW_COST = 2

# Cache miss penalty in cycles (AMAT = hit time + miss rate * penalty). PLACEHOLDER
MISS_PENALTY = 20

# Fixed by the assignment (not on the variant sheet)
HIT_TIME = 1                  # cycles
CLOCK_HZ = 1_000_000          # 1 MHz
PLAY_SECONDS = 120            # 2 minutes of play
CACHE_SIZES = [16, 32, 64, 128, 256, 512]     # bytes
BLOCK_SIZES = [2, 4, 8, 16]                   # bytes
ASSOCIATIVITIES = [1, 2, 4]                   # 1 = direct-mapped
