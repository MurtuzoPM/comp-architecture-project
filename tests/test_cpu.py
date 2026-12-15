"""CPU checks.  Run:  python -m unittest -v"""

import os
import tempfile
import unittest

from chip8 import Chip8, Chip8Error, config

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
        self.assertEqual(cpu.V[0xF], 0)     # borrow leaves VF clear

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
        cpu = cpu_with(0xA050, 0xD015, 0xD015)   # glyph "0", then the same sprite again
        cpu.step(); cpu.step()
        self.assertEqual(cpu.pixel(0, 0), 1)
        self.assertEqual(cpu.V[0xF], 0)
        cpu.step()
        self.assertEqual(cpu.pixel(0, 0), 0)
        self.assertEqual(cpu.V[0xF], 1)

    def test_draw_clips_at_edge(self):
        cpu = cpu_with(0x603E, 0xA050, 0xD015)   # x = 62, sprite is wider than the remaining columns
        for _ in range(3):
            cpu.step()
        self.assertEqual(cpu.pixel(63, 0), 1)
        self.assertEqual(cpu.pixel(0, 0), 0)      # the leftover columns are clipped, not wrapped

    def test_fx0a_waits_for_release(self):
        cpu = cpu_with(0xF30A)
        cpu.step()
        self.assertEqual(cpu.pc, 0x200)           # FX0A has not finished
        cpu.set_key(7, True)
        cpu.step()
        self.assertEqual(cpu.pc, 0x200)           # a press alone does not complete FX0A
        cpu.set_key(7, False)
        cpu.step()
        self.assertEqual(cpu.pc, 0x202)
        self.assertEqual(cpu.V[3], 7)

    def test_unknown_opcode(self):
        cpu = cpu_with(0xE0FF)
        with self.assertRaises(Chip8Error):
            cpu.step()

    def test_jump_and_index(self):
        cpu = cpu_with(0xA123, 0x1300)
        cpu.step()
        self.assertEqual(cpu.I, 0x123)
        cpu.step()
        self.assertEqual(cpu.pc, 0x300)

    def test_skip_when_equal_and_not_equal(self):
        cpu = cpu_with(0x6007, 0x3007, 0x6000, 0x4001)
        cpu.step()
        cpu.step()
        self.assertEqual(cpu.pc, 0x206)
        self.assertEqual(cpu.V[0], 0x07)
        cpu.step()
        self.assertEqual(cpu.pc, 0x20A)

    def test_or_clears_vf(self):
        cpu = cpu_with(0x60F0, 0x6110, 0x8014, 0x8011)
        for _ in range(4):
            cpu.step()
        self.assertEqual(cpu.V[0], 0x10)
        self.assertEqual(cpu.V[0xF], 0)

    def test_delay_timer_counts_down_once_per_tick(self):
        cpu = cpu_with(0x6005, 0xF015, 0xF007)
        cpu.step()
        cpu.step()
        self.assertEqual(cpu.delay_timer, 5)
        cpu.tick_timers()
        cpu.step()
        self.assertEqual(cpu.V[0], 4)
        self.assertEqual(cpu.delay_timer, 4)


class TestPoke(unittest.TestCase):
    def test_set_rejects_an_address_past_memory(self):
        from text_mode import poke_memory
        cpu = Chip8()
        with self.assertRaises(Chip8Error):
            poke_memory(cpu, "0x1000=1")
        poke_memory(cpu, "0x1FF=3")
        self.assertEqual(cpu.memory[0x1FF], 3)


class TestRomLimits(unittest.TestCase):
    def test_image_past_the_program_area_is_refused(self):
        cpu = Chip8()
        with self.assertRaises(Chip8Error):
            cpu.load_rom(b"\x00" * (config.MAX_ROM_SIZE + 1))
        self.assertEqual(cpu.rom, b"")

    def test_oversized_file_reports_its_real_length(self):
        cpu = Chip8()
        extra = 50
        blob = b"\x00" * (config.MAX_ROM_SIZE + extra)
        handle = tempfile.NamedTemporaryFile(delete=False)
        try:
            handle.write(blob)
            handle.close()
            with self.assertRaises(Chip8Error) as caught:
                cpu.load_rom_file(handle.name)
            self.assertIn(str(len(blob)), str(caught.exception))
            self.assertEqual(cpu.rom, b"")
        finally:
            os.remove(handle.name)


class TestSuiteRoms(unittest.TestCase):
    """Timendus ROMs: the finished screen should match a known-good run."""

    def test_ibm_logo(self):
        cpu = run_rom("roms/tests/2-ibm-logo.ch8", 30)
        self.assertEqual(cpu.pc, 0x228)           # sitting in the final loop
        self.assertGreater(cpu.lit_pixels(), 200)

    def test_corax_and_flags_have_no_errors(self):
        # A failed check draws a cross. A known pixel count means every mark passed.
        for rom, frames, expected in [("roms/tests/3-corax+.ch8", 200, 563),
                                      ("roms/tests/4-flags.ch8", 400, 495)]:
            with self.subTest(rom=rom):
                cpu = run_rom(rom, frames)
                self.assertEqual(cpu.lit_pixels(), expected)


if __name__ == "__main__":
    unittest.main()
