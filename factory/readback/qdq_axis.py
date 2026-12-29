"""Read the typed QDQ trace from an admitted per-axis recording.

The format, runtime versions, ONNX texts and file digest are external to
the trace. Assume the two graph texts describe the supplied plan.
"""

from copy import deepcopy


def project(doc: dict) -> dict:
    if doc["format"] != "onnx-qdq-axis-v1":
        raise ValueError("unexpected qdq-axis input format")

    return {key: deepcopy(doc[key]) for key in ("plan", "calibration", "probe")}


def reconstruct(value: dict) -> dict:
    def quantizer(q):
        # Preserve omission, explicit zero and signed axes separately.
        axis = None if q["axis"] is None else ("some", q["axis"])
        return {"axis": axis, "steps": list(q["steps"]), "zeros": list(q["zeros"])}

    def frame(observed):
        return [(None, q, dq) for q, dq in zip(observed["q"], observed["dq"], strict=True)]

    def readings(side):
        return {"reference": frame(side["reference"]),
                "disabled": frame(side["ORT_DISABLE_ALL"]),
                "enabled": frame(side["ORT_ENABLE_ALL"])}

    def run(r):
        return {"input": list(r["input"]),
                "source": readings(r["source"]), "target": readings(r["target"])}

    plan = value["plan"]
    return {
        "plan": {"layout": {"shape": list(plan["shape"]), "perm": list(plan["perm"])},
                 "source": quantizer(plan["source"]), "target": quantizer(plan["target"])},
        "calibration": run(value["calibration"]),
        "probe": run(value["probe"]),
    }
