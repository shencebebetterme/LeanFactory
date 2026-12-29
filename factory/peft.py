"""Replay a stored PEFT coefficient error that leaves the sampled output unchanged."""
from hashlib import sha256
from itertools import product
import re
from struct import pack, unpack

from .projects import HERE, Failure, equal_json, parse_json


FILE = "peft_merged.safetensors"
FIXTURE = HERE / "examples/PeftOneBit.lean"


def one_bit_source() -> str:
    """Embed only the trusted fixture in a namespace under the control module."""
    source = FIXTURE.read_text(encoding="utf-8")
    for line in ("import Lora.Peft\n", "import Lora.Check\n"):
        if source.count(line) != 1:
            raise Failure("unexpected PEFT counterexample imports")
        source = source.replace(line, "")
    return source.rstrip()

def toggle(raw: bytes, *, edited=False) -> tuple[bytes, int]:
    """The transposed Conv1D projection uses weight word 4 for (2, 0)."""
    start = 8 + int.from_bytes(raw[:8], "little")
    if len(raw) != start + 32:
        raise Failure("invalid PEFT tensor size")
    header = parse_json(raw[8:start], FILE)
    if not isinstance(header, dict) or not equal_json(
            header.get("proj.weight"), dict(dtype="F32", shape=[3, 2], data_offsets=[8, 32])):
        raise Failure("unexpected PEFT weight layout")
    offset = start + header["proj.weight"]["data_offsets"][0] + 4 * 4
    # The original is -5/2. Its low bit adds -2⁻²² in binary32.
    if raw[offset:offset+4] != bytes.fromhex("010020c0" if edited else "000020c0"):
        raise Failure("wrong PEFT coefficient")
    return raw[:offset] + bytes([raw[offset] ^ 1]) + raw[offset+1:], offset


def recorded_inputs(source: bytes) -> dict[str, bytes]:
    """Decode the six file comments of the pinned CLI."""
    prefix, separator, _ = source.partition(b"import Lora.Check\n")
    lines = prefix.splitlines()
    if not separator or not lines or lines[0] != b"import Lora.Peft":
        raise Failure("missing PEFT imports")
    i, files = 1, {}
    while i < len(lines):
        heading = re.fullmatch(rb"-- ([\w.]+) \(([1-9][0-9]*) bytes, hex\)", lines[i])
        if not heading:
            raise Failure("invalid PEFT file heading")
        name, size = heading[1].decode("ascii"), int(heading[2])
        i += 1
        end = i + (size + 63) // 64
        if name in files or end > len(lines):
            raise Failure("duplicate or incomplete PEFT file")
        chunks = lines[i:end]
        if any(not re.fullmatch(rb"-- (?:[a-f0-9]{2}){1,64}", line) for line in chunks):
            raise Failure("invalid PEFT hex bytes")
        raw = bytes.fromhex(b"".join(line[3:] for line in chunks).decode("ascii"))
        if size != len(raw):
            raise Failure("wrong PEFT file size")
        files[name] = raw
        i = end
    if len(files) != 6 or FILE not in files:
        raise Failure("incomplete PEFT input set")
    return files


def describe(original: dict[str, str]) -> dict:
    """Undo the single edit, then compare every file against the primary evidence."""
    source = FIXTURE.read_bytes()
    files = recorded_inputs(source)
    changed = files[FILE]
    files[FILE], offset = toggle(changed, edited=True)
    if original != {k: sha256(v).hexdigest() for k, v in files.items()}:
        raise Failure("PEFT counterexample differs from the six pinned inputs")
    return dict(path="examples/conv1d/" + FILE, byteOffset=offset, xor=1,
                originalSHA256=original[FILE], editedSHA256=sha256(changed).hexdigest(),
                proofSHA256=sha256(source).hexdigest(), normalExit=1, issue=0, verify=0,
                originalOnEdit=1, editOnOriginal=1, basis=["0", "0", "1"], split=["-11/2", "29/2"])


def replay(folder, scratch, originals, blobs, proof, invoke) -> dict:
    """Reissue the counterexample from a temporary copy using only the pinned CLI."""
    temporary = scratch / "peft"
    temporary.mkdir()
    files = {p.name: data for p, data in zip(originals, blobs, strict=True)}
    info = describe({k: sha256(v).hexdigest() for k, v in files.items()})
    files[FILE], _ = toggle(files[FILE])
    for name, data in files.items():
        (temporary / name).write_bytes(data)
    cli = ["python3", "scripts/verify_peft.py"]
    detail = {"actual": "-10485761/4194304", "expected": "-5/2", "in": 2, "out": 0,
              "kind": "weight", "ok": False, "witness_input": info["basis"]}

    def check(args, code, **expected):
        raw = invoke(folder, [*cli, *map(str, args)], code)
        if not equal_json(parse_json(raw, FILE), dict(valid=code == 0, **expected)):
            raise Failure(f"unexpected PEFT response for {args}")

    check([temporary], info["normalExit"], error="weight_mismatch", detail=detail)
    issued = invoke(folder, [*cli, "--counterexample", "--emit-lean", str(temporary)], info["issue"])
    if issued != FIXTURE.read_bytes() or recorded_inputs(issued) != files:
        raise Failure("PEFT counterexample did not reproduce the approved source")
    other = scratch / "OneBit.lean"
    other.write_bytes(issued)
    check(["--counterexample", "--certificate", other, temporary], info["verify"],
          theorem="capturedCounterexample", certificate_matched=True,
          detail=detail, split=info["split"], merged=info["split"])
    check(["--counterexample", "--certificate", proof, temporary], info["originalOnEdit"],
          error="certificate_mismatch")
    check(["--certificate", other, originals[0].parent], info["editOnOriginal"],
          error="certificate_mismatch")
    if (other.is_symlink() or other.read_bytes() != issued or
            {p.name for p in temporary.iterdir()} != set(files) or
            any(p.is_symlink() or p.read_bytes() != files[p.name] for p in temporary.iterdir())):
        raise Failure("PEFT verifier changed a file")
    return info


def reference() -> tuple[dict, bytes]:
    """Evaluate the fixed grid independently of PyTorch and the PEFT CLI.

    All inputs are integers of magnitude at most two. The coefficients here
    are exact multiples of 2⁻²², and every partial sum scaled by 2²² fits
    in 28 bits. Binary64 is exact on these operations. Round once to FP32.
    """
    files = recorded_inputs(FIXTURE.read_bytes())
    edited = files[FILE]
    clean, offset = toggle(edited, edited=True)
    points = list(product(range(-2, 3), repeat=3))
    sample = parse_json(files["input.json"], "PEFT sample")
    sx, bx = points.index(tuple(sample)), points.index((0, 0, 1))

    def projection(blob):
        b, c, p, q, r, s, u, v = unpack("<8f", blob[-32:])
        return [(x*p + y*r + z*u + b, x*q + y*s + z*v + c) for x, y, z in points]

    saved, changed = map(projection, [clean, edited])
    if any((a == b) != (point[2] == 0) for point, a, b in zip(points, saved, changed, strict=True)):
        raise Failure("unexpected exact PEFT error on the integer grid")
    left, right = [[pack("<ff", *r) for r in matrix] for matrix in (saved, changed)]
    rows = b"".join(pack("<fff", *point) for point in points) + b"".join(left + right)
    table = dict(byteOffset=offset, editedSHA256=sha256(edited).hexdigest(), grid=len(points),
                 sample=sample, sampleLE=right[sx].hex(), basis=[0, 0, 1],
                 beforeLE=left[bx].hex(), afterLE=right[bx].hex(),
                 different=sum(a != b for a, b in zip(left, right, strict=True)),
                 outputSHA256=sha256(rows).hexdigest())
    return table, rows


def compare_grid(raw: bytes) -> dict:
    table, rows = reference()
    live = parse_json(raw, "PEFT CPU grid")
    if not equal_json(live, dict(table, wordsLE=rows.hex())):
        raise Failure("PEFT CPU grid differs from the one-rounding comparison")
    del live["wordsLE"]
    return live
