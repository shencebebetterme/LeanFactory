"""Bind accounting cuts to an optional, independently acquired RPC archive."""
from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

from factory.acceptance.protocol import encoded
from factory.acceptance.trees import inventory
from integrations.credit.runtime import decode, directory, digest, snapshot
from integrations.rpc.provider import quantity, word
from .records import Export, integer, require
from .source import fetch


BUDGET = 64 << 20


def branch_head(view, policy):
    require(quantity(view["chainId"]) == policy["chainId"], "merchant RPC chain differs from SQL")
    anchor, blocks = view["anchor"], view["blocks"]
    require(type(blocks) is list and len(blocks) <= 32, "expected at most 32 merchant blocks")
    height = quantity(anchor["number"])
    block_hash = word(anchor["hash"])
    require((height, block_hash) == (policy["anchorHeight"], policy["anchorHash"]),
            "merchant RPC anchor differs from SQL")
    scale = view["decimals"]
    require(word(scale["token"], 20) == policy["token"] and word(scale["blockHash"]) == block_hash
            and int(word(scale["result"]), 16) == policy["decimals"], "merchant RPC precision differs from SQL")
    for block in blocks:
        require(quantity(block["number"]) == height + 1 and word(block["parentHash"]) == block_hash,
                "disconnected merchant RPC branch")
        height, block_hash = height + 1, word(block["hash"])
    return height, block_hash


def check_route(deployment, saved: Export):
    route, policy = deployment["route"], saved.policy
    require(integer(deployment["sourceChainId"], "sourceChainId") == saved.source_chain
            and integer(route["destinationChainId"], "destinationChainId") == policy["chainId"],
            "deployment chain differs from SQL")
    require(integer(route["source"], "source") == saved.source_domain
            and integer(route["destination"], "destination") == saved.destination_domain
            and word(route["mintToken"], 20) == policy["token"], "bridge route differs from SQL")


def bind(data, saved: Export):
    """Validate provenance of each SQL cut. Leave actual postings untouched for Lean."""
    deployment = decode(data["bridge/deployment.json"])
    check_route(deployment, saved)
    route, policy = deployment["route"], saved.policy
    source = decode(data["bridge/source.json"])
    destination = decode(data["bridge/destination.json"])
    require(quantity(source["chainId"]) == saved.source_chain
            and quantity(destination["chainId"]) == policy["chainId"], "bridge chain differs from SQL")
    for branch, token in ((source, route["burnToken"]), (destination, policy["token"])):
        scale = branch["decimals"]
        require(word(scale["token"], 20) == word(token, 20)
                and word(scale["blockHash"]) == word(branch["anchor"]["hash"])
                and int(word(scale["result"]), 16) == policy["decimals"], "invalid bridge decimals observation")
    raw = decode(data["merchant/views.json"]) if "merchant/views.json" in data else destination
    views = raw["views"] if type(raw) is dict and raw.keys() == {"views"} else [raw]
    require(type(views) is list and len(views) == len(saved.heads), "SQL and RPC observation counts differ")
    for view, expected in zip(views, saved.heads, strict=True):
        require(branch_head(view, policy) == expected, "RPC head differs from the committed SQL cut")


def write_files(stage: Path, files):
    for name, raw in files.items():
        dest = stage / name
        dest.parent.mkdir(exist_ok=True)
        with dest.open("xb") as stream:
            stream.write(raw)


def sql_manifest(saved: Export):
    """Cover the ordered SQL heads as well as the four independently queried files."""
    return encoded(dict(schema=1, isolation="repeatable read", readOnly=True,
                        sourceChainId=saved.source_chain, sourceDomain=saved.source_domain,
                        destinationChainId=saved.policy["chainId"], destinationDomain=saved.destination_domain,
                        heads=[dict(height=n, hash=h) for n, h in saved.heads],
                        books={name: digest(raw) for name, raw in saved.files.items()}))


def export(batch: str, out: Path, evidence: Path | None = None):
    """Publish either four SQL files or a complete credit case into a fresh directory."""
    target = directory(out.parent) / out.name
    require(not target.is_symlink() and not target.exists(), "choose a new output directory")
    if evidence:
        evidence = directory(evidence)
        require(not target.is_relative_to(evidence), "output must be outside the evidence")
    saved = fetch(batch)
    with TemporaryDirectory(dir=target.parent, prefix=".lf-pg-") as temp:
        stage = Path(temp) / "data"
        if evidence:
            files = inventory(evidence, stage, limit=BUDGET)
            require(not files.keys() & saved.files.keys(), "supply RPC evidence without the four SQL files")
        else:
            stage.mkdir()
        stage.chmod(0o700)
        write_files(stage, saved.files)
        if evidence:
            complete = snapshot(stage)
            bind(complete, saved)
            require(inventory(evidence, limit=BUDGET) == files, "evidence changed during export")
        else:
            complete = saved.files
        checksums = {name: digest(raw) for name, raw in sorted(complete.items())}
        require(not target.is_symlink() and not target.exists(), "output appeared during export")
        stage.rename(target)
    return dict(status="exported", isolation="repeatable read", readOnly=True, snapshotSHA256=digest(sql_manifest(saved)),
                withEvidence=evidence is not None, orders=len(saved.policy["orders"]),
                cuts=len(saved.heads), postingRows=saved.postings, sha256=checksums)
