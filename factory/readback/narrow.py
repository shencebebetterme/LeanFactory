"""Read finite MXFP4 operands and IEEE words as exact unsigned integers.

Assume the admitted widths and lane order. Version, hexadecimal spelling
and the separate file digest are external to the typed record.
"""


def project(doc: dict) -> dict:
    if type(doc["version"]) is not int or doc["version"] != 1:
        raise ValueError("unexpected narrow input format")

    def operand(side):
        # Each digit is one lane, including leading zero and negative zero.
        return {"scale": side["scale"], "codes": [int(c, 16) for c in side["codes"]]}

    return {
        "blocks": [{"left": operand(b["left"]), "right": operand(b["right"]),
                    "word": int(b["word"], 16)} for b in doc["blocks"]],
        "accumulator": int(doc["accumulator"], 16),
        "output": int(doc["output"], 16),
        "comparison": int(doc["comparison"], 16),
    }


def reconstruct(value: dict) -> dict:
    def operand(side):
        return {"scale": side["scale"], "codes": list(side["codes"]), "valid": ("@decide",)}

    return {
        "blocks": [{"left": operand(b["left"]), "right": operand(b["right"]),
                    "word": b["word"]} for b in value["blocks"]],
        "accumulator": value["accumulator"],
        "output": value["output"],
        "comparison": value["comparison"],
    }
