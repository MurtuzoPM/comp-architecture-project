"""Information about each instruction that the week 3 analysis needs:
its name, its group, its cost in cycles and which registers it reads/writes.
"""

from chip8 import extra

ALU = "arithmetic/logic"
DATA = "data transfer"
CONTROL = "control"
GROUPS = [ALU, DATA, CONTROL]


def mnemonic(op):
    """Opcode -> pattern name from the assignment table, e.g. 0x8124 -> '8XY4'."""
    if extra.matches(op):
        return extra.MNEMONIC.split()[0]
    first, n, nn = op >> 12, op & 0xF, op & 0xFF
    if op == 0x00E0:
        return "00E0"
    if op == 0x00EE:
        return "00EE"
    if first == 0x0:
        return "0NNN"
    if first in (0x1, 0x2, 0xA, 0xB):
        return f"{first:X}NNN"
    if first in (0x3, 0x4, 0x6, 0x7, 0xC):
        return f"{first:X}XNN"
    if first in (0x5, 0x9):
        return f"{first:X}XY0"
    if first == 0x8:
        return f"8XY{n:X}"
    if first == 0xD:
        return "DXYN"
    if first == 0xE:
        return f"EX{nn:02X}"
    return f"FX{nn:02X}"


GROUP_OF = {
    # arithmetic / logic: compute a new value
    "7XNN": ALU, "8XY1": ALU, "8XY2": ALU, "8XY3": ALU, "8XY4": ALU,
    "8XY5": ALU, "8XY6": ALU, "8XY7": ALU, "8XYE": ALU, "CXNN": ALU,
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
    if name not in GROUP_OF and extra.matches_name(name):
        return {"alu": ALU, "data": DATA, "control": CONTROL}[extra.GROUP]
    return GROUP_OF[name]


def cycles(name, op, draw_row_cost):
    """Cost of one instruction with the costs from the assignment."""
    x, n = (op >> 8) & 0xF, op & 0xF
    if name in JUMPS or name in SKIPS or name == "FX0A":
        return 2                      # FX0A loops back to itself like a jump
    if name in CALL_RETURN:
        return 3
    if name in ("FX55", "FX65"):
        return 1 + (x + 1)            # 1 cycle + 1 per byte
    if name == "FX33":
        return 1 + 3                  # always writes 3 bytes
    if name == "DXYN":
        return 1 + draw_row_cost * n
    if extra.matches_name(name):
        return extra.CYCLES
    return 1                          # arithmetic/logic and other transfers


def reads(name, op):
    """Set of V registers the instruction reads (for the load-use hazard)."""
    x, y = (op >> 8) & 0xF, (op >> 4) & 0xF
    if name in ("3XNN", "4XNN", "7XNN", "EX9E", "EXA1",
                "FX15", "FX18", "FX1E", "FX29", "FX33"):
        return {x}
    if name in ("5XY0", "9XY0", "8XY1", "8XY2", "8XY3", "8XY4",
                "8XY5", "8XY7", "DXYN"):
        return {x, y}
    if name in ("8XY0", "8XY6", "8XYE"):      # shifts read VY (our quirk)
        return {y}
    if name == "BNNN":
        return {0}
    if name == "FX55":
        return set(range(x + 1))
    if extra.matches_name(name):
        return extra.reads(op)
    return set()


def loads(name, op):
    """Set of V registers loaded FROM MEMORY by this instruction."""
    if name == "FX65":
        return set(range(((op >> 8) & 0xF) + 1))
    return set()
