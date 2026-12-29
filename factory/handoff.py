"""Replay the four-project experiment on synthetic data. No model downloads."""
from __future__ import annotations

import argparse
from fractions import Fraction
import json
from math import prod
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from .projects import Failure, HERE, check_revision, command, read_lock

PROJECTS = ("lean-mxfp4-convert", "lean-dlpack", "lean-quant-audit", "lean-moe-routing")
ROW = 3  # Second live up row (interleaved row 3, padded row 65).


def require(ok: bool, message: str):
    if not ok:
        raise Failure(message)


def run(cwd: Path, *args, data=None, code=0):
    """Treat error classification and machine-readable output as part of the test."""
    proc = subprocess.run(args, cwd=cwd, input=None if data is None else json.dumps(data) + "\n",
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    msg = f"{cwd.name}: {args}\nexit {proc.returncode}\n{proc.stderr[-1200:]}\n{proc.stdout[-1200:]}"
    require(proc.returncode == code, msg)
    try:
        return json.loads(proc.stdout)
    except ValueError:
        raise Failure(msg) from None


def field(path, key):
    """Read just the known generated fixture. The converter validates the full container."""
    data = path.read_bytes()
    start = 8 + int.from_bytes(data[:8], "little")
    item = json.loads(data[8:start])[key]
    lo, hi = item["data_offsets"]
    return start + lo, item["shape"], data[start+lo:start+hi]


def certificate(project, binary, record, data):
    """Keep both the JSON request and the theorem generated from it."""
    record.write_text(json.dumps(data, indent=2) + "\n")
    proof = record.with_suffix(".lean")
    proof.write_text(command(project, ".lake/build/bin/" + binary, "--emit-lean", str(record)))


def offsets(dlpack, shape, indices, work):
    """Ask the DLPack checker for actual byte offsets relative to a field."""
    strides = [prod(shape[i+1:]) for i in range(len(shape))]
    request = {
        "mode": "inspect", "allocation_bytes": prod(shape),
        "tensor": {"shape": shape, "strides": strides, "byte_offset": 0, "data_offset": 0,
                   "dtype": {"code": 1, "bits": 8, "lanes": 1}}, "indices": indices}
    r = run(dlpack, ".lake/build/bin/dlpack-check", data=request)
    require(r["valid"] and r["span"] == [0, prod(shape)], "unexpected U8 tensor span")
    require(len(r["addresses"]) == len(indices), "incomplete DLPack result")
    certificate(dlpack, "dlpack-check", work / "Addresses.json", request)
    return r["addresses"]


def row_value(payload, scales, bias):
    """Compute the source affine probe exactly in units of 2^-5 for this fixture."""
    # E2M1 values in half units, low nibble first. Convert the BF16 addend
    # independently with its sign, biased exponent and fraction.
    halves = [0, 1, 2, 3, 4, 6, 8, 12]
    word = int.from_bytes(bias, "little")
    exp = (word >> 7) & 255
    require(exp < 255 and len(bias) == 2, "invalid fixture bias")
    coeff = (word & 127) + (128 if exp else 0)
    total = (-1 if word >> 15 else 1) * coeff * Fraction(2) ** (max(exp, 1) - 134)
    require(len(payload) == len(scales) * 16, "incorrect number of packed weights")
    for k in range(len(scales) * 32):
        nibble = (payload[k // 2] >> (4 * (k % 2))) & 15
        scale = scales[k // 32]
        require(scale < 255, "non-finite scale")
        weight = (-1 if nibble & 8 else 1) * halves[nibble & 7] * Fraction(2) ** (scale - 128)
        total += (k % 251 - 125) * weight
    require((total * 32).denominator == 1, "fixture precision changed")
    return int(total * 32)


def conversion(mx, dlpack, work):
    script = [sys.executable, "scripts/mx.py"]
    demo = work / "mx"
    checked = run(mx, *script, "demo", "--out", demo)
    require(checked["ok"] and checked["live_coefficients"] == 2880, "unexpected expert fixture")
    source, target = demo / "source.safetensors", demo / "target.safetensors"
    start, dims, dst = field(target, "w13_scales")
    _, _, src = field(source, "block.0.mlp.mlp1_weight.scales")
    require(dims == [3,1,2,32,4,4], "unexpected scale tiles")
    # Query all 90 live scales across three experts, gate and up halves and two tiles.
    coords = []
    for expert in range(3):
        for i in range(6):
            r = i // 2 + (i % 2) * 64
            for g in range(5):
                coords.append([expert, 0, g // 4, r % 32, r // 32, g % 4])
    locations = offsets(dlpack, dims, coords, work)
    require(len(set(locations)) == 90, "two live scales share a slot")
    require(bytes(dst[p] for p in locations) == src, "scale retrieval changed a byte")
    # Repeated scale values can hide a bad address. Check the physical slots too.
    for i, offset in enumerate(locations):
        e, rem = divmod(i, 30)
        row, g = divmod(rem, 5)
        r = row // 2 + (row % 2) * 64
        want = 1024 * e + 512 * (g // 4) + 16 * (r % 32) + 4 * (r // 32) + g % 4
        require(offset == want, f"wrong address for scale {i}")

    _, _, blocks = field(target, "w13_blocks")
    _, _, bias = field(target, "w13_bias")
    responses = []
    for e in range(3):
        row = 128 * e + 65
        ticks = row_value(blocks[128*row:128*row+80],
                          [dst[p] for p in locations[(6*e+ROW)*5:(6*e+ROW+1)*5]],
                          bias[2*row:2*row+2])
        probe = run(mx, *script, "probe", source, target, "--expert", str(e), "--row", str(ROW))
        require(probe["ok"] and probe["target_row"] == 65 and
                int(probe["source_ticks"]) == int(probe["target_ticks"]) == ticks * 2**128,
                f"affine result disagrees for expert {e}")
        responses.append(ticks)
    require(len(set(responses)) == 3, "fixture cannot distinguish experts")

    # Corrupt a live up-row scale, leaving the file structure and shapes intact.
    bad = work / "wrong-scale.safetensors"
    buf = bytearray(target.read_bytes())
    pos = locations[ROW * 5]
    buf[start + pos] ^= 1
    bad.write_bytes(buf)
    witness = work / "Mismatch.lean"
    rejected = run(mx, *script, "check", source, bad, "--certificate", witness, code=1)
    require(rejected["ok"] is False and rejected["field"] == "w13_scales"
            and rejected["byte"] == pos and rejected["source_byte"] == ROW * 5
            and rejected["expected"] == dst[pos] and rejected["actual"] == dst[pos] ^ 1
            and witness.is_file(), "wrong scale counterexample")
    return {"responses_x32": responses, "live_scale_slots": len(locations),
            "rejected_scale_offset": pos, "coefficients": checked["live_coefficients"]}


def router(deploy, work):
    source = HERE / "examples/router.json"
    inputs = HERE / "examples/inputs.json"
    target = work / "repaired.json"
    audit = run(deploy, "./lean-audit", "check", source, code=1)
    require(audit["mass"] == 126 and audit["safe"] is False, "missed unsafe pair")
    run(deploy, "./lean-audit", "repair", source, target)
    proof = run(deploy, "./lean-audit", "verify", source, target, "--certificate", work / "Split.lean")
    require(proof["ok"] and proof["replayed"] and proof["mass"] == 126, "split proof failed")
    actual = json.loads(target.read_text())
    expected = {"version": 1, "sites": [{"name": "router", "input": "x", "zero": 0,
                "weights": [[64,64,0],[64,64,0],[0,1,0],[0,0,1]],
                "gather": [0,1], "residual": [[63,0,0],[63,0,0]]}]}
    require(actual == expected, "split diverges from the one in Bridge.lean")

    rows = json.loads(inputs.read_text())["x"]
    def execute(path, *flags):
        return run(deploy, "./lean-audit", "run", path, inputs, *flags)["outputs"]["router"]
    baseline, narrow, repaired = execute(source, "--wide"), execute(source), execute(target)
    require(baseline == repaired, "repaired logits differ")
    require(len(baseline) == len(narrow) == len(rows), "missing rows")
    for (a, b, c, d), ref, bad in zip(rows, baseline, narrow):
        require(ref == [127*(a+b), 64*(a+b)+c, d], "wide formula disagrees")
        require(bad == [min(32767, ref[0]), *ref[1:]], "pair formula disagrees")
    return rows, baseline, narrow, repaired


def route(moe, scores, responses):
    batch = len(scores)
    request = {"scores": scores, "k": 1, "capacity": batch, "gates": [[1]*3]*batch,
               "responses": [responses]*batch}
    reply = run(moe, ".lake/build/bin/moe", data=request)
    chosen = [row.index(max(row)) for row in scores]
    require(reply["valid"] and reply["selected"] == [[i] for i in chosen], "ranking disagreement")
    require(reply["combined"] == [responses[i] for i in chosen], "response mismatch")
    return request, reply


def reconcile(root, work):
    """Typecheck all certificates together, then compare all six physical fields."""
    log = command(HERE, "./scripts/bridge.sh", str(root), str(work))
    matches = re.findall(r"^LEANFACTORY_AUDIT 9 (\d+)$", log, re.M)
    require(len(matches) == 1, "incomplete joint axiom audit")
    files = {}
    for side, keys in [
        ("source", ("block.0.mlp.mlp1_weight.blocks", "block.0.mlp.mlp1_weight.scales",
                    "block.0.mlp.mlp1_bias")),
        ("target", ("w13_blocks", "w13_scales", "w13_bias")),
    ]:
        path = work / "mx" / (side + ".safetensors")
        for suffix, key in zip(("blocks", "scales", "bias"), keys, strict=True):
            name = side + "." + suffix
            actual = field(path, key)[2]
            expected = (work / "fields" / name).read_bytes()
            require(expected == actual, f"{name}: bytes differ from the typed Lean example")
            files[name] = len(actual)
    return dict(field_bytes=files, theorem_declarations=int(matches[0]))


def replay(root: Path, work: Path):
    mx, dl, deploy, moe = (root / name for name in PROJECTS)
    converted = conversion(mx, dl, work)
    rows, baseline, narrow, repaired = router(deploy, work)
    values = converted["responses_x32"]
    _, ref = route(moe, baseline, values)
    _, raw = route(moe, narrow, values)
    request, fixed = route(moe, repaired, values)
    require(ref == fixed, "post-repair dispatch mismatch")
    changes = [i for i, (a, b) in enumerate(zip(ref["combined"], raw["combined"])) if a != b]
    require(changes == [1, 2], "unexpected set of changed tokens")

    check = dict(request, mode="check", packed=fixed["packed"], observed=fixed["observed"],
                 combined=fixed["combined"])
    checked = run(moe, ".lake/build/bin/moe", data=check)
    require(checked["valid"], "valid dispatch rejected")
    stale = dict(request, mode="check", packed=raw["packed"])
    require(not run(moe, ".lake/build/bin/moe", data=stale, code=1)["valid"], "stale dispatch passed")
    certificate(moe, "moe", work / "Dispatch.json", check)

    # A valid dispatch witnesses only the responses it used. Reproduce
    # Replay.unobserved, changing one cell outside the selected routes.
    other = dict(check, responses=[row.copy() for row in check["responses"]])
    other["responses"][0][2] += 1
    isolated = run(moe, ".lake/build/bin/moe", data=other)
    require(isolated["valid"] and isolated["combined"] == ref["combined"]
            and isolated["observed"] == ref["observed"], "unused response became observable")
    require(other["responses"][0] != values, "alteration failed to change the checkpoint table")
    (work / "Unobserved.json").write_text(json.dumps(other, indent=2) + "\n")

    records = [dict(input=x, wide=w, paired=p, fixed=f, reference_expert=a[0],
                    paired_expert=b[0], outputs_x32=[u,v,t])
               for x,w,p,f,a,b,u,v,t in zip(rows, baseline, narrow, repaired,
                   ref["selected"], raw["selected"], ref["combined"], raw["combined"],
                   fixed["combined"], strict=True)]
    return dict(experts=converted, changed=changes, rows=records, stale_dispatch_rejected=True,
                unobserved=dict(token=0, expert=2, delta=1, dispatch_valid=True, table_matches=False),
                joint=reconcile(root, work),
                replayed=["Handoff", "Bridge", "Batch", "Checkpoint", "Addresses", "Mismatch",
                          "Split", "Dispatch", "Replay"])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=HERE.parent, help="parent of the four checkouts")
    cli.add_argument("--out", type=Path, help="save proofs, generated fixtures and report in a new folder")
    opts = cli.parse_args()
    root = opts.root.resolve()
    pins = {p.name:p for p in read_lock()}
    for name in PROJECTS:
        check_revision(root / name, pins[name])
        command(root / name, "lake", "build")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        if opts.out:
            work = opts.out.resolve()
            work.mkdir(parents=True, exist_ok=False)
        result = replay(root, work)
        for name in PROJECTS:
            check_revision(root / name, pins[name])
        result["revisions"] = {name:pins[name].revision for name in PROJECTS}
        report = json.dumps(result, indent=2, sort_keys=True)
        (work / "report.json").write_text(report + "\n")
        print(report)


if __name__ == "__main__":
    try:
        main()
    except (Failure, OSError, KeyError, ValueError) as exc:
        sys.exit(f"error: {exc}")
