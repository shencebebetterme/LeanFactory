"""Check controlled changes to recorded inputs against the original Lean statements."""

from collections import Counter
from dataclasses import dataclass
from pathlib import Path
import re

from ..certificates import sha
from ..crosscheck import recordings
from ..json_forms import compact
from ..pair_cases import PAIRS
from ..paired import bound_file
from ..projects import Failure, equal_json, parse_json
from . import continuation, custody, groups, kv_decode, overlap, receipt_window, window, workers


GENERATORS = {
    "continuation": continuation.cases,
    "overlap": overlap.cases,
    "receipt-window": receipt_window.cases,
    "groups": groups.cases,
    "kv-decode": kv_decode.cases,
    "window": window.cases,
    "custody": custody.cases,
    "workers": workers.cases,
}


@dataclass(frozen=True)
class Change:
    tag: str
    status: int
    reason: str
    raw: bytes


def prepare(rows, originals) -> list[Change]:
    """Freeze each generated object before resuming its generator."""
    seen = [parse_json(blob, "source") for blob in originals]
    tags = {"baseline"}
    data = []
    for tag, status, reason, doc in rows:
        if not isinstance(tag, str) or not re.fullmatch(r"[a-z]+(?:-[a-z]+)*", tag) or tag in tags:
            raise Failure(f"invalid or duplicate variant name {tag!r}")
        if type(status) is not int or status not in (0, 1) or not isinstance(reason, str) or not reason.strip():
            raise Failure(f"bad expected result or missing explanation for {tag}")
        if type(doc) is not dict or not doc or any(equal_json(doc, other) for other in seen):
            raise Failure(f"{tag} needs a distinct JSON record")
        raw = compact(doc) + b"\n"
        seen.append(parse_json(raw, tag))
        tags.add(tag)
        data.append(Change(tag, status, reason, raw))
    if Counter(c.status for c in data) != {0: 4, 1: 4}:
        raise Failure("expected four successes and four verified refusals")
    return data


def generate(folder: Path, label: str, compared: dict, inputs: Path):
    """Expose only checked recordings to the local generators."""
    if not __debug__:
        raise Failure("run without Python optimization to check the generator preconditions")
    sources = {}
    for _, path, _, _ in recordings(label, PAIRS[label]):
        raw = bound_file(folder, path)
        if sha(raw) != compared.get(path):
            raise Failure(f"source recording differs from the recapture at {path}")
        dest = inputs / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)
        sources[path] = raw
    changes = prepare(GENERATORS[label](inputs), sources.values())
    if any((inputs / path).read_bytes() != data for path, data in sources.items()):
        raise Failure(f"generator changed a recording for {label}")
    return sources, changes
