"""Names, groups, cycle costs, and register use for the week-3 measurements."""

ALU = "arithmetic/logic"
DATA = "data transfer"
CONTROL = "control"
GROUPS = [ALU, DATA, CONTROL]


_NNN_GROUPS = (0x1, 0x2, 0xA, 0xB)
_XNN_GROUPS = (0x3, 0x4, 0x6, 0x7, 0xC)


def mnemonic(op):
    """Map a raw opcode to the assignment pattern, e.g. 0x8124 -> '8XY4'."""
    high = op >> 12
    nibble = op & 0xF
    low = op & 0xFF
    if op == 0x00E0:
        return "00E0"
    if op == 0x00EE:
        return "00EE"
    if high == 0x0:
        return "0NNN"
    if high in _NNN_GROUPS:
        return f"{high:X}NNN"
    if high in _XNN_GROUPS:
        return f"{high:X}XNN"
    if high in (0x5, 0x9):
        return f"{high:X}XY0"
    if high == 0x8:
        return f"8XY{nibble:X}"
    if high == 0xD:
        return "DXYN"
    if high == 0xE:
        return f"EX{low:02X}"
    return f"FX{low:02X}"


GROUP_OF = {
    # arithmetic / logic: compute a new value
    "7XNN": ALU, "8XY1": ALU, "8XY2": ALU, "8XY3": ALU, "8XY4": ALU,
    "8XY5": ALU, "8XY6": ALU, "8XY7": ALU, "8XYE": ALU, "CXNN": ALU,
    "8XYD": ALU,                      # Team F extra: VX = |VX - VY|
    "FX1E": ALU,
    # data transfer: move a value (registers, timers, memory, screen)
    "00E0": DATA, "6XNN": DATA, "8XY0": DATA, "ANNN": DATA, "DXYN": DATA,
    "FX07": DATA, "FX15": DATA, "FX18": DATA, "FX29": DATA, "FX33": DATA,
    "FX55": DATA, "FX65": DATA,
    # control: change the flow of the program
    "0NNN": CONTROL, "00EE": CONTROL, "1NNN": CONTROL, "2NNN": CONTROL,
    "3XNN": CONTROL, "4XNN": CONTROL, "5XY0": CONTROL, "9XY0": CONTROL,
    "BNNN": CONTROL, "EX9E": CONTROL, "EXA1": CONTROL, "FX0A": CONTROL,
}

JUMPS = {"1NNN", "BNNN"}
SKIPS = {"3XNN", "4XNN", "5XY0", "9XY0", "EX9E", "EXA1"}
CALL_RETURN = {"2NNN", "00EE"}


def group(name):
    return GROUP_OF[name]


def cycles(name, op, draw_row_cost):
    """Cycle cost from the assignment table for one executed opcode."""
    x, n = (op >> 8) & 0xF, op & 0xF
    if name in JUMPS or name in SKIPS or name == "FX0A":
        return 2                      # FX0A spins in place, same cost as a jump
    if name in CALL_RETURN:
        return 3
    if name in ("FX55", "FX65"):
        return 1 + (x + 1)            # one cycle plus one per register
    if name == "FX33":
        return 1 + 3                  # three memory writes, every time
    if name == "DXYN":
        return 1 + draw_row_cost * n
    return 1


def reads(name, op):
    """V registers this opcode reads. Used to spot a load-use stall."""
    x, y = (op >> 8) & 0xF, (op >> 4) & 0xF
    if name in ("3XNN", "4XNN", "7XNN", "EX9E", "EXA1",
                "FX15", "FX18", "FX1E", "FX29", "FX33"):
        return {x}
    if name in ("5XY0", "9XY0", "8XY1", "8XY2", "8XY3", "8XY4",
                "8XY5", "8XY7", "8XYD", "DXYN"):
        return {x, y}
    if name in ("8XY0", "8XY6", "8XYE"):      # VIP shifts and copies read VY
        return {y}
    if name == "BNNN":
        return {0}
    if name == "FX55":
        return set(range(x + 1))
    return set()


def loads(name, op):
    """V registers filled from memory by this opcode."""
    if name == "FX65":
        return set(range(((op >> 8) & 0xF) + 1))
    return set()
