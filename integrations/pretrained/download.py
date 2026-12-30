"""Fetch or recheck only the two pinned, public SmolLM2 model files."""
from __future__ import annotations

import argparse
from hashlib import sha256
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen

from .common import PINS, REPO, REVISION, checkpoint, directory, encode, need


def fetch(folder):
    base = f"https://huggingface.co/{REPO}/resolve/{REVISION}"
    need(not os.path.lexists(folder), "output must be a new directory")
    with TemporaryDirectory(dir=directory(folder.parent), prefix=".fetch-") as tmp:
        for name, (size, expected) in PINS.items():
            path = Path(tmp) / name
            h = sha256()
            request = Request(f"{base}/{name}", headers={"User-Agent": "LeanFactory-CPU-replay/1"})
            with path.open("xb") as out, urlopen(request, timeout=180) as stream:
                need(stream.geturl().startswith("https://"), "insecure redirect")
                for block in iter(lambda: stream.read(4 << 20), b""):
                    need(out.tell() + len(block) <= size, "oversized download")
                    out.write(block)
                    h.update(block)
                need(out.tell() == size and h.hexdigest() == expected, f"wrong size or digest for {name}")
        folder.mkdir(mode=0o700)
        for name in PINS:
            (Path(tmp) / name).rename(folder / name)


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    action = cli.add_mutually_exclusive_group(required=True)
    action.add_argument("--out", type=Path, help="download into a new directory")
    action.add_argument("--check", type=Path, help="verify a local directory without network access")
    args = cli.parse_args()
    try:
        if args.out:
            fetch(args.out)
        pins = checkpoint(args.out or args.check, True)
        sys.stdout.buffer.write(encode(dict(repo=REPO, revision=REVISION, files=pins)))
    except (OSError, KeyError, ValueError, TypeError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
