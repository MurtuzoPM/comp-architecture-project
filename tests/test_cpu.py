"""Final CPU checks. Run with: python -m unittest -v"""

import hashlib
import os
import tempfile
import unittest

from chip8 import Chip8, Chip8Error, config

ROOT = os.path.join(os.path.dirname(__file__), "..")


def load_program(*words):
    machine = Chip8(seed=1)
    image = b"".join(word.to_bytes(2, "big") for word in words)
    machine.load_rom(image)
    return machine


def play(relative_path, frames, ipf=11, poke=None):
    machine = Chip8(seed=0)
    machine.load_rom_file(os.path.join(ROOT, relative_path))
    if poke:
        for address, value in poke.items():
            machine.memory[address] = value
    for _ in range(frames):
        machine.run_frame(ipf)
        machine.tick_timers()
    return machine


def advance(machine, steps):
    for _ in range(steps):
        machine.step()


class TestArithmetic(unittest.TestCase):
    def test_load_advances_the_program_counter(self):
        machine = load_program(0x6A42)
        self.assertEqual(machine.step(), 0x6A42)
        self.assertEqual(machine.V[0xA], 0x42)
        self.assertEqual(machine.pc, 0x202)

    def test_add_immediate_wraps_without_touching_vf(self):
        machine = load_program(0x60FF, 0x7002)
        advance(machine, 2)
        self.assertEqual(machine.V[0], 0x01)
        self.assertEqual(machine.V[0xF], 0)

    def test_register_add_sets_the_carry_flag(self):
        machine = load_program(0x60F0, 0x6120, 0x8014)
        advance(machine, 3)
        self.assertEqual(machine.V[0], 0x10)
        self.assertEqual(machine.V[0xF], 1)

    def test_subtract_sets_vf_only_when_there_is_no_borrow(self):
        machine = load_program(0x6005, 0x6106, 0x8015)
        advance(machine, 3)
        self.assertEqual(machine.V[0], 0xFF)
        self.assertEqual(machine.V[0xF], 0)

    def test_shift_reads_vy_and_keeps_the_shifted_out_bit(self):
        machine = load_program(0x6103, 0x8016)
        advance(machine, 2)
        self.assertEqual(machine.V[0], 0x01)
        self.assertEqual(machine.V[0xF], 1)

    def test_or_clears_vf_after_a_previous_carry(self):
        machine = load_program(0x60F0, 0x6110, 0x8014, 0x8011)
        advance(machine, 4)
        self.assertEqual(machine.V[0], 0x10)
        self.assertEqual(machine.V[0xF], 0)


class TestExtraInstruction(unittest.TestCase):
    """Team F variant: 8XYD sets VX = |VX - VY|."""

    def difference(self, vx, vy):
        machine = load_program(0x6000 | vx, 0x6100 | vy, 0x801D)
        advance(machine, 3)
        return machine.V[0]

    def test_vx_larger_than_vy(self):
        self.assertEqual(self.difference(0x50, 0x20), 0x30)

    def test_vy_larger_than_vx_stays_positive(self):
        self.assertEqual(self.difference(0x20, 0x50), 0x30)

    def test_equal_values_give_zero(self):
        self.assertEqual(self.difference(0x77, 0x77), 0x00)

    def test_largest_gap_does_not_wrap(self):
        self.assertEqual(self.difference(0x01, 0xFF), 0xFE)
        self.assertEqual(self.difference(0xFF, 0x00), 0xFF)

    def test_vf_is_left_unchanged(self):
        machine = load_program(0x6F07, 0x6020, 0x6150, 0x801D)
        advance(machine, 4)
        self.assertEqual(machine.V[0xF], 0x07)

    def test_extra_test_rom_runs_to_its_final_loop(self):
        machine = play("roms/extra_test.ch8", 60)
        self.assertEqual(machine.pc, 0x25C)


class TestControlFlow(unittest.TestCase):
    def test_call_and_return_restore_the_caller(self):
        machine = load_program(0x2204, 0x0000, 0x00EE)
        machine.step()
        self.assertEqual(machine.pc, 0x204)
        machine.step()
        self.assertEqual(machine.pc, 0x202)

    def test_jump_and_index_register(self):
        machine = load_program(0xA123, 0x1300)
        machine.step()
        self.assertEqual(machine.I, 0x123)
        machine.step()
        self.assertEqual(machine.pc, 0x300)

    def test_equal_and_not_equal_skips(self):
        machine = load_program(0x6007, 0x3007, 0x6000, 0x4001)
        advance(machine, 2)
        self.assertEqual(machine.pc, 0x206)
        self.assertEqual(machine.V[0], 0x07)
        machine.step()
        self.assertEqual(machine.pc, 0x20A)

    def test_unknown_opcode_is_rejected(self):
        machine = load_program(0xE0FF)
        with self.assertRaises(Chip8Error):
            machine.step()

    def test_skip_if_key_is_pressed(self):
        up = load_program(0xE09E)
        up.step()
        self.assertEqual(up.pc, 0x202)
        held = load_program(0xE09E)
        held.set_key(0, True)
        held.step()
        self.assertEqual(held.pc, 0x204)

    def test_skip_if_key_is_not_pressed(self):
        up = load_program(0xE0A1)
        up.step()
        self.assertEqual(up.pc, 0x204)
        held = load_program(0xE0A1)
        held.set_key(0, True)
        held.step()
        self.assertEqual(held.pc, 0x202)


class TestMemoryAndTimers(unittest.TestCase):
    def test_bcd_stores_three_digits(self):
        machine = load_program(0x60FE, 0xA300, 0xF033)
        advance(machine, 3)
        self.assertEqual(list(machine.memory[0x300:0x303]), [2, 5, 4])

    def test_delay_timer_steps_once_per_frame(self):
        machine = load_program(0x6005, 0xF015, 0xF007)
        advance(machine, 2)
        self.assertEqual(machine.delay_timer, 5)
        machine.tick_timers()
        machine.step()
        self.assertEqual(machine.V[0], 4)
        self.assertEqual(machine.delay_timer, 4)

    def test_key_wait_finishes_on_release(self):
        machine = load_program(0xF30A)
        machine.step()
        self.assertEqual(machine.pc, 0x200)
        machine.set_key(7, True)
        machine.step()
        self.assertEqual(machine.pc, 0x200)
        machine.set_key(7, False)
        machine.step()
        self.assertEqual(machine.pc, 0x202)
        self.assertEqual(machine.V[3], 7)

    def test_poke_stays_inside_memory(self):
        from text_mode import poke_memory
        machine = Chip8()
        with self.assertRaises(Chip8Error):
            poke_memory(machine, "0x1000=1")
        poke_memory(machine, "0x1FF=3")
        self.assertEqual(machine.memory[0x1FF], 3)


class TestDisplay(unittest.TestCase):
    def test_second_draw_erases_the_sprite(self):
        machine = load_program(0xA050, 0xD015, 0xD015)
        advance(machine, 2)
        self.assertEqual(machine.pixel(0, 0), 1)
        self.assertEqual(machine.V[0xF], 0)
        machine.step()
        self.assertEqual(machine.pixel(0, 0), 0)
        self.assertEqual(machine.V[0xF], 1)

    def test_sprite_is_clipped_at_the_right_edge(self):
        machine = load_program(0x603E, 0xA050, 0xD015)
        advance(machine, 3)
        self.assertEqual(machine.pixel(63, 0), 1)
        self.assertEqual(machine.pixel(0, 0), 0)


class TestRomLoading(unittest.TestCase):
    def test_program_larger_than_the_rom_area_is_refused(self):
        machine = Chip8()
        with self.assertRaises(Chip8Error):
            machine.load_rom(bytes(config.MAX_ROM_SIZE + 1))
        self.assertEqual(machine.rom, b"")

    def test_oversized_file_names_its_real_length(self):
        machine = Chip8()
        payload = bytes(config.MAX_ROM_SIZE + 50)
        handle = tempfile.NamedTemporaryFile(delete=False)
        try:
            handle.write(payload)
            handle.close()
            with self.assertRaises(Chip8Error) as caught:
                machine.load_rom_file(handle.name)
            self.assertIn(str(len(payload)), str(caught.exception))
            self.assertEqual(machine.rom, b"")
        finally:
            os.remove(handle.name)


class TestKnownRoms(unittest.TestCase):
    def test_ibm_logo_reaches_its_final_loop(self):
        machine = play("roms/tests/2-ibm-logo.ch8", 30)
        self.assertEqual(machine.pc, 0x228)
        self.assertGreater(machine.lit_pixels(), 200)

    def test_chip8_quirks_rom_keeps_a_passing_screen(self):
        machine = play("roms/tests/5-quirks.ch8", 900, poke={0x1FF: 1})
        self.assertEqual(machine.pc, 0x780)
        self.assertEqual(machine.lit_pixels(), 492)
        digest = hashlib.sha256(bytes(machine.display)).hexdigest()
        self.assertEqual(
            digest,
            "f8ab85a05e8e56bbf24a5f15e3f5d1597ca11e9f7e9219af5aeeba9d5a3e37a3",
        )

    def test_corax_and_flags_match_a_passing_screen(self):
        expected = {
            ("roms/tests/3-corax+.ch8", 200): 563,
            ("roms/tests/4-flags.ch8", 400): 495,
        }
        for (rom, frames), pixels in expected.items():
            with self.subTest(rom=rom):
                machine = play(rom, frames)
                self.assertEqual(machine.lit_pixels(), pixels)


if __name__ == "__main__":
    unittest.main()
