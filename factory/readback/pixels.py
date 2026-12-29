"""Read the two straight-line 4×4 RGBA routines from checked rgba-tile-v1 records.

Only register dependencies, masks and the final source for each distinct
destination are modeled. The schema tag, SSA spelling, attributes, alignment,
module metadata and relative timing of stores are outside the trace.
"""

from copy import deepcopy
import re


def _program(lines: list[str], name: str) -> dict:
    starts = [i for i, line in enumerate(lines) if line.startswith("define ") and f"@{name}(" in line]
    start, = starts
    # This ABI passes four vectors followed by four output pointers.
    args = re.findall(r"%[0-9]+", lines[start])
    if len(set(args)) != 8 or len(args) != 8:
        raise ValueError("unexpected pixel ABI")
    registers = {arg: i for i, arg in enumerate(args[:4])}
    destinations = args[4:]
    writes = {}
    code = []
    for line in lines[start + 1:]:
        line = line.strip()
        if line == "ret void":
            return dict(code=code, outputs=[writes[d] for d in destinations])
        shuffle = re.fullmatch(
            r"(%[0-9]+) = shufflevector <16 x i8> (%[0-9]+), <16 x i8> (%[0-9]+), "
            r"<16 x i32> <(i32 [0-9]+(?:, i32 [0-9]+){15})>", line)
        if shuffle:
            target, left, right, lanes = shuffle.groups()
            if target in args or target in registers:
                raise ValueError("redefined pixel register")
            mask = [int(lane[4:]) for lane in lanes.split(", ")]
            code.append(dict(left=registers[left], right=registers[right], mask=mask))
            registers[target] = len(registers)
            continue
        store = re.fullmatch(r"store <16 x i8> (%[0-9]+), ptr (%[0-9]+), align [0-9]+", line)
        if store:
            source, dest = store.groups()
            if dest not in destinations or dest in writes:
                raise ValueError("invalid pixel destination")
            writes[dest] = registers[source]
            continue
        raise ValueError("unexpected instruction in pixel routine")
    raise ValueError("missing pixel return")


def project(doc: dict) -> dict:
    if doc["schema"] != "rgba-tile-v1":
        raise ValueError("unexpected pixels input format")

    images = {key: [list(bytes.fromhex(row)) for row in doc[key]]
              for key in ("input", "packed", "decoded", "restored")}
    routines = {name: _program(doc["llvm"], name) for name in ("pack", "unpack")}
    return dict(bottom_up=doc["bottom_up"], llvm=routines, **images)


def reconstruct(value: dict) -> dict:
    fields = deepcopy(value)
    fields["bottomUp"] = fields.pop("bottom_up")
    fields.update(fields.pop("llvm"))
    return fields
