"""Build roms/extra_test.ch8: a small test program for our extra instruction.

The program is written directly in hex, one instruction per line.
Run:  python tools/make_extra_test.py
Then: python text_mode.py roms/extra_test.ch8 --frames 10

Current test (for the EXAMPLE instruction 5XY1 in chip8/extra.py):
    0x12 * 0x34 = 0x03A8  ->  V0 = A8, VF = 03
    The screen should show:  A8 3
TODO: change it when we get the real instruction from the variant sheet.
"""

import os

PROGRAM = [
    0x6012,  # 200: V0 = 0x12
    0x6134,  # 202: V1 = 0x34
    0x5011,  # 204: EXTRA: V0 = V0 * V1 (low byte), VF = high byte
    0x85F0,  # 206: V5 = VF                 save the high byte
    0x8200,  # 208: V2 = V0                 low byte
    0x8426,  # 20A: V4 = V2 >> 1
    0x8446,  # 20C: V4 = V4 >> 1
    0x8446,  # 20E: V4 = V4 >> 1
    0x8446,  # 210: V4 = V4 >> 1            V4 = high nibble of V0
    0x630F,  # 212: V3 = 0x0F
    0x8232,  # 214: V2 = V2 AND V3          V2 = low nibble of V0
    0x6A08,  # 216: VA = 8                  x
    0x6B0C,  # 218: VB = 12                 y
    0xF429,  # 21A: I = font(V4)
    0xDAB5,  # 21C: draw
    0x7A05,  # 21E: x += 5
    0xF229,  # 220: I = font(V2)
    0xDAB5,  # 222: draw
    0x7A0A,  # 224: x += 10
    0xF529,  # 226: I = font(V5)
    0xDAB5,  # 228: draw
    0x122A,  # 22A: jump to itself (stop)
]


def main():
    out = os.path.join(os.path.dirname(__file__), "..", "roms", "extra_test.ch8")
    data = b"".join(op.to_bytes(2, "big") for op in PROGRAM)
    with open(out, "wb") as f:
        f.write(data)
    print(f"wrote {os.path.normpath(out)} ({len(data)} bytes)")
    print(" ".join(f"{op:04X}" for op in PROGRAM))


if __name__ == "__main__":
    main()
