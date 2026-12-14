"""Run a ROM with no window and print the framebuffer as text.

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


def poke_memory(cpu, item):
    """Write one byte given as ADDR=VAL. Both sides accept 0x hex or decimal.

    Addresses outside the 4 KB map, and values outside a byte, are rejected
    before they can wrap or raise from the raw buffer.
    """
    addr_text, val_text = item.split("=", 1)
    addr = int(addr_text, 0)
    val = int(val_text, 0)
    if not 0 <= addr < config.MEMORY_SIZE:
        raise Chip8Error(f"poke address out of range: {addr:#x}")
    if not 0 <= val <= 0xFF:
        raise Chip8Error(f"poke value out of range: {val}")
    cpu.memory[addr] = val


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
    cpu.trace = args.trace

    try:
        for item in args.set:
            poke_memory(cpu, item)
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
