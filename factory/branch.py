"""Join wallet delivery with receipt range queries on three measured Anvil forks."""
import argparse
import json
from pathlib import Path
import re
import tempfile

from .certificates import invoke, issue, sha
from .pair_cases import PAIRS
from .paired import bound_file, expect_values, wrap_certificate
from .projects import Failure, HERE, TOOLCHAIN, check_revision, command, parse_json, read_lock

WALLET = PAIRS["wallet-delivery"]
RANGE = PAIRS["receipt-window"]
FORKS = (("Same", "reincluded"), ("Price", "repriced"), ("Wrong", "redirected"))
WALLET_PROOFS = ("FactoryReplay", "Peer", "Refused")
LABELS = tuple(prefix + side for prefix, _ in FORKS for side in ("Wallet", "Before", "After")) + ("Stale", "Short")


def stale(before: bytes, after: bytes) -> bytes:
    """Keep the adopted branch's blocks and receipts. Replace only the range response."""
    old, new = parse_json(before, "removed"), parse_json(after, "adopted")
    new["observed"] = old["observed"]
    return (json.dumps(new, separators=(",", ":"), sort_keys=True) + "\n").encode()


def shortened(after: bytes) -> bytes:
    """Strip leading zeroes from one receipt and the matching response, preserving the number."""
    new = parse_json(after, "adopted")
    receipt = new["blocks"][1]["receipts"][0]["logs"][0]
    answer = new["observed"][0]
    if receipt != answer or answer["data"] != "0x" + "04".rjust(64, "0"):
        raise Failure("expected matching receipt and response with a 32-byte encoding of four")
    receipt["data"] = answer["data"] = "0x04"
    return (json.dumps(new, separators=(",", ":"), sort_keys=True) + "\n").encode()


def derived(label: str, before: bytes, after: bytes) -> bytes:
    if label == "Stale":
        return stale(before, after)
    if label == "Short":
        return shortened(after)
    raise Failure(f"unknown derived case {label}")


def assemble(proofs: dict[str, bytes]) -> bytes:
    if set(proofs) != set(LABELS):
        raise Failure("incomplete or extra branch proofs")
    bodies, headers = [], set()
    for label in LABELS:
        expected = "import Wallet.DeliveryProof" if label.endswith("Wallet") else "import Reorg.Receipts"
        imports, text = wrap_certificate(label, proofs[label])
        if imports != [expected]:
            raise Failure(f"unexpected imports in {label}")
        headers.add(expected)
        bodies.append(text)
    return "\n".join([*sorted(headers), *bodies, ""]).encode()


def window(blocks: int, cached: bool = False) -> dict:
    fields = dict(valid=not cached, blocks=blocks, chainId=31337, fromBlock=3, matched=3, observed=3,
                  reason="ok", receiptLogs=3, receipts=3, reverted=0, toBlock=blocks + 2, transactions=3)
    if cached:
        fields.update(reason="foreign_log", firstDifference=0)
    return fields


def issue_samples(paths: dict[str, Path], scratch: Path) -> dict:
    wallet = paths[WALLET.project]
    records, proofs, traces = {}, {}, {}

    def record(label, project, case, relative, expected):
        if label in ("Stale", "Short"):
            raw = derived(label, traces["SameBefore"], traces["SameAfter"])
            path = scratch / Path(relative).name
            path.write_bytes(raw)
        else:
            raw = bound_file(wallet, relative)
            path = wallet / relative
        folder = paths[project]
        cert = issue(folder, case, [path], scratch / label).read_bytes()
        result = invoke(folder, case.argv(case.reject, [path], Path("unused")), case.verify_status)
        expect_values(parse_json(result, relative), expected)
        if path.read_bytes() != raw:
            raise Failure(f"input changed during replay of {label}")
        proofs[label], traces[label] = cert, raw
        records[label] = dict(issuer=project, source=relative, inputSHA256=sha(raw), exit=case.verify_status,
                              proofSHA256=sha(cert), observation=expected)
        if project == RANGE.project:
            observed = parse_json(raw, relative)["observed"]
            records[label]["dataBytes"] = [len(bytes.fromhex(log["data"][2:])) for log in observed]

    variants = ((WALLET.case, WALLET.expect), (WALLET.second_case, WALLET.other), (WALLET.negative, WALLET.failure))
    for (tag, name), (case, expected) in zip(FORKS, variants, strict=True):
        record(tag + "Wallet", WALLET.project, case, case.files[0], expected)
        for side, key in (("Before", "removed"), ("After", "adopted")):
            path = f"examples/windows/{name}-{key}.json"
            blocks = expected["oldHead" if side == "Before" else "newHead"] - 2
            record(tag + side, RANGE.project, RANGE.case, path, window(blocks))
    record("Stale", RANGE.project, RANGE.negative, "derived/stale.json", window(5, cached=True))
    record("Short", RANGE.project, RANGE.case, "derived/short.json", window(5))
    source = assemble(proofs)
    (scratch / "BranchCases.lean").write_bytes(source)
    return dict(inputs=records, moduleSHA256=sha(source))


def generate(root: Path, artifacts: Path | None = None) -> dict:
    projects = {p.name: p for p in read_lock()}
    paths = {p.project: root.resolve() / p.project for p in (WALLET, RANGE)}
    for name, folder in paths.items():
        check_revision(folder, projects[name])
        command(folder, "lake", "build")
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        result = issue_samples(paths, scratch)
        log = command(HERE, "./scripts/branch.sh", str(root.resolve()), tmp)
        audit = re.findall(r"^LEANFACTORY_AUDIT (\d+) (\d+)$", log, re.M)
        if len(audit) != 1 or audit[0][0] != "2":
            raise Failure(f"missing branch proof audit\n{log}")
        if artifacts is not None:
            artifacts.mkdir()
            for label in LABELS:
                if not label.endswith("Wallet"):
                    raw = (scratch / label / "Proof.lean").read_bytes()
                    if sha(raw) != result["inputs"][label]["proofSHA256"]:
                        raise Failure(f"certificate changed during audit of {label}")
                    (artifacts / (label + ".lean")).write_bytes(raw)
    for name, folder in paths.items():
        check_revision(folder, projects[name])
    return dict(toolchain=TOOLCHAIN, revisions={n: projects[n].revision for n in paths}, **result,
                proofSourceSHA256=sha((HERE / "examples/Branch.lean").read_bytes()),
                audit=dict(certificates=len(result["inputs"]), modules=2, theorems=int(audit[0][1])))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE.parent)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--artifacts", type=Path, help="fresh directory for the eight range certificates")
    args = parser.parse_args()
    report = generate(args.root, args.artifacts)
    with args.out.open("x") as handle:
        print(json.dumps(report, indent=2, sort_keys=True), file=handle)
