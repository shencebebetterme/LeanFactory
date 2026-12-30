"""Private input snapshots and deterministic, non-executable evidence comparisons."""
from __future__ import annotations

from contextlib import contextmanager, nullcontext
import hashlib
import os
from pathlib import Path
import re
import stat
from tempfile import TemporaryDirectory

from ..projects import Failure, parse_json
from .protocol import require


CHUNK = 1 << 20
MAX_BYTES = 1 << 30
MAX_FILES = 4096
FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK


def read_bytes(path, limit):
    path = Path(path)
    with directory(path.parent) as parent, os.fdopen(os.open(path.name, FLAGS, dir_fd=parent), "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode), "expected a regular file")
        require(before.st_size <= limit, f"oversized {path.name}")
        raw = stream.read(before.st_size + 1)
        require(len(raw) == before.st_size and version(before) == version(os.fstat(stream.fileno())),
                f"{path.name} changed while reading")
    return raw


def read_document(path, limit=16 * CHUNK):
    raw = read_bytes(path, limit)
    return parse_json(raw.decode("utf-8"), path.name)


def version(st):
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns


@contextmanager
def directory(path, parent=None):
    # O_NOFOLLOW applies only to the final component of a single open().
    # Traverse each component to preserve that guarantee for user paths.
    parts = Path(path).parts or (".",)
    fd = os.open(parts[0], FLAGS | os.O_DIRECTORY, dir_fd=parent)
    try:
        for part in parts[1:]:
            child = os.open(part, FLAGS | os.O_DIRECTORY, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def inventory(root: Path, copy_to: Path | None = None, limit=MAX_BYTES):
    """Hash only regular files through directory descriptors. Record empty directories too."""
    files, identities = {}, set()
    total = 0
    if copy_to:
        copy_to.mkdir(mode=0o700)

    def walk(folder, prefix, depth):
        nonlocal total
        before = version(os.fstat(folder))
        require(depth <= 16, "excessive directory nesting")
        for name in sorted(os.listdir(folder)):
            require(re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]{0,239}", name),
                    "paths require ASCII letters, digits, hyphens or underscores, with internal dots")
            require(len(files) < MAX_FILES, "too many files in one case")
            relative = prefix + name
            info = os.stat(name, dir_fd=folder, follow_symlinks=False)
            if stat.S_ISDIR(info.st_mode):
                files[relative + "/"] = {"directory": True}
                if copy_to:
                    (copy_to / relative).mkdir()
                with directory(name, folder) as child:
                    require(version(info) == version(os.fstat(child)), "directory changed during read")
                    walk(child, relative + "/", depth + 1)
                continue
            require(stat.S_ISREG(info.st_mode), "links, devices and other special files are not allowed")
            # Copying two hard links would manufacture independent endpoints.
            inode = info.st_dev, info.st_ino
            require(inode not in identities, "multiple paths reference one file in this case")
            identities.add(inode)
            total += info.st_size
            require(total <= limit, "case exceeds input budget, split the capture or adjust --max-input-gib")
            digest = hashlib.sha256()
            out = (copy_to / relative).open("xb") if copy_to else nullcontext()
            with out as dest, os.fdopen(os.open(name, FLAGS, dir_fd=folder), "rb") as src:
                require(version(info) == version(os.fstat(src.fileno())), "file changed while opening")
                remaining = info.st_size
                while remaining:
                    chunk = src.read(min(CHUNK, remaining))
                    require(chunk, "short read during snapshot")
                    remaining -= len(chunk)
                    digest.update(chunk)
                    if dest:
                        dest.write(chunk)
                require(not src.read(1) and version(info) == version(os.fstat(src.fileno())),
                        "file changed during read")
            files[relative] = {"bytes": info.st_size, "sha256": digest.hexdigest()}
        require(before == version(os.fstat(folder)), "directory changed during read")

    with directory(root) as top:
        walk(top, "", 0)
    return files


def compare(generated: Path, supplied: Path):
    """Never follow links or evaluate previously stored content, even for prior Lean proofs."""
    def walk(folder, fresh):
        expected = {p.name: p for p in fresh.iterdir()}
        require(set(os.listdir(folder)) == expected.keys(), "missing or extra review evidence")
        for name, src in expected.items():
            dst = os.stat(name, dir_fd=folder, follow_symlinks=False)
            if src.is_dir():
                require(stat.S_ISDIR(dst.st_mode), "expected a directory of review evidence")
                with directory(name, folder) as child:
                    walk(child, src)
            else:
                require(stat.S_ISREG(dst.st_mode) and dst.st_size == src.stat().st_size,
                        f"different evidence for {src.relative_to(generated)}")
                with os.fdopen(os.open(name, FLAGS, dir_fd=folder), "rb") as old, src.open("rb") as new:
                    while data := new.read(CHUNK):
                        require(data == old.read(len(data)), f"different evidence for {src.relative_to(generated)}")
                    require(not old.read(1) and version(dst) == version(os.fstat(old.fileno())),
                            "stored file changed during review")
    with directory(supplied) as top:
        walk(top, generated)


@contextmanager
def publication(out: Path | None, verify: Path | None, *, marker="report.json"):
    """Use a fresh, private work directory and publish the completion marker last."""
    if (out is None) == (verify is None):
        raise Failure("choose exactly one of --out and --verify")
    if out:
        require(not out.exists() and not out.is_symlink(), "output must be a fresh directory")
    with TemporaryDirectory(dir=out.parent.resolve() if out else None, prefix=".lf-review-") as tmp:
        private = Path(tmp).resolve()
        generated = private / "generated"
        generated.mkdir()
        yield private, generated
        require((generated / marker).is_file(), "missing completion marker")
        if verify:
            compare(generated, verify)
        else:
            out.mkdir(mode=0o700)
            for item in sorted(generated.iterdir(), key=lambda p: p.name == marker):
                item.rename(out / item.name)
