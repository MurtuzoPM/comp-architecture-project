"""CHIP-8 CPU: machine state + fetch / decode / execute.

This file has no pygame code, so it can be tested in a terminal.
"""

import random
import sys

from . import config, extra
from .config import Quirks

# Built-in font: 16 characters (0-F), 5 bytes each, 4 pixels wide.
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

# Kinds of memory access for the week 3 trace (stored in bits 12-13)
FETCH = 0 << 12
READ = 1 << 12
WRITE = 2 << 12

W = config.SCREEN_W
H = config.SCREEN_H


class Chip8Error(Exception):
    pass


class Chip8:
    def __init__(self, quirks=None, seed=None):
        self.quirks = quirks or Quirks()
        self.rng = random.Random(seed)
        self.rom = b""
        self.trace = False          # print every instruction (step 8)
        self.trace_out = sys.stdout
        # Week 3: when this is a list, every memory access is appended to it
        # as (kind << 12) | address, kind = FETCH / READ / WRITE.
        self.mem_log = None
        self.reset()

    # ------------------------------------------------------------------
    # Machine state
    # ------------------------------------------------------------------
    def reset(self):
        self.memory = bytearray(config.MEMORY_SIZE)   # 4 KB
        self.V = [0] * 16                              # V0..VF, 8 bits each
        self.I = 0                                     # 16-bit index register
        self.pc = config.PROGRAM_ADDR                  # program counter
        self.stack = []                                # return addresses (max 16)
        self.delay_timer = 0
        self.sound_timer = 0
        self.display = bytearray(W * H)                # 0 = off, 1 = on
        self.keys = [False] * 16
        self.waiting_for_key = False                   # set while FX0A waits
        self.released_key = None                       # key released during FX0A
        self.draw_flag = True                          # screen changed?
        self.cycles = 0                                # instructions executed

        self.memory[config.FONT_ADDR:config.FONT_ADDR + len(FONT)] = FONT
        if self.rom:
            self._copy_rom()

    def load_rom(self, data):
        max_size = config.MEMORY_SIZE - config.PROGRAM_ADDR
        if len(data) > max_size:
            raise Chip8Error(f"ROM too big: {len(data)} bytes (max {max_size})")
        self.rom = bytes(data)
        self.reset()

    def load_rom_file(self, path):
        with open(path, "rb") as f:
            self.load_rom(f.read())

    def _copy_rom(self):
        start = config.PROGRAM_ADDR
        self.memory[start:start + len(self.rom)] = self.rom

    # ------------------------------------------------------------------
    # Input / timers (called by the console once per frame)
    # ------------------------------------------------------------------
    def set_key(self, key, pressed):
        # FX0A on the original machine finishes when a key is released.
        if not pressed and self.keys[key] and self.waiting_for_key:
            self.released_key = key
        self.keys[key] = pressed

    def tick_timers(self):
        if self.delay_timer > 0:
            self.delay_timer -= 1
        if self.sound_timer > 0:
            self.sound_timer -= 1

    @property
    def beeping(self):
        return self.sound_timer > 0

    # ------------------------------------------------------------------
    # Display helpers
    # ------------------------------------------------------------------
    def pixel(self, x, y):
        return self.display[y * W + x]

    def screen_text(self, on="#", off="."):
        rows = []
        for y in range(H):
            row = self.display[y * W:(y + 1) * W]
            rows.append("".join(on if p else off for p in row))
        return "\n".join(rows)

    # ------------------------------------------------------------------
    # Main cycle
    # ------------------------------------------------------------------
    def run_frame(self, instructions):
        """Run up to `instructions` instructions (one 1/60 s frame)."""
        for _ in range(instructions):
            opcode = self.step()
            # Display wait quirk: after a draw, wait for the next frame.
            if self.quirks.display_wait and (opcode & 0xF000) == 0xD000:
                break

    def step(self):
        """Fetch, decode and execute one instruction. Returns the opcode."""
        pc = self.pc
        if pc > config.MEMORY_SIZE - 2:
            raise Chip8Error(f"PC out of memory: {pc:#05x}")

        # FETCH: 2 bytes, high byte first
        opcode = (self.memory[pc] << 8) | self.memory[pc + 1]
        self.pc = (pc + 2) & 0xFFF
        if self.mem_log is not None:
            self.mem_log.append(FETCH | pc)
            self.mem_log.append(FETCH | (pc + 1))

        if self.trace:
            self._print_trace(pc, opcode)

        self.execute(opcode)
        self.cycles += 1
        return opcode

    def _print_trace(self, pc, opcode):
        regs = " ".join(f"{v:02X}" for v in self.V)
        print(f"PC={pc:03X} OP={opcode:04X} I={self.I:03X} "
              f"DT={self.delay_timer:02X} ST={self.sound_timer:02X} V=[{regs}]",
              file=self.trace_out)

    def execute(self, opcode):
        # DECODE: split the opcode into its fields with shifts and masks
        x = (opcode >> 8) & 0xF       # bits 11-8
        y = (opcode >> 4) & 0xF       # bits 7-4
        n = opcode & 0xF              # lowest 4 bits
        nn = opcode & 0xFF            # lowest 8 bits
        nnn = opcode & 0xFFF          # lowest 12 bits
        V = self.V

        # Extra instruction from our variant sheet (see extra.py)
        if extra.matches(opcode):
            extra.execute(self, opcode)
            return

        # EXECUTE: switch on the first 4 bits
        match opcode >> 12:
            case 0x0:
                if opcode == 0x00E0:                      # 00E0 clear screen
                    self.display[:] = bytes(W * H)
                    self.draw_flag = True
                elif opcode == 0x00EE:                    # 00EE return
                    if not self.stack:
                        raise Chip8Error(f"Stack underflow at {self.pc - 2:#05x}")
                    self.pc = self.stack.pop()
                else:                                     # 0NNN ignored
                    pass

            case 0x1:                                     # 1NNN jump
                self.pc = nnn

            case 0x2:                                     # 2NNN call
                if len(self.stack) >= config.STACK_SIZE:
                    raise Chip8Error(f"Stack overflow at {self.pc - 2:#05x}")
                self.stack.append(self.pc)
                self.pc = nnn

            case 0x3:                                     # 3XNN skip if VX == NN
                if V[x] == nn:
                    self.pc += 2

            case 0x4:                                     # 4XNN skip if VX != NN
                if V[x] != nn:
                    self.pc += 2

            case 0x5:                                     # 5XY0 skip if VX == VY
                if n != 0:
                    self._unknown(opcode)
                if V[x] == V[y]:
                    self.pc += 2

            case 0x6:                                     # 6XNN VX = NN
                V[x] = nn

            case 0x7:                                     # 7XNN VX += NN (no carry)
                V[x] = (V[x] + nn) & 0xFF

            case 0x8:
                self._alu(opcode, x, y, n)

            case 0x9:                                     # 9XY0 skip if VX != VY
                if n != 0:
                    self._unknown(opcode)
                if V[x] != V[y]:
                    self.pc += 2

            case 0xA:                                     # ANNN I = NNN
                self.I = nnn

            case 0xB:                                     # BNNN jump NNN + V0
                self.pc = (nnn + V[0]) & 0xFFF

            case 0xC:                                     # CXNN VX = rand & NN
                V[x] = self.rng.randrange(256) & nn

            case 0xD:                                     # DXYN draw sprite
                self._draw(V[x], V[y], n)

            case 0xE:
                pressed = self.keys[V[x] & 0xF]
                if nn == 0x9E:                            # EX9E skip if pressed
                    if pressed:
                        self.pc += 2
                elif nn == 0xA1:                          # EXA1 skip if not pressed
                    if not pressed:
                        self.pc += 2
                else:
                    self._unknown(opcode)

            case 0xF:
                self._misc(opcode, x, nn)

    # 8XYN: arithmetic and logic ----------------------------------------
    def _alu(self, opcode, x, y, n):
        V = self.V
        vx, vy = V[x], V[y]
        match n:
            case 0x0:                                     # VX = VY
                V[x] = vy
            case 0x1:                                     # VX |= VY
                V[x] = vx | vy
                if self.quirks.vf_reset:
                    V[0xF] = 0
            case 0x2:                                     # VX &= VY
                V[x] = vx & vy
                if self.quirks.vf_reset:
                    V[0xF] = 0
            case 0x3:                                     # VX ^= VY
                V[x] = vx ^ vy
                if self.quirks.vf_reset:
                    V[0xF] = 0
            case 0x4:                                     # VX += VY, VF = carry
                total = vx + vy
                V[x] = total & 0xFF
                V[0xF] = 1 if total > 0xFF else 0
            case 0x5:                                     # VX -= VY, VF = no borrow
                V[x] = (vx - vy) & 0xFF
                V[0xF] = 1 if vx >= vy else 0
            case 0x6:                                     # VX = VY >> 1, VF = bit out
                src = vy if self.quirks.shift_uses_vy else vx
                V[x] = src >> 1
                V[0xF] = src & 1
            case 0x7:                                     # VX = VY - VX, VF = no borrow
                V[x] = (vy - vx) & 0xFF
                V[0xF] = 1 if vy >= vx else 0
            case 0xE:                                     # VX = VY << 1, VF = bit out
                src = vy if self.quirks.shift_uses_vy else vx
                V[x] = (src << 1) & 0xFF
                V[0xF] = (src >> 7) & 1
            case _:
                self._unknown(opcode)
        # Note: VF is written LAST, so "8XF4" etc. end with the flag in VF.

    # FXNN: timers, keys, memory ----------------------------------------
    def _misc(self, opcode, x, nn):
        V = self.V
        match nn:
            case 0x07:                                    # FX07 VX = delay timer
                V[x] = self.delay_timer
            case 0x0A:                                    # FX0A wait for key
                if self.released_key is None:
                    self.waiting_for_key = True
                    self.pc -= 2                          # repeat this instruction
                else:
                    V[x] = self.released_key
                    self.released_key = None
                    self.waiting_for_key = False
            case 0x15:                                    # FX15 delay timer = VX
                self.delay_timer = V[x]
            case 0x18:                                    # FX18 sound timer = VX
                self.sound_timer = V[x]
            case 0x1E:                                    # FX1E I += VX
                self.I = (self.I + V[x]) & 0xFFFF
            case 0x29:                                    # FX29 I = font char VX
                self.I = config.FONT_ADDR + (V[x] & 0xF) * 5
            case 0x33:                                    # FX33 BCD of VX
                value = V[x]
                self._write(self.I, value // 100)
                self._write(self.I + 1, (value // 10) % 10)
                self._write(self.I + 2, value % 10)
            case 0x55:                                    # FX55 store V0..VX
                for i in range(x + 1):
                    self._write(self.I + i, V[i])
                if self.quirks.load_store_inc_i:
                    self.I = (self.I + x + 1) & 0xFFFF
            case 0x65:                                    # FX65 load V0..VX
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

    # DXYN: draw ----------------------------------------------------------
    def _draw(self, vx, vy, rows):
        # The start position wraps around, but the sprite itself is clipped.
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
            for bit in range(8):
                if not (sprite_byte & (0x80 >> bit)):
                    continue
                x = x0 + bit
                if x >= W:
                    if self.quirks.clip_sprites:
                        break
                    x %= W
                idx = y * W + x
                if self.display[idx]:
                    self.V[0xF] = 1                       # a pixel was erased
                self.display[idx] ^= 1                    # XOR onto the screen
        self.draw_flag = True

    def _unknown(self, opcode):
        raise Chip8Error(f"Unknown opcode {opcode:04X} at {self.pc - 2:#05x}")
