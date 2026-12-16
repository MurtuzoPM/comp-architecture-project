"""Window, timing, memory map, keypad, and CHIP-8 quirk flags."""

# ---- Screen -------------------------------------------------------------
SCREEN_W = 64
SCREEN_H = 32
PIXEL_SIZE = 10                     # one CHIP-8 pixel drawn as a 10x10 block

# Screen colours (R, G, B). Team F variant sheet: orange on black.
COLOR_ON = (255, 165, 0)
COLOR_OFF = (0, 0, 0)

# ---- Timing -------------------------------------------------------------
FPS = 60                            # timers count down once per frame
INSTRUCTIONS_PER_FRAME = 11         # about 10-12 opcodes between timer ticks

# ---- Memory layout ------------------------------------------------------
FONT_ADDR = 0x050
PROGRAM_ADDR = 0x200
MEMORY_SIZE = 4096
STACK_SIZE = 16
MAX_ROM_SIZE = MEMORY_SIZE - PROGRAM_ADDR

# ---- Keypad -------------------------------------------------------------
# CHIP-8 hex pad laid out on the left side of a PC keyboard:
#   1 2 3 C            1 2 3 4
#   4 5 6 D            Q W E R
#   7 8 9 E            A S D F
#   A 0 B F            Z X C V
KEY_LAYOUT = {
    "1": 0x1, "2": 0x2, "3": 0x3, "4": 0xC,
    "q": 0x4, "w": 0x5, "e": 0x6, "r": 0xD,
    "a": 0x7, "s": 0x8, "d": 0x9, "f": 0xE,
    "z": 0xA, "x": 0x0, "c": 0xB, "v": 0xF,
}

# ---- Sound --------------------------------------------------------------
BEEP_FREQ = 440                     # Hz
BEEP_VOLUME = 0.15


class Quirks:
    """Places where CHIP-8 versions disagree.

    These defaults match the assignment table: original COSMAC VIP CHIP-8.
    """

    def __init__(self):
        self.vf_reset = True          # 8XY1/8XY2/8XY3 clear VF
        self.shift_uses_vy = True     # 8XY6/8XYE shift VY into VX
        self.load_store_inc_i = True  # FX55/FX65 leave I pointing past the block
        self.display_wait = True      # DXYN waits for the next frame
        self.clip_sprites = True      # sprite pixels past the edge are dropped
        self.jump_uses_v0 = True      # BNNN adds V0 (VIP), not VX
