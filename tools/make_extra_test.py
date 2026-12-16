"""Build roms/extra_test.ch8: the test program for our extra instruction.

Team F extra instruction (variant sheet):
    8XYD    VX = difference between VX and VY (always positive), i.e. |VX - VY|

The program runs 8XYD on four pairs and prints one line per pair, in hex:

    VX   VY   result          what it checks
    50   20   30              VX > VY
    20   50   30              VX < VY  (plain 8XY5 would give D0)
    77   77   00              equal values
    01   FF   FE              largest gap (8XY5 would give 02)

Run:  python tools/make_extra_test.py
Then: python text_mode.py roms/extra_test.ch8 --frames 10
  or: python main.py roms/extra_test.ch8
"""

import os

CASES = [(0x50, 0x20), (0x20, 0x50), (0x77, 0x77), (0x01, 0xFF)]


def program():
    """The program as a list of 16-bit words and labels (strings ending in ':')."""
    code = [
        0x00E0,             # clear the screen
        0x6B02,             # VB = 2          y of the first line
    ]
    for vx, vy in CASES:
        code += [
            0x6A04,             # VA = 4      x at the start of the line
            0x6000 | vx,        # V0 = VX value
            0x6100 | vy,        # V1 = VY value
            0x8400,             # V4 = V0      print VX
            ("CALL", "print"),
            0x8410,             # V4 = V1      print VY
            ("CALL", "print"),
            0x801D,             # 8XYD: V0 = |V0 - V1|   <-- the extra instruction
            0x8400,             # V4 = V0      print the result
            ("CALL", "print"),
            0x7B07,             # VB += 7      next line
        ]
    code += [
        "end:",
        ("JP", "end"),          # stop here (jump to itself)

        # print: draw V4 as two hex digits at (VA, VB), then move VA right
        "print:",
        0x8546,             # V5 = V4 >> 1
        0x8556,             # V5 = V5 >> 1
        0x8556,             # V5 = V5 >> 1
        0x8556,             # V5 = V5 >> 1     V5 = high digit
        0xF529,             # I = font(V5)
        0xDAB5,             # draw it
        0x7A05,             # VA += 5
        0x660F,             # V6 = 0x0F
        0x8540,             # V5 = V4
        0x8562,             # V5 = V5 AND V6   V5 = low digit
        0xF529,             # I = font(V5)
        0xDAB5,             # draw it
        0x7A0A,             # VA += 10         gap before the next number
        0x00EE,             # return
    ]
    return code


def assemble(code, origin=0x200):
    """Two passes: find the label addresses, then write the words."""
    labels, addr = {}, origin
    for item in code:
        if isinstance(item, str):
            labels[item.rstrip(":")] = addr
        else:
            addr += 2
    words = []
    for item in code:
        if isinstance(item, str):
            continue
        if isinstance(item, tuple):
            op, label = item
            item = {"CALL": 0x2000, "JP": 0x1000}[op] | labels[label]
        words.append(item)
    return words


def main():
    words = assemble(program())
    out = os.path.join(os.path.dirname(__file__), "..", "roms", "extra_test.ch8")
    with open(out, "wb") as f:
        f.write(b"".join(w.to_bytes(2, "big") for w in words))
    print(f"wrote {os.path.normpath(out)} ({2 * len(words)} bytes)")
    for i in range(0, len(words), 8):
        row = " ".join(f"{w:04X}" for w in words[i:i + 8])
        print(f"{0x200 + 2 * i:03X}: {row}")


if __name__ == "__main__":
    main()
