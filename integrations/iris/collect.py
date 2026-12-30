"""Capture direct CCTP GET responses and merchant inputs. No payment decision is issued."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import stat
import sys

if __name__ == "__main__" and not __package__:
    # Allow the same entry point from outside the hub checkout.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from factory.acceptance.protocol import encoded, require, sha
from factory.acceptance.trees import FLAGS, inventory, publication, version
from factory.projects import Failure
from integrations.credit.runtime import decode
from integrations.iris.model import HOSTS, plan
from integrations.iris.transport import fetch, recordings

LIMIT = 4 << 20


def safe(path):
    absolute = path.absolute()
    require(not any(p.is_symlink() for p in (absolute, *absolute.parents)), "symlink in input or output path")
    return absolute.resolve()


def read(path):
    with os.fdopen(os.open(path, FLAGS), "rb") as stream:
        initial = os.fstat(stream.fileno())
        require(stat.S_ISREG(initial.st_mode) and 0 < initial.st_size <= LIMIT, "expected bounded regular JSON files")
        raw = stream.read(LIMIT+1)
        require(len(raw) == initial.st_size and version(initial) == version(os.fstat(stream.fileno())),
                "input changed during capture")
    return raw


def serialize(archive, stage, static):
    manifest = encoded(dict(version=1, origin=archive.origin, requests=archive.requests))
    require(archive.size + len(manifest) <= LIMIT, "response manifest and bodies exceed 4 MiB")
    files = {**static, "responses/manifest.json": manifest}
    files.update({"responses/" + name: raw for name, raw in archive.bodies.items()})
    (stage / "responses").mkdir(mode=0o700)
    for name, raw in files.items():
        with (stage / name).open("xb") as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(raw)
    pending = sum(not archive.latest.get(tx, False) for tx in archive.orders)
    return dict(schema=1, status="pending" if pending else "complete", origin=archive.origin,
                orders=len(archive.orders), observations=len(archive.requests), pending=pending,
                files={k: dict(bytes=len(raw), sha256=sha(raw)) for k, raw in files.items()})


def collect(registration, orders, output, *, archive=None, live=None, previous=None, verify=False):
    require((archive is None) != (live is None), "choose exactly one capture mode")
    require(live is None or (live in HOSTS and not verify), "expected an official Iris host in live mode")
    paths = {"registration.json": safe(registration), "orders.json": safe(orders)}
    dest = safe(output)
    for source in (archive, previous):
        if source is not None:
            folder = safe(source)
            require(not dest.is_relative_to(folder) and not folder.is_relative_to(dest),
                    "use separate input and output locations")
    require(all(not p.is_relative_to(dest) for p in paths.values()), "output overlaps a merchant input")
    with publication(None if verify else dest, dest if verify else None, marker="orders.json") as (private, stage):
        static = {name: read(path) for name, path in paths.items()}
        snapshots = []
        host = live
        if archive is not None:
            raw = private / "raw"
            snapshots.append((archive, inventory(archive, raw, limit=LIMIT)))
            host, records = recordings(raw)
        evidence = plan(decode(static["registration.json"]),
                        decode(static["orders.json"]), host)
        if previous is not None:
            prior = private / "prior"
            snapshots.append((previous, inventory(previous, prior, limit=3*LIMIT)))
            require({p.name for p in prior.iterdir()} == {*static, "responses"} and
                    all((prior / k).read_bytes() == raw for k, raw in static.items()),
                    "previous capture has different merchant inputs")
            old_host, history = recordings(prior / "responses")
            require(host == old_host, "previous capture has a different origin")
            for row in history:
                evidence.add(*row)
        if live is None:
            for row in records:
                evidence.add(*row)
        else:
            require(len(evidence.orders) + len(evidence.requests) <= 64, "too many polls for this window")
            for tx in evidence.orders:
                path = evidence.path(tx)
                status, body = fetch(live, path)
                evidence.add(path, status, body)
        report = serialize(evidence, stage, static)
        require(all(read(paths[k]) == body for k, body in static.items()), "merchant inputs changed during capture")
        for folder, original in snapshots:
            require(inventory(folder, limit=3*LIMIT) == original, "capture source changed during import")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("registration", type=Path, help="reviewed registration.json without links")
    parser.add_argument("orders", type=Path, help="merchant orders.json with original burn transaction hashes")
    parser.add_argument("output", type=Path, help="new output directory, or saved tree for --verify")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--archive", type=Path, help="offline curl pairs or native responses/ directory")
    source.add_argument("--live", metavar="HOST",
                        help="HTTPS GET only to iris-api.circle.com or iris-api-sandbox.circle.com")
    parser.add_argument("--previous", type=Path, help="append to a private copy of an earlier capture")
    parser.add_argument("--verify", action="store_true",
                        help="compare a saved tree with a fresh offline reconstruction")
    try:
        result = collect(**vars(parser.parse_args(argv)))
        sys.stdout.buffer.write(encoded(result))
        return 3 if result["pending"] else 0
    except (Failure, OSError, ValueError, TypeError, LookupError, AttributeError, ArithmeticError, RuntimeError) as exc:
        # Never echo arbitrary provider payloads, transaction hashes, paths or credentials.
        print("iris capture failed", str(exc) if isinstance(exc, Failure) else type(exc).__name__, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
