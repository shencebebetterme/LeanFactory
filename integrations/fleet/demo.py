"""Stage recorded HF physical observations and the corresponding safetensors files."""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import sys

from factory.acceptance.protocol import encoded, require, sha
from factory.acceptance.trees import publication, read_document
from factory.projects import HERE, Failure


CASES = ("good", "split", "handoff", "bad", "drift", "rank", "boundary", "owner", "prompt", "pending", "invalid")


def stage(root, scenario, output):
    library = root / "lean-weight-sync/examples/release"
    replay = scenario if scenario in ("bad", "drift", "split") else "good"
    source = "split" if scenario == "split" else "bad" if scenario == "handoff" else "good"
    recording = Path(__file__).resolve().parent / "recordings" / replay
    saved = output / "weights"
    saved.mkdir()
    spec = read_document(library / (source + ".json"))
    spec["probes"] = None
    # The native-precision canary executes one five-token cold forward and
    # one five-token hit with a four-token prefix for each update.
    requests = []
    for n, update in enumerate(spec["releases"]):
        update["start"] = n * 6
        update["stop"] = (n + 1) * 6
        for delta, past in enumerate([0, 4]):
            requests.append(dict(request=100 + 2*n + delta, version=update["version"], adapter=0,
                                 past=past, total=5, tokens=[1, 2, 3, 4, 5 + delta]))
        for ref in [update["trainer"], *(w["weights"] for w in update["workers"])]:
            for file in ref["files"]:
                filename = file["path"]
                require(Path(filename).name == filename and filename.endswith(".safetensors"), "unexpected fixture")
                data = (library / filename).read_bytes()
                require(sha(data) == file["sha256"], "fixture changed")
                (saved / filename).write_bytes(data)
    spec["numTokens"] = len(spec["releases"]) * 6
    if scenario == "boundary":
        spec["releases"][0]["stop"] = spec["releases"][1]["start"] = 7
    if scenario == "owner":
        requests[1]["request"] = 999
    raw = encoded(spec)
    (saved / "release.json").write_bytes(raw)
    model = "demo/llama-split" if scenario == "split" else "demo/llama-cpu"
    order = {"schema": "rollout-fleet-v2", "model": model, "manifestSHA256": sha(raw), "requests": requests}
    (output / "fleet.json").write_bytes(encoded(order))
    shutil.copyfile(recording / "audit.json", output / "audit.json")
    if scenario == "prompt":
        audit = read_document(output / "audit.json")
        last = [s["event"] for s in audit["steps"] if s["event"]["op"] == "run"][-1]
        last["tokens"][-1] = 9
        (output / "audit.json").write_bytes(encoded(audit))
    if scenario != "pending":
        bindings = read_document(recording / "bindings.json")
        if scenario == "rank":
            for x in [*bindings["mounts"], *bindings["forwards"]]:
                if x["version"] == 8:
                    x["layers"][0]["shards"][1]["upSha256"] = "f" * 64
        if scenario == "invalid":
            bindings["mounts"][0]["version"] = True
        (output / "bindings.json").write_bytes(encoded(bindings))


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--root", type=Path, default=HERE.parent)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--case", choices=CASES, default="good")
    args = cli.parse_args()
    try:
        with publication(args.out, None, marker="fleet.json") as (_, directory):
            stage(args.root.resolve(), args.case, directory)
        return 0
    except (Failure, OSError, ValueError) as exc:
        print(f"could not prepare example: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
