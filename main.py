"""Playable CHIP-8 window: keypad, beep, pause, step, and reset.

    python main.py roms/games/br8kout.ch8
    python main.py roms/games/flightrunner.ch8 --ipf 12
    python main.py roms/games/br8kout.ch8 --record analysis/inputs/br8kout.json

Controls
    CHIP-8 keypad   1 2 3 4 / Q W E R / A S D F / Z X C V
    Space           pause / resume
    N               step one instruction (while paused)
    M               step one frame (while paused)
    Backspace       reset the game
    F1              trace on/off (prints to terminal)
    + / -           more / fewer instructions per frame
    Esc             quit
    Drag a .ch8 file onto the window to load it.
"""

import argparse
import array
import json
import os
import sys

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame  # noqa: E402

from chip8 import Chip8, Chip8Error, config  # noqa: E402

STATUS_H = 24          # pixels reserved under the playfield for the status line
SAMPLE_RATE = 44100
ROM_SUFFIX = ".ch8"


def make_beep():
    """Square wave used while the sound timer is running. None if audio is missing."""
    try:
        pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=1)
    except pygame.error:
        return None
    period = SAMPLE_RATE // config.BEEP_FREQ
    amp = int(32767 * config.BEEP_VOLUME)
    half = period // 2
    length = period * config.BEEP_FREQ // 10
    samples = array.array("h", [amp if (i % period) < half else -amp for i in range(length)])
    if pygame.mixer.get_init()[2] == 2:               # driver opened the device in stereo
        samples = array.array("h", [s for s in samples for _ in (0, 1)])
    return pygame.mixer.Sound(buffer=samples.tobytes())


class Console:
    def __init__(self, rom_path, ipf, trace, record=None):
        pygame.init()
        self.scale = config.PIXEL_SIZE
        self.width = config.SCREEN_W * self.scale
        self.height = config.SCREEN_H * self.scale
        self.window = pygame.display.set_mode((self.width, self.height + STATUS_H))
        self.screen = pygame.Surface((config.SCREEN_W, config.SCREEN_H))
        self.font = pygame.font.Font(None, 22)
        self.clock = pygame.time.Clock()
        self.beep = make_beep()
        self.beep_playing = False

        self.key_map = {pygame.key.key_code(k): v for k, v in config.KEY_LAYOUT.items()}

        # --record stores one key mask per frame so the analysis can replay
        # this session. Seeding the RNG keeps CXNN repeatable too.
        self.record_path = record
        self.recorded = []
        self.cpu = Chip8(seed=0 if record else None)
        self.cpu.trace = trace
        self.ipf = ipf
        self.paused = False
        self.message = ""
        self.rom_name = ""
        self.load(rom_path)

    # ------------------------------------------------------------------
    def load(self, path):
        try:
            self.cpu.load_rom_file(path)
        except (OSError, Chip8Error) as e:
            self.message = f"cannot load: {e}"
            return
        self.rom_name = os.path.basename(path)
        self.cpu.rng.seed(0 if self.record_path else None)
        self.recorded = []
        self.paused = False
        self.message = ""
        pygame.display.set_caption(f"CHIP-8 - {self.rom_name}")

    def reset(self):
        self.cpu.reset()
        self.cpu.rng.seed(0 if self.record_path else None)
        self.recorded = []                            # a reset starts a new recording
        self.paused = False
        self.message = "reset"

    def _load_dropped(self, path):
        """Accept a dropped file only when it is a CHIP-8 ROM."""
        if not path.lower().endswith(ROM_SUFFIX):
            self.message = "drop a .ch8 file"
            return
        self.load(path)

    # ------------------------------------------------------------------
    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.DROPFILE:
                self._load_dropped(event.file)
            elif event.type in (pygame.KEYDOWN, pygame.KEYUP):
                down = event.type == pygame.KEYDOWN
                if event.key in self.key_map:
                    self.cpu.set_key(self.key_map[event.key], down)
                elif down and not self.handle_hotkey(event.key):
                    return False
        return True

    def handle_hotkey(self, key):
        if key == pygame.K_ESCAPE:
            return False
        if key == pygame.K_SPACE:
            self.paused = not self.paused
            self.message = ""
        elif key == pygame.K_BACKSPACE:
            self.reset()
        elif key == pygame.K_n and self.paused:
            self.safe(self.cpu.step)
            self.message = f"step  PC={self.cpu.pc:03X}"
        elif key == pygame.K_m and self.paused:
            self.safe(self.frame)
            self.message = f"frame  PC={self.cpu.pc:03X}"
        elif key == pygame.K_F1:
            self.cpu.trace = not self.cpu.trace
            self.message = f"trace {'on' if self.cpu.trace else 'off'}"
        elif key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
            self.ipf = min(self.ipf + 1, 1000)
        elif key in (pygame.K_MINUS, pygame.K_KP_MINUS):
            self.ipf = max(self.ipf - 1, 1)
        return True

    # ------------------------------------------------------------------
    def frame(self):
        """One 1/60 s of machine time: a burst of opcodes, then one timer tick."""
        if self.record_path:
            self.recorded.append(sum(1 << k for k in range(16) if self.cpu.keys[k]))
        self.cpu.run_frame(self.ipf)
        self.cpu.tick_timers()

    def save_recording(self):
        if not self.record_path or not self.recorded:
            return
        os.makedirs(os.path.dirname(self.record_path) or ".", exist_ok=True)
        with open(self.record_path, "w") as f:
            json.dump({"rom": self.rom_name, "ipf": self.ipf, "seed": 0,
                       "keys_per_frame": self.recorded}, f)
        print(f"saved {len(self.recorded)} frames "
              f"({len(self.recorded) / config.FPS:.0f} s) to {self.record_path}")

    def safe(self, fn):
        try:
            fn()
        except Chip8Error as e:
            self.paused = True
            self.message = f"ERROR: {e}"
            print("ERROR:", e, file=sys.stderr)

    def update_sound(self):
        want = self.cpu.beeping and not self.paused
        if self.beep and want != self.beep_playing:
            if want:
                self.beep.play(loops=-1)
            else:
                self.beep.stop()
            self.beep_playing = want

    def draw(self):
        if self.cpu.draw_flag:
            on, off = config.COLOR_ON, config.COLOR_OFF
            d = self.cpu.display
            w = config.SCREEN_W
            for y in range(config.SCREEN_H):
                for x in range(w):
                    self.screen.set_at((x, y), on if d[y * w + x] else off)
            # each CHIP-8 pixel becomes a PIXEL_SIZE x PIXEL_SIZE square
            pygame.transform.scale(self.screen, (self.width, self.height),
                                   self.window.subsurface((0, 0, self.width, self.height)))
            self.cpu.draw_flag = False

        bar = pygame.Rect(0, self.height, self.width, STATUS_H)
        self.window.fill((0, 0, 0), bar)
        state = "PAUSED" if self.paused else "RUN"
        text = f"{self.rom_name}  {state}  ipf={self.ipf}  fps={self.clock.get_fps():.0f}"
        if self.message:
            text += "  |  " + self.message
        img = self.font.render(text, True, config.COLOR_ON)
        self.window.blit(img, (6, self.height + 5))
        pygame.display.flip()

    def run(self):
        running = True
        while running:
            running = self.handle_events()
            if not self.paused:
                self.safe(self.frame)
            self.update_sound()
            self.draw()
            self.clock.tick(config.FPS)
            if self.record_path:
                pygame.display.set_caption(
                    f"CHIP-8 - {self.rom_name} - REC {len(self.recorded) / config.FPS:.0f} s")
        self.save_recording()
        pygame.quit()


def main():
    p = argparse.ArgumentParser(description="CHIP-8 console")
    p.add_argument("rom", nargs="?", default="roms/tests/1-chip8-logo.ch8")
    p.add_argument("--ipf", type=int, default=config.INSTRUCTIONS_PER_FRAME,
                   help="instructions per frame (default %(default)s)")
    p.add_argument("--trace", action="store_true", help="print every instruction")
    p.add_argument("--record", metavar="FILE",
                   help="save the keys of every frame (for the week 3 analysis)")
    args = p.parse_args()
    Console(args.rom, args.ipf, args.trace, args.record).run()


if __name__ == "__main__":
    main()
