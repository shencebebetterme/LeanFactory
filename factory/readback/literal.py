"""Render only closed data. No input can supply Lean source, proofs or field syntax."""

import re


def _name(name: str):
    if type(name) is not str or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]*", name):
        raise ValueError("expected a field or constructor name")
    return "«" + name + "»"


def literal(term):
    """Records use dictionaries. (tag, *args) means a constructor, (None, *args) an anonymous tuple."""
    if type(term) is dict and term:
        fields = (_name(k) + " := " + literal(v) for k, v in term.items())
        return "{ " + ", ".join(fields) + " }"
    if type(term) is tuple and term:
        tag, *args = term
        # Some pinned models use proof fields, finite vectors and exact rational entries.
        if tag == "@decide" and not args:
            return "(of_decide_eq_true rfl)"
        if tag == "@rat" and len(args) == 2 and all(type(v) is int for v in args) and args[1] > 0:
            return f"(mkRat {literal(args[0])} {literal(args[1])})"
        if len(args) == 1 and type(args[0]) is list:
            if tag == "@get":
                return "(Vector.get #v" + literal(args[0]) + ")"
            if tag == "@vec":
                return "(Lora.vecOf #v" + literal(args[0]) + ")"
            if tag == "@mat" and all(type(row) is list for row in args[0]):
                return "(Lora.matOf #v[" + ", ".join("#v" + literal(row) for row in args[0]) + "])"
        if tag is None and args:
            return "⟨" + ", ".join(map(literal, args)) + "⟩"
        return "(." + _name(tag) + "".join(" " + literal(a) for a in args) + ")"
    if type(term) is list:
        return "[" + ", ".join(map(literal, term)) + "]"
    if term is None:
        return "none"
    if type(term) is bool:
        return "true" if term else "false"
    if type(term) is int:
        value = hex(abs(term)) if term.bit_length() > 4096 else str(abs(term))
        return value if term >= 0 else f"(-{value})"
    if type(term) is str and re.fullmatch(r"[A-Za-z0-9_ ./:+=-]*", term):
        return '"' + term + '"'
    raise ValueError("unexpected literal in a readback record")


def _different(a, b, obj: str, depth: int):
    """Find a distinguishing projection. This is a hint only. Lean must prove the inequality."""
    if a is None or b is None:
        return obj + ".isSome"
    if type(a) is not type(b):
        raise ValueError("inconsistent projected types")
    if type(a) is dict:
        if a.keys() != b.keys():
            raise ValueError("inconsistent fields")
        for k in a:
            if a[k] != b[k]:
                return _different(a[k], b[k], obj + "." + _name(k), depth)
    var = f"v{depth}"
    if type(a) is list:
        if len(a) != len(b):
            return obj + ".length"
        for i, (x, y) in enumerate(zip(a, b, strict=True)):
            if x != y:
                inner = _different(x, y, var, depth + 1)
                return f"({obj}[{i}]?).map (fun {var} => {inner})"
    if type(a) is tuple and a[0] == b[0]:
        if a[0] == "some":
            inner = _different(a[1], b[1], var, depth + 1)
            return f"{obj}.map (fun {var} => {inner})"
        if a[0] is None and len(a) == len(b) == 3:
            i = 1 if a[1] != b[1] else 2
            return _different(a[i], b[i], f"{obj}.{i}", depth)
    return obj


def distinguish(a, b) -> str:
    if a == b:
        raise ValueError("the records have the same projection")
    return "fun v => " + _different(a, b, "v", 1)
