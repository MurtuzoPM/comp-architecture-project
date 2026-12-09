"""Run a ROM without a window and print the screen as text.

Examples:
    python text_mode.py roms/tests/2-ibm-logo.ch8
    python text_mode.py roms/tests/3-corax+.ch8 --frames 120
    python text_mode.py roms/tests/5-quirks.ch8 --set 0x1FF=1 --frames 600
    python text_mode.py roms/tests/2-ibm-logo.ch8 --trace --frames 2
"""

import argparse
import sys

from chip8 import Chip8, Chip8Error
from chip8 import config


def main():
    p = argparse.ArgumentParser(description="CHIP-8 in text mode")
    p.add_argument("rom")
    p.add_argument("--frames", type=int, default=300, help="frames to run (60 = 1 s)")
    p.add_argument("--ipf", type=int, default=config.INSTRUCTIONS_PER_FRAME,
                   help="instructions per frame")
    p.add_argument("--trace", action="store_true", help="print every instruction")
    p.add_argument("--set", action="append", default=[], metavar="ADDR=VAL",
                   help="poke a byte before running, e.g. 0x1FF=1 (test-suite menu)")
    args = p.parse_args()

    cpu = Chip8(seed=0)
    cpu.load_rom_file(args.rom)
    for item in args.set:
        addr, val = item.split("=")
        cpu.memory[int(addr, 0)] = int(val, 0)
    cpu.trace = args.trace

    try:
        for _ in range(args.frames):
            cpu.run_frame(args.ipf)
            cpu.tick_timers()
    except Chip8Error as e:
        print("ERROR:", e, file=sys.stderr)

    print(cpu.screen_text(on="█", off=" ") if sys.stdout.encoding.lower().startswith("utf")
          else cpu.screen_text())
    print(f"-- {cpu.cycles} instructions, PC={cpu.pc:03X}")


if __name__ == "__main__":
    main()
