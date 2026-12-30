"""Run pinned public controls and a separate local checkpoint test through the fleet gate."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from .common import (FLEET_SCHEMA, HUB, NAME, PINS, PROMPTS, REPO, REVISION, checkpoint, encode,
                     fingerprint, need, parse, read, schedule, write)
from .run import HERE, fault, projection_digests, release_versions

PYTHON = [sys.executable, "-EBS", "-m"]
CAPTURE = [*PYTHON, "integrations.pretrained.run"]
VERIFY = [*PYTHON, "integrations.fleet.run"]
CASES = ("good", "misroute", "worker")


def command(args, status=0):
    result = subprocess.run(args, cwd=HUB, capture_output=True, stdin=subprocess.DEVNULL, timeout=1800)
    if result.returncode != status:
        raise RuntimeError(f"expected exit {status}, saw {result.returncode}: " +
                           (result.stderr or result.stdout)[-2000:].decode(errors="replace"))
    return result.stdout


def invalids(tmp):
    def rejects(fn, *args):
        try:
            fn(*args)
        except ValueError:
            return
        raise ValueError("accepted malformed checkpoint or workload")

    need(release_versions(41) == [41, 42] and release_versions(240, 317) == [240, 317],
         "incorrect default or explicit version pair")
    for pair in ((-1, 1), (1, 1), (42, 41), (2**31 - 1, None), (1, 2**31), (0, True)):
        rejects(release_versions, *pair)
    rejects(parse, b'{"world":1,"world":2}')
    bad = tmp / "bad"
    bad.mkdir()
    write(bad / "config.json", {})
    write(bad / "model.safetensors.index.json", dict(weight_map={"x": "../escape.safetensors"}))
    rejects(checkpoint, bad, False)
    rejects(schedule, dict(cold=[1, 2, 3, 4, 5], warm=[1, 2, 3, 5, 6], train=[1, 2]),
            dict(max_position_embeddings=10, vocab_size=8), [1, 2])
    for wrong in (True, -1, 2**31):
        rejects(schedule, dict(cold=[1, 2, 3, 4, 5], warm=[1, 2, 3, 4, wrong], train=[1, 2]),
                dict(max_position_embeddings=10, vocab_size=2**32), [1, 2])
    rejects(projection_digests, [bad / "config.json"],
            dict(num_hidden_layers=1, intermediate_size=10, hidden_size=10))


def verify(root, case, dest, expected):
    data = command([*VERIFY, "--input", case, "--out", dest, "--root", root], expected)
    result = parse(data)
    need(data == read(dest / "result.json") and result["status"] == ("accepted" if expected == 0 else "refuted"),
         "wrong fleet decision")
    kernel = result["details"]["kernel"]
    need(kernel["leanchecker"] and kernel["theorems"] > 0, "missing kernel audit")
    for name in result["proofs"]:
        key = Path(name).name
        need(fingerprint(dest / name)["sha256"] == kernel["sha256"][key], "proof report mismatch")
    return result


def same_length(root, recorded, out):
    """Change only the independent order. Replay both the suffix and prefix controls in Lean."""
    findings = []
    with TemporaryDirectory(dir=out) as temp:
        case = Path(temp) / "orders"
        shutil.copytree(recorded / "good", case)
        orders = case / "fleet.json"
        frozen = read(orders)
        for key, index in (("suffix", 7), ("prefix", 0)):
            request = parse(frozen)
            warm = request["requests"][3]
            prior = warm["tokens"][index]
            warm["tokens"][index] = 725
            need(prior != 725 and len(warm["tokens"]) == warm["total"], "ineffective same-length control")
            orders.write_bytes(encode(request))
            dest = out / ("wrong-" + key)
            details = verify(root, case, dest, 1)["details"]
            first = details["first"]
            need(details["delivery"]["accepted"] and details["monitor"]["accepted"] and
                 first["kind"] == "request" and first["index"] == 3 and first["expected"] == warm and
                 first["actual"] == parse(frozen)["requests"][3] and
                 b"theorem bothLocal" in read(dest / "proofs/Joint.lean"), "missed an equal-length token substitution")
            findings.append(dict(request=warm["request"], index=index, past=warm["past"], total=warm["total"],
                                 expected=725, actual=prior, status="refuted", bothLocal=True, leanchecker=True))
        invalid = parse(frozen)
        invalid["requests"][3]["tokens"] = invalid["requests"][3]["tokens"][4:]
        orders.write_bytes(encode(invalid))
        dest = out / "invalid"
        command([*VERIFY, "--input", case, "--out", dest, "--root", root], 2)
        need(not dest.exists(), "an incomplete warm token sequence received a decision")
    return findings


def public(root, recorded, out):
    data = parse(read(recorded / "summary.json"))
    need(data["fleetSchema"] == "rollout-fleet-v2" and data["model"] == NAME and
         data["versions"] == [41, 42] and data["world"] == 3 and
         data["checkpoint"] == {k: dict(bytes=n, sha256=h) for k, (n, h) in PINS.items()} and
         data["checkedCheckpointMatrices"] == {"base": 60}, "not the pinned public capture")
    shape = dict(num_hidden_layers=30, intermediate_size=1536, hidden_size=576)
    expected = fault(recorded, dict(geometry=shape, world=3, versions=[41, 42]))
    need(expected == data["fault"], "incorrect one-bit fault location")
    audit = parse(read(recorded / "good/audit.json"))
    launches = [s["event"] for s in audit["steps"] if s["event"]["op"] == "run"]
    leases = []
    need(len(launches) == 4 and audit["geometry"]["page"] == 4, "unexpected public request profile")
    for cold, warm in zip(launches[::2], launches[1::2], strict=True):
        block, born = cold["table"][0]
        need(cold["past"] == 0 and warm["past"] == 4 and cold["table"][0] == warm["table"][0]
             and cold["version"] == warm["version"], "incorrect cross-request prefix reuse")
        leases.append(dict(writer=cold["request"], reader=warm["request"], version=cold["version"],
                           block=block, generation=born))
    need(leases[0]["generation"] < leases[1]["generation"], "allocation generation did not advance")
    training = data["producer"]["training"]
    need(training["mode"] == "sgd" and training["parameters"] == 53084160 and training["changedWords"] > 0
         and training["changedLayers"] == 30 and data["producer"]["mlpCalls"] == 180
         and data["producer"]["copyCalls"] == 360, "incomplete training or TP record")
    observations = {}
    for name in CASES:
        case = recorded / name
        dest = out / name
        fields = ("fleet.json", "weights/release.json", "audit.json", "bindings.json")
        need(data["inputs"][name] == {k: fingerprint(case / k)["sha256"] for k in fields}, "stale summary")
        plan = parse(read(case / "fleet.json"))
        inputs = [PROMPTS["cold"], PROMPTS["warm"]] * 2
        need(plan["schema"] == FLEET_SCHEMA and [s["tokens"] for s in plan["requests"]] == inputs and
             [s["tokens"] for s in launches] == inputs and
             all(row["total"] == len(row["tokens"]) == 10 for row in plan["requests"]),
             "independent prompts and actual calls must agree including the prefix")
        manifest = parse(read(case / "weights/release.json"))
        need(manifest["numTokens"] == 32 and manifest["probes"] is None and
             [(f["version"], f["start"], f["stop"]) for f in manifest["releases"]] == [(41, 0, 16), (42, 16, 32)],
             "unexpected token windows")
        result = verify(root, case, dest, int(name != "good"))
        d = result["details"]
        sent, used = d["delivery"], d["monitor"]
        need(sent["comparedWords"] == data["comparedWords"] == 106168320 and
             sent["layers"] == list(range(30)) and sent["world"] == 3, "incomplete release coverage")
        need(used["accepted"] and used["stats"]["physicalReads"] == data["physicalReads"] == 2400
             and used["stats"]["physicalWrites"] == data["physicalWrites"] == 1920
             and used["stats"]["prefixPages"] == 2, "incomplete warm calls")
        measurements = data["consumer"]["measurements"][name]
        need([item["checkedInputIds"] for item in measurements["calls"]] == [10, 6, 10, 6] and
             [item["checkedProjections"] for item in measurements["calls"]] == [60] * 4,
             "incomplete operator and prompt coverage")
        matches = zip(measurements["calls"], data["consumer"]["measurements"]["good"]["calls"], strict=True)
        changed = [row["request"] for row, baseline in matches
                   if row["lastLogitsSHA256"] != baseline["lastLogitsSHA256"]]
        need(bool(changed) == bool(measurements["logitsChangedFromGood"]) and set(changed) <= {103, 104},
             "logit comparison does not isolate the second publication")
        detail = dict(status=result["status"], producer=sent["accepted"], receiver=used["accepted"],
                      logitsChangedFromGood=measurements["logitsChangedFromGood"],
                      callsWithChangedLogits=changed,
                      topTokens=[x["topToken"] for x in measurements["calls"]],
                      uncachedDifferences=sum(x["uncachedWordDifferences"] for x in measurements["calls"]),
                      leanchecker=d["kernel"]["leanchecker"])
        if name == "good":
            stamps = parse(read(case / "bindings.json"))["mounts"]
            need(result["releases"] == [
                dict(version=m["version"], layer=l["layer"], model=NAME, weightsSHA256=l["digest"])
                for m in stamps for l in m["layers"]] and len(result["releases"]) == 60, "omitted identity")
            detail["keys"] = len(result["releases"])
        elif name == "misroute":
            reason = d["first"]
            need(sent["accepted"] and reason["kind"] == "mountedLayer" and reason["layer"] == 29 and
                 reason["version"] == 42 and reason["field"] == "upSha256", "missed the cross-system conflict")
            need(b"theorem bothLocal" in read(dest / "proofs/Joint.lean"), "missing independent local successes")
            detail["reason"] = reason
        else:
            need(not sent["accepted"] and sent["differentRegions"] == 1 and d["first"]["kind"] == "handoff",
                 "worker fault was misclassified")
            found = d["first"]["position"]
            need({k: found[k] for k in expected} == expected, "wrong fused word")
            detail["reason"] = dict(kind="handoff", **expected)
        observations[name] = detail
    return dict(schema=1, fleetSchema=FLEET_SCHEMA, source=dict(repo=REPO, revision=REVISION),
                checkpoint=data["checkpoint"], sameLengthControls=same_length(root, recorded, out),
                checkedEmbeddingIds=32, checkedLinearCalls=240,
                workloadSHA256=data["workloadSHA256"], model=NAME, layers=30, width=576, intermediate=1536,
                versions=[41, 42], world=3, training=training, sourceMatrices=60, comparedWords=106168320,
                physicalReads=2400, physicalWrites=1920, freshTokens=32, reusedTokens=8, sharedPages=leases,
                coldMatchesTrainer=data["coldMatchesTrainer"], packages=dict(
                    producer=data["producer"]["packages"], consumer=data["consumer"]["packages"]),
                inputs=data["inputs"], cases=observations)


def local_branch(root, temp):
    local = temp / "local"
    python = root / "lean-weight-sync/.venv/bin/python"
    command([python, "-IB", HERE / "fixture.py", local])
    packet = temp / "capture"
    raw = command([*CAPTURE, "--checkpoint", local / "base", "--candidate", local / "candidate",
                   "--model", "local/demo", "--world", "2", "--first-version", "101", "--second-version", "317",
                   "--prompts", local / "workload.json", "--root", root, "--out", packet])
    data = parse(raw)
    need(data["producer"]["training"] == dict(mode="external", changedLayers=1, changedWords=1)
         and data["checkedCheckpointMatrices"] == {"base": 4, "candidate": 4},
         "external branch substituted a training step")
    accepted = verify(root, packet / "good", temp / "verified", 0)
    need(data["versions"] == [101, 317] and
         [row["version"] for row in accepted["releases"]] == [101, 101, 317, 317] and
         accepted["details"]["delivery"]["comparedWords"] == 24576, "external branch ignored")
    command([root / "lean-kv-cache/.venv/bin/python", "-IB", HERE / "live_faults.py",
             root, temp, local, packet, "local"])


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", type=Path, default=HUB.parent)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--local", action="store_true", help="run only a small sharded checkpoint and live controls")
    source.add_argument("--checkpoint", type=Path, help="recapture all three cases and test a local sharded branch")
    source.add_argument("--capture", type=Path, help="reverify an existing --controls capture without PyTorch")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--exact", action="store_true", help="also compare to measured.json from the pinned CPU run")
    args = parser.parse_args()
    root, dest = args.root.resolve(strict=True), args.out.resolve()
    try:
        need(not os.path.lexists(args.out), "choose a new output directory")
        need(not args.local or not args.exact, "--exact requires the pinned public capture")
        need(args.local or not dest.is_relative_to((args.checkpoint or args.capture).resolve()),
             "separate inputs from outputs")
        dest.mkdir(mode=0o700)
        with TemporaryDirectory(dir=dest) as tmp:
            invalids(Path(tmp))
            if args.local:
                local_branch(root, dest)
                print("Verified a sharded local branch at versions 101 and 317, including live fault controls.")
                return
            if args.checkpoint:
                recorded = dest / "capture"
                command([*CAPTURE, "--root", root, "--checkpoint", args.checkpoint.resolve(),
                         "--out", recorded, "--controls"])
                command([root / "lean-kv-cache/.venv/bin/python", "-IB", HERE / "live_faults.py",
                         root, tmp, args.checkpoint.resolve(), recorded, "public"])
                local_branch(root, Path(tmp))
            else:
                recorded = args.capture.resolve()
            measured = public(root, recorded, dest)
            write(dest / "measured.json", measured)
            if args.exact:
                need(encode(measured) == read(HERE / "measured.json"), "results differ from the reference CPU run")
        print("Verified the 30-layer deployment, both one-word faults and two equal-length token conflicts.")
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
