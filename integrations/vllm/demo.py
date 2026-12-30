"""Stage a portable vLLM V1 handoff from recorded scheduler decisions."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

from factory.acceptance.protocol import encoded, require, sha
from factory.acceptance.trees import publication, read_document
from factory.projects import HERE, Failure

BASE = Path(__file__).resolve().parent
NATIVE = ("reset", "salt", "stale")
CASES = (*NATIVE, "handoff", "receipt", "pending")


def stage(library, output, source="good"):
    """The release owner prescribes exact prompts and expected hits before the scheduler runs."""
    weights = output / "weights"
    weights.mkdir()
    doc = read_document(library / f"{source}.json")
    doc["probes"] = None
    approval = (BASE / "recordings/order.json").read_bytes()
    require([u["version"] for u in doc["releases"]] == [7, 8], "expected the two recorded updates")
    for i, update in enumerate(doc["releases"]):
        # Adapt the two SGD publications to this independent scheduler workload.
        # Original basis probes are out of scope. The safetensors are unchanged.
        update["start"], update["stop"] = 10*i, 10*i + 10
        for endpoint in [update["trainer"], *(w["weights"] for w in update["workers"])]:
            for ref in endpoint["files"]:
                name = ref["path"]
                require(Path(name).name == name and name.endswith(".safetensors"), "unknown fixture")
                data = (library / name).read_bytes()
                require(sha(data) == ref["sha256"], "changed fixture bytes")
                (weights / name).write_bytes(data)
    doc["numTokens"] = 20
    raw = encoded(doc)
    (weights / "release.json").write_bytes(raw)
    if source == "good":
        require(sha(raw) == read_document(BASE / "recordings/order.json")["manifestSHA256"],
                "unexpected publication, keep the original approval pin")
    (output / "vllm.json").write_bytes(approval)


def demo(root, output, case):
    stage(root / "lean-weight-sync/examples/release", output, "bad" if case == "handoff" else "good")
    if case == "pending":
        return
    source = case if case in NATIVE else "reset"
    log = read_document(BASE / "recordings" / f"{source}.json")
    if case == "receipt":
        log["windows"][1]["shards"][1]["upSha256"] = "f" * 64
    (output / "schedule.json").write_bytes(encoded(log))


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--root", type=Path, default=HERE.parent)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--case", choices=CASES, default="reset")
    args = cli.parse_args()
    try:
        with publication(args.out, None, marker="vllm.json") as (_, output):
            demo(args.root.resolve(), output, args.case)
    except (OSError, Failure, TypeError, LookupError, ValueError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
