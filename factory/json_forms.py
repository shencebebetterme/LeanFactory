"""Adversarial and equivalent encodings of one captured JSON object."""
import json

from .projects import Failure, equal_json, parse_json


FORMS = ("Compact", "Reordered")
INVALID = ("empty", "array", "null", "utf8", "nan", "trailing", "truncated", "duplicate", "unknown", "missing")


def compact(value):
    return json.dumps(value, separators=(",", ":"), allow_nan=False).encode()


def reversed_keys(value):
    """Reverse every object's member order, retaining arrays and string values verbatim."""
    if isinstance(value, dict):
        return {k: reversed_keys(v) for k, v in reversed(value.items())}
    if isinstance(value, list):
        return [reversed_keys(v) for v in value]
    return value


def encodings(raw):
    obj = parse_json(raw, "recording")
    if not isinstance(obj, dict) or len(obj) < 2 or "unexpected_field" in obj:
        raise Failure("expected a multi-field recording")
    minimal, reordered = compact(obj), compact(reversed_keys(obj))
    if len({minimal, reordered, raw, raw + b"\n"}) != 4:
        raise Failure("encoding change did not produce independent bytes")
    if any(not equal_json(obj, parse_json(blob, "variant")) for blob in [minimal, reordered]):
        raise Failure("encoding changed the JSON value")
    return dict(zip(FORMS, [minimal, reordered], strict=True))


def malformed(raw):
    obj = parse_json(raw, "recording")
    first = next(iter(obj))
    key = compact(first)
    other = compact({k: v for k, v in obj.items() if k != first})
    tail = compact(obj)[1:]
    # The duplicate comes first. A last-wins parser would reconstruct the positive input.
    return {
        "empty": b"", "array": b"[]", "null": b"null",
        "utf8": b"{" + key + b':"\xff",' + other[1:],
        "nan": b"{" + key + b":NaN," + other[1:],
        "trailing": raw + b"{}", "truncated": raw.rstrip()[:-1],
        "duplicate": b"{" + key + b":null," + tail,
        "unknown": b'{"unexpected_field":true,' + tail, "missing": other,
    }
