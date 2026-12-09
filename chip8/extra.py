"""VARIANT: the extra instruction from our team's variant sheet.

How it works: before the normal decoder runs, the CPU asks `matches(opcode)`.
If it returns True, the CPU calls `execute(cpu, opcode)` instead of the
normal instruction. Only edit this file when the sheet is filled in.

TODO: replace the EXAMPLE below with the real instruction from the sheet,
then update roms/extra_test.ch8 (tools/make_extra_test.py).
"""

ENABLED = True

# EXAMPLE (placeholder, not from the sheet):
#   5XY1  ->  VX = VX * VY (low 8 bits), VF = high 8 bits of the product
# 5XY1 is unused in standard CHIP-8 (only 5XY0 exists), so it does not clash.
MNEMONIC = "5XY1  VX = VX * VY, VF = high byte"


def matches(opcode):
    return ENABLED and (opcode & 0xF00F) == 0x5001


def execute(cpu, opcode):
    x = (opcode >> 8) & 0xF
    y = (opcode >> 4) & 0xF
    product = cpu.V[x] * cpu.V[y]
    cpu.V[x] = product & 0xFF
    cpu.V[0xF] = (product >> 8) & 0xFF


# ---- Used by the week 3 analysis (analysis/isa.py) -----------------------
GROUP = "alu"          # "alu", "data" or "control"
CYCLES = 1             # cost in cycles


def matches_name(name):
    return ENABLED and name == MNEMONIC.split()[0]


def reads(opcode):
    """V registers this instruction reads."""
    return {(opcode >> 8) & 0xF, (opcode >> 4) & 0xF}
