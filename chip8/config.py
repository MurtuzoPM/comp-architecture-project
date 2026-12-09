"""Team settings. Values marked VARIANT come from our variant sheet."""

# ---- Screen -------------------------------------------------------------
SCREEN_W = 64
SCREEN_H = 32
PIXEL_SIZE = 10                     # each CHIP-8 pixel = 10x10 window pixels

# VARIANT: team colours (R, G, B). Replace with the colours from the sheet.
COLOR_ON = (255, 176, 0)            # lit pixel
COLOR_OFF = (20, 12, 28)            # background

# ---- Timing -------------------------------------------------------------
FPS = 60                            # frames per second, timers tick once per frame
INSTRUCTIONS_PER_FRAME = 11         # spec: about 10-12 instructions per frame

# ---- Memory layout ------------------------------------------------------
FONT_ADDR = 0x050
PROGRAM_ADDR = 0x200
MEMORY_SIZE = 4096
STACK_SIZE = 16

# ---- Keypad -------------------------------------------------------------
# CHIP-8 keypad      PC keyboard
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
    """Behaviour that differs between CHIP-8 versions.

    Defaults follow the table in the assignment (original COSMAC VIP CHIP-8).
    """

    def __init__(self):
        self.vf_reset = True        # 8XY1/8XY2/8XY3 set VF = 0
        self.shift_uses_vy = True   # 8XY6/8XYE: VX = VY >> 1 / VY << 1
        self.load_store_inc_i = True  # FX55/FX65 leave I = I + X + 1 (original VIP)
        self.display_wait = True    # DXYN waits for the next frame (vblank)
        self.clip_sprites = True    # pixels past the screen edge are cut off
        self.jump_uses_v0 = True    # BNNN jumps to NNN + V0 (not NNN + VX)
