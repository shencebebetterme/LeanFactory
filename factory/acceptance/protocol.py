"""Typed projections from freshly produced case reports to the batch policy."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import re

from ..projects import Failure
from . import CODES, FIELDS, MAX_FACTS, PROJECTS


def encoded(value) -> bytes:
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, indent=2) + "\n").encode()


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def require(condition, message: str):
    if not condition:
        raise Failure(message)


def digest(value, *, prefix="") -> str:
    require(isinstance(value, str) and re.fullmatch(prefix + "[a-f0-9]{64}", value),
            "expected a 32-byte lower-case hexadecimal value")
    return value


def direction(value) -> str:
    require(isinstance(value, str) and value in PROJECTS, "unknown acceptance direction")
    return value


def label(value) -> str:
    require(isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}", value),
            "case id must be one ASCII path component of at most 64 characters")
    return value


def numeral(value: str) -> int:
    # Prefixing a 1 byte keeps all leading zeroes significant.
    return int.from_bytes(b"\x01" + value.encode(), "big")


def atom(value) -> str:
    require(isinstance(value, str) and value.isascii() and value.isprintable()
            and 0 < len(value) <= 256 and value == value.strip(), "invalid model or table identifier")
    return value


def natural(value, bits=256, *, minimum=0) -> int:
    require(type(value) is int and minimum <= value < 2**bits, f"expected uint{bits} >= {minimum}")
    return value


@dataclass(frozen=True)
class Fact:
    family: str
    fields: tuple

    def lean(self):
        # Only fixed constructors and decimal naturals enter Lean.
        if self.family == "credit":
            domain, nonce, chain, tx, index = self.fields
            return f".credit {domain} {int(nonce, 16)} {chain} {int(tx, 16)} {index}"
        name, epoch, which, value = self.fields
        kind = "release" if self.family == "rollout" else "snapshot"
        if self.family == "iceberg":
            which = int(which, 16)
        return f".{kind} {numeral(name)} {epoch} {which} {int(value, 16)}"

    def entries(self):
        if self.family == "credit":
            domain, nonce, chain, tx, index = self.fields
            yield "nonce", (domain, nonce), None
            yield "transfer", (chain, tx, index), None
        else:
            yield self.family, self.fields[:-1], self.fields[-1]


def fact(family: str, row) -> Fact:
    require(type(row) is dict, "expected an object for each fact")
    if family == "rollout":
        require(row.keys() == {"model", "layer", "version", "weightsSHA256"}, "unexpected release fields")
        fields = (atom(row["model"]), natural(row["layer"]), natural(row["version"]),
                  digest(row["weightsSHA256"]))
    elif family == "iceberg":
        require(row.keys() == {"table", "snapshot", "querySHA256", "rowsSHA256"}, "unexpected snapshot fields")
        fields = (atom(row["table"]), natural(row["snapshot"]), digest(row["querySHA256"]),
                  digest(row["rowsSHA256"]))
    else:
        require(family == "credit" and row.keys() == {"sourceDomain", "nonce", "chainId", "transactionHash",
                                                     "logIndex"}, "unexpected credit fields")
        fields = (natural(row["sourceDomain"], 32), digest(row["nonce"], prefix="0x"),
                  natural(row["chainId"], minimum=1), digest(row["transactionHash"], prefix="0x"),
                  natural(row["logIndex"]))
    return Fact(family, fields)


@dataclass(frozen=True)
class Requirement:
    name: str
    family: str
    input_sha: str

    def export(self):
        return {"id": self.name, "direction": self.family, "inputSHA256": self.input_sha}

    def lean(self):
        return f"⟨{numeral(label(self.name))}, .{direction(self.family)}, {int(digest(self.input_sha), 16)}⟩"


@dataclass(frozen=True)
class Observation:
    req: Requirement
    digest: str
    status: str
    facts: tuple[Fact, ...]

    def lean(self):
        require(self.status in CODES, "invalid local outcome")
        rows = ",\n      ".join(f.lean() for f in self.facts)
        return f"⟨{self.req.lean()}, {int(digest(self.digest), 16)}, .{self.status},\n     [{rows}]⟩"


def observe(req: Requirement, doc: dict, code: int, files: dict) -> Observation:
    require(type(doc) is dict and type(doc.get("schema")) is int and doc["schema"] == 1
            and doc.get("direction") == req.family and isinstance(doc.get("status"), str)
            and doc["status"] in CODES and type(code) is int and CODES[doc["status"]] == code,
            "case result does not match its direction, schema or exit code")
    summary = doc.get("summary")
    require(isinstance(summary, str) and 0 < len(summary.strip()) <= 4096 and summary.isprintable()
            and type(doc.get("details")) is dict, "missing case explanation or details")
    proofs = doc.get("proofs")
    require(type(proofs) is list and (code == 3 or proofs)
            and all(isinstance(p, str) and p.endswith(".lean") and p in files
                    and files[p]["bytes"] > 0 for p in proofs)
            and len(set(proofs)) == len(proofs), "missing or invalid list of checked Lean sources")
    field = FIELDS[req.family]
    require(not (set(FIELDS.values()) - {field}) & doc.keys(), "foreign facts in case report")
    items = doc.get(field, [])
    require(type(items) is list and len(items) <= MAX_FACTS and (code != 0 or items),
            "accepted case needs nonempty bounded business facts")
    # Unresolved and failed cases never supply reusable or payable facts.
    facts = tuple(fact(req.family, row) for row in items) if code == 0 else ()
    return Observation(req, sha(encoded(files)), doc["status"], facts)


def evaluate(plan: list[Requirement], obs: list[Observation]):
    require(plan and len({p.name for p in plan}) == len(plan) and [o.req for o in obs] == plan,
            "incomplete, duplicated or reordered observations")
    require(sum(len(o.facts) for o in obs) <= MAX_FACTS, f"limit of {MAX_FACTS} claims per review")
    seen, conflicts, offset = {}, [], 0
    for case in obs:
        for index, row in enumerate(case.facts):
            for kind, key, value in row.entries():
                here = {"id": case.req.name, "index": index, "value": value, "offset": offset}
                offset += 1
                prior = seen.setdefault((kind, key), here)
                if prior is not here and (value is None or prior["value"] != value):
                    conflicts.append({"kind": kind, "key": list(key), "first": prior, "again": here})
    states = {o.status for o in obs}
    if conflicts or "refuted" in states:
        return "refuted", conflicts
    return ("pending" if "pending" in states else "accepted"), conflicts
