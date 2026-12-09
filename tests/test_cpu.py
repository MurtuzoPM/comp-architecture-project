"""Unit tests for the CPU.  Run:  python -m unittest -v"""

import os
import unittest

from chip8 import Chip8, Chip8Error

ROOT = os.path.join(os.path.dirname(__file__), "..")


def cpu_with(*opcodes):
    cpu = Chip8(seed=1)
    cpu.load_rom(b"".join(op.to_bytes(2, "big") for op in opcodes))
    return cpu


def run_rom(path, frames, ipf=11, poke=None):
    cpu = Chip8(seed=0)
    cpu.load_rom_file(os.path.join(ROOT, path))
    if poke:
        for addr, val in poke.items():
            cpu.memory[addr] = val
    for _ in range(frames):
        cpu.run_frame(ipf)
        cpu.tick_timers()
    return cpu


class TestInstructions(unittest.TestCase):
    def test_fetch_and_pc(self):
        cpu = cpu_with(0x6A42)
        self.assertEqual(cpu.step(), 0x6A42)
        self.assertEqual(cpu.V[0xA], 0x42)
        self.assertEqual(cpu.pc, 0x202)

    def test_add_no_carry_wraps(self):
        cpu = cpu_with(0x60FF, 0x7002)
        cpu.step(); cpu.step()
        self.assertEqual(cpu.V[0], 0x01)
        self.assertEqual(cpu.V[0xF], 0)

    def test_8xy4_carry(self):
        cpu = cpu_with(0x60F0, 0x6120, 0x8014)
        for _ in range(3):
            cpu.step()
        self.assertEqual(cpu.V[0], 0x10)
        self.assertEqual(cpu.V[0xF], 1)

    def test_8xy5_borrow(self):
        cpu = cpu_with(0x6005, 0x6106, 0x8015)
        for _ in range(3):
            cpu.step()
        self.assertEqual(cpu.V[0], 0xFF)
        self.assertEqual(cpu.V[0xF], 0)     # borrow -> VF = 0

    def test_shift_uses_vy(self):
        cpu = cpu_with(0x6103, 0x8016)
        cpu.step(); cpu.step()
        self.assertEqual(cpu.V[0], 0x01)
        self.assertEqual(cpu.V[0xF], 1)

    def test_call_and_return(self):
        cpu = cpu_with(0x2204, 0x0000, 0x00EE)
        cpu.step()
        self.assertEqual(cpu.pc, 0x204)
        cpu.step()
        self.assertEqual(cpu.pc, 0x202)

    def test_bcd(self):
        cpu = cpu_with(0x60FE, 0xA300, 0xF033)
        for _ in range(3):
            cpu.step()
        self.assertEqual(list(cpu.memory[0x300:0x303]), [2, 5, 4])

    def test_draw_xor_and_collision(self):
        cpu = cpu_with(0xA050, 0xD015, 0xD015)   # font "0" drawn twice
        cpu.step(); cpu.step()
        self.assertEqual(cpu.pixel(0, 0), 1)
        self.assertEqual(cpu.V[0xF], 0)
        cpu.step()
        self.assertEqual(cpu.pixel(0, 0), 0)
        self.assertEqual(cpu.V[0xF], 1)

    def test_draw_clips_at_edge(self):
        cpu = cpu_with(0x603E, 0xA050, 0xD015)   # x = 62, sprite is 4 wide
        for _ in range(3):
            cpu.step()
        self.assertEqual(cpu.pixel(63, 0), 1)
        self.assertEqual(cpu.pixel(0, 0), 0)      # not wrapped

    def test_fx0a_waits_for_release(self):
        cpu = cpu_with(0xF30A)
        cpu.step()
        self.assertEqual(cpu.pc, 0x200)           # still waiting
        cpu.set_key(7, True)
        cpu.step()
        self.assertEqual(cpu.pc, 0x200)           # pressed, not released yet
        cpu.set_key(7, False)
        cpu.step()
        self.assertEqual(cpu.pc, 0x202)
        self.assertEqual(cpu.V[3], 7)

    def test_unknown_opcode(self):
        cpu = cpu_with(0xE0FF)
        with self.assertRaises(Chip8Error):
            cpu.step()


class TestSuiteRoms(unittest.TestCase):
    """Timendus test ROMs: compare the final screen with the expected result."""

    def test_ibm_logo(self):
        cpu = run_rom("roms/tests/2-ibm-logo.ch8", 30)
        self.assertEqual(cpu.pc, 0x228)           # reached the final loop
        self.assertGreater(cpu.screen_text().count("#"), 200)

    def test_corax_and_flags_have_no_errors(self):
        # The test ROMs draw a cross instead of a check mark on failure.
        # A check mark sprite at the top-left means success; we compare
        # the number of lit pixels with a known-good run.
        for rom, frames, expected in [("roms/tests/3-corax+.ch8", 200, 563),
                                      ("roms/tests/4-flags.ch8", 400, 495)]:
            with self.subTest(rom=rom):
                cpu = run_rom(rom, frames)
                self.assertEqual(cpu.screen_text().count("#"), expected)


if __name__ == "__main__":
    unittest.main()
