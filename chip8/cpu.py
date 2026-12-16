"""CHIP-8 interpreter: registers, memory, and the fetch/decode/execute loop.

Graphics and sound live outside this module, so the machine can be driven
from a terminal or from unit tests.
"""

import os
import random
import sys

from . import config
from .config import Quirks

# 16 glyphs, 5 bytes each, stored at FONT_ADDR. Each byte is one row of 4 pixels.
FONT = bytes([
    0xF0, 0x90, 0x90, 0x90, 0xF0,  # 0
    0x20, 0x60, 0x20, 0x20, 0x70,  # 1
    0xF0, 0x10, 0xF0, 0x80, 0xF0,  # 2
    0xF0, 0x10, 0xF0, 0x10, 0xF0,  # 3
    0x90, 0x90, 0xF0, 0x10, 0x10,  # 4
    0xF0, 0x80, 0xF0, 0x10, 0xF0,  # 5
    0xF0, 0x80, 0xF0, 0x90, 0xF0,  # 6
    0xF0, 0x10, 0x20, 0x40, 0x40,  # 7
    0xF0, 0x90, 0xF0, 0x90, 0xF0,  # 8
    0xF0, 0x90, 0xF0, 0x10, 0xF0,  # 9
    0xF0, 0x90, 0xF0, 0x90, 0x90,  # A
    0xE0, 0x90, 0xE0, 0x90, 0xE0,  # B
    0xF0, 0x80, 0x80, 0x80, 0xF0,  # C
    0xE0, 0x90, 0x90, 0x90, 0xE0,  # D
    0xF0, 0x80, 0xF0, 0x80, 0xF0,  # E
    0xF0, 0x80, 0xF0, 0x80, 0x80,  # F
])

# Week-3 memory trace tags, packed into bits 12-13 of each log entry.
FETCH = 0 << 12
READ = 1 << 12
WRITE = 2 << 12

W = config.SCREEN_W
H = config.SCREEN_H


class Chip8Error(Exception):
    """Raised when a program does something the machine cannot carry out."""


class Chip8:
    def __init__(self, quirks=None, seed=None):
        self.quirks = quirks or Quirks()
        self.rng = random.Random(seed)
        self.rom = b""
        self.trace = False
        self.trace_out = sys.stdout
        # If this is a list, each memory touch is stored as (kind << 12) | address.
        self.mem_log = None
        self.reset()

    # ------------------------------------------------------------------
    # State
    # ------------------------------------------------------------------
    def reset(self):
        self.memory = bytearray(config.MEMORY_SIZE)
        self.V = [0] * 16
        self.I = 0
        self.pc = config.PROGRAM_ADDR
        self.stack = []
        self.delay_timer = 0
        self.sound_timer = 0
        self.display = bytearray(W * H)
        self.keys = [False] * 16
        self.waiting_for_key = False
        self.released_key = None
        self.draw_flag = True
        self.cycles = 0

        font_at = config.FONT_ADDR
        self.memory[font_at:font_at + len(FONT)] = FONT
        if self.rom:
            self._copy_rom()

    def load_rom(self, data):
        """Install a ROM image and reset. Refuses anything that will not fit."""
        payload = bytes(data)
        limit = config.MAX_ROM_SIZE
        if len(payload) > limit:
            raise Chip8Error(f"ROM too big: {len(payload)} bytes (max {limit})")
        self.rom = payload
        self.reset()

    def load_rom_file(self, path):
        """Read a ROM from disk without pulling in more bytes than will fit.

        The size is checked before the body is kept, so a huge file cannot
        be loaded into the 4 KB address space.
        """
        limit = config.MAX_ROM_SIZE
        with open(path, "rb") as handle:
            payload = handle.read(limit + 1)
            if len(payload) > limit:
                # Prefer the real length in the message when the file is seekable.
                try:
                    real_size = os.fstat(handle.fileno()).st_size
                except OSError:
                    real_size = len(payload)
                raise Chip8Error(f"ROM too big: {real_size} bytes (max {limit})")
        self.load_rom(payload)

    def _copy_rom(self):
        origin = config.PROGRAM_ADDR
        self.memory[origin:origin + len(self.rom)] = self.rom

    # ------------------------------------------------------------------
    # Keys and timers (the console calls these once per frame)
    # ------------------------------------------------------------------
    def set_key(self, key, pressed):
        # FX0A completes on release, matching the original COSMAC VIP.
        was_down = self.keys[key]
        if was_down and not pressed and self.waiting_for_key:
            self.released_key = key
        self.keys[key] = pressed

    def tick_timers(self):
        if self.delay_timer:
            self.delay_timer -= 1
        if self.sound_timer:
            self.sound_timer -= 1

    @property
    def beeping(self):
        return self.sound_timer > 0

    # ------------------------------------------------------------------
    # Screen
    # ------------------------------------------------------------------
    def pixel(self, x, y):
        return self.display[y * W + x]

    def lit_pixels(self):
        """Number of framebuffer cells that are on."""
        return sum(self.display)

    def screen_text(self, on="#", off="."):
        lines = []
        for y in range(H):
            start = y * W
            row = self.display[start:start + W]
            lines.append("".join(on if cell else off for cell in row))
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Cycle
    # ------------------------------------------------------------------
    def run_frame(self, instructions):
        """Execute up to `instructions` opcodes, then stop for the next frame.

        With the display-wait quirk, a draw ends the frame early so the
        sprite is visible for a full 1/60 s.
        """
        for _ in range(instructions):
            opcode = self.step()
            drew = (opcode & 0xF000) == 0xD000
            if self.quirks.display_wait and drew:
                break

    def step(self):
        """Fetch one opcode, run it, and return the raw word."""
        pc = self.pc
        if pc > config.MEMORY_SIZE - 2:
            raise Chip8Error(f"PC out of memory: {pc:#05x}")

        hi = self.memory[pc]
        lo = self.memory[pc + 1]
        opcode = (hi << 8) | lo
        self.pc = (pc + 2) & 0xFFF
        self._note_fetch(pc)

        if self.trace:
            self._print_trace(pc, opcode)

        self.execute(opcode)
        self.cycles += 1
        return opcode

    def _note_fetch(self, pc):
        log = self.mem_log
        if log is None:
            return
        log.append(FETCH | pc)
        log.append(FETCH | (pc + 1))

    def _print_trace(self, pc, opcode):
        regs = " ".join(f"{v:02X}" for v in self.V)
        print(f"PC={pc:03X} OP={opcode:04X} I={self.I:03X} "
              f"DT={self.delay_timer:02X} ST={self.sound_timer:02X} V=[{regs}]",
              file=self.trace_out)

    def _skip(self):
        self.pc += 2

    def execute(self, opcode):
        x = (opcode >> 8) & 0xF
        y = (opcode >> 4) & 0xF
        n = opcode & 0xF
        nn = opcode & 0xFF
        nnn = opcode & 0xFFF
        V = self.V
        kind = opcode >> 12

        match kind:
            case 0x0:
                if opcode == 0x00E0:
                    self.display[:] = bytearray(W * H)
                    self.draw_flag = True
                elif opcode == 0x00EE:
                    if not self.stack:
                        raise Chip8Error(f"Stack underflow at {self.pc - 2:#05x}")
                    self.pc = self.stack.pop()
                # 0NNN is a machine call on the VIP; this interpreter ignores it.

            case 0x1:
                self.pc = nnn

            case 0x2:
                if len(self.stack) >= config.STACK_SIZE:
                    raise Chip8Error(f"Stack overflow at {self.pc - 2:#05x}")
                self.stack.append(self.pc)
                self.pc = nnn

            case 0x3:
                if V[x] == nn:
                    self._skip()

            case 0x4:
                if V[x] != nn:
                    self._skip()

            case 0x5:
                if n != 0:
                    self._unknown(opcode)
                if V[x] == V[y]:
                    self._skip()

            case 0x6:
                V[x] = nn

            case 0x7:
                V[x] = (V[x] + nn) & 0xFF

            case 0x8:
                self._alu(opcode, x, y, n)

            case 0x9:
                if n != 0:
                    self._unknown(opcode)
                if V[x] != V[y]:
                    self._skip()

            case 0xA:
                self.I = nnn

            case 0xB:
                # VIP quirk: the offset is always V0, not VX.
                self.pc = (nnn + V[0]) & 0xFFF

            case 0xC:
                V[x] = self.rng.randrange(256) & nn

            case 0xD:
                self._draw(V[x], V[y], n)

            case 0xE:
                pressed = self.keys[V[x] & 0xF]
                if nn == 0x9E:
                    if pressed:
                        self._skip()
                elif nn == 0xA1:
                    if not pressed:
                        self._skip()
                else:
                    self._unknown(opcode)

            case 0xF:
                self._misc(opcode, x, nn)

    def _alu(self, opcode, x, y, n):
        """8XYN arithmetic. VF is written last, so an op on VF keeps the flag."""
        V = self.V
        vx, vy = V[x], V[y]
        match n:
            case 0x0:
                V[x] = vy
            case 0x1 | 0x2 | 0x3:
                if n == 0x1:
                    V[x] = vx | vy
                elif n == 0x2:
                    V[x] = vx & vy
                else:
                    V[x] = vx ^ vy
                if self.quirks.vf_reset:
                    V[0xF] = 0
            case 0x4:
                total = vx + vy
                V[x] = total & 0xFF
                V[0xF] = 1 if total > 0xFF else 0
            case 0x5:
                V[x] = (vx - vy) & 0xFF
                V[0xF] = 1 if vx >= vy else 0
            case 0x6:
                src = vy if self.quirks.shift_uses_vy else vx
                V[x] = src >> 1
                V[0xF] = src & 1
            case 0x7:
                V[x] = (vy - vx) & 0xFF
                V[0xF] = 1 if vy >= vx else 0
            case 0xE:
                src = vy if self.quirks.shift_uses_vy else vx
                V[x] = (src << 1) & 0xFF
                V[0xF] = (src >> 7) & 1
            case 0xD:
                # Team F extra instruction: VX = |VX - VY|, always positive.
                # The variant sheet says nothing about VF, so VF is unchanged.
                V[x] = vx - vy if vx >= vy else vy - vx
            case _:
                self._unknown(opcode)

    def _misc(self, opcode, x, nn):
        V = self.V
        match nn:
            case 0x07:
                V[x] = self.delay_timer
            case 0x0A:
                if self.released_key is None:
                    self.waiting_for_key = True
                    self.pc -= 2
                else:
                    V[x] = self.released_key
                    self.released_key = None
                    self.waiting_for_key = False
            case 0x15:
                self.delay_timer = V[x]
            case 0x18:
                self.sound_timer = V[x]
            case 0x1E:
                self.I = (self.I + V[x]) & 0xFFFF
            case 0x29:
                self.I = config.FONT_ADDR + (V[x] & 0xF) * 5
            case 0x33:
                value = V[x]
                self._write(self.I, value // 100)
                self._write(self.I + 1, (value // 10) % 10)
                self._write(self.I + 2, value % 10)
            case 0x55:
                for i in range(x + 1):
                    self._write(self.I + i, V[i])
                if self.quirks.load_store_inc_i:
                    self.I = (self.I + x + 1) & 0xFFFF
            case 0x65:
                for i in range(x + 1):
                    V[i] = self._read(self.I + i)
                if self.quirks.load_store_inc_i:
                    self.I = (self.I + x + 1) & 0xFFFF
            case _:
                self._unknown(opcode)

    def _read(self, addr):
        addr &= 0xFFF
        if self.mem_log is not None:
            self.mem_log.append(READ | addr)
        return self.memory[addr]

    def _write(self, addr, value):
        addr &= 0xFFF
        if self.mem_log is not None:
            self.mem_log.append(WRITE | addr)
        self.memory[addr] = value & 0xFF

    def _draw(self, vx, vy, rows):
        """XOR a sprite. The anchor wraps; pixels past the edge are clipped."""
        x0 = vx % W
        y0 = vy % H
        self.V[0xF] = 0
        for row in range(rows):
            y = y0 + row
            if y >= H:
                if self.quirks.clip_sprites:
                    break
                y %= H
            sprite_byte = self._read(self.I + row)
            mask = 0x80
            for bit in range(8):
                if sprite_byte & mask:
                    x = x0 + bit
                    if x >= W:
                        if self.quirks.clip_sprites:
                            break
                        x %= W
                    self._xor_pixel(x, y)
                mask >>= 1
        self.draw_flag = True

    def _xor_pixel(self, x, y):
        idx = y * W + x
        if self.display[idx]:
            self.V[0xF] = 1
        self.display[idx] ^= 1

    def _unknown(self, opcode):
        raise Chip8Error(f"Unknown opcode {opcode:04X} at {self.pc - 2:#05x}")
