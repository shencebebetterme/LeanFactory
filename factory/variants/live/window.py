"""Run the window variants on XLA CPU and the StableHLO interpreter from a trusted checkout."""

from functools import cache
from itertools import product
from pathlib import Path
import sys

from ..window import _addresses


def run(project: Path, records: dict[str, dict]) -> dict:
    sys.path.insert(0, str(project / "tools"))
    from capture_window import compile_cpu, interpret, lower
    from window_ir import recognize
    import numpy as np

    @cache
    def build(shapes, policy):
        # Only freshly lowered JAX code reaches either engine.
        module = lower(*shapes, policy)
        return module, compile_cpu(module)

    def observe(program, args, origins, label):
        module, execute = program
        cpu, ref = execute(*args), interpret(module, *args)
        values = np.concatenate([x.ravel() for x in args[:2]])
        outputs = {}
        for port, a, b in zip(("cache", "view"), cpu, ref, strict=True):
            np.testing.assert_array_equal(a, b, strict=True, err_msg=f"{label} {port}")
            np.testing.assert_array_equal(a, values[origins[port]], strict=True, err_msg=f"{label} {port}")
            outputs[port] = a.tolist()
        return outputs

    results = {}
    for tag, doc in records.items():
        x, y = (np.array(doc[key], dtype=np.int32) for key in ("original", "patch"))
        labels = np.arange(x.size + y.size, dtype=np.int32)
        inputs = {"words": (x, y),
                  "probe": (labels[:x.size].reshape(x.shape), labels[x.size:].reshape(y.shape))}
        shapes = x.shape, y.shape, np.shape(doc["source"]["words"]["view"])
        policy = recognize(doc["source"]["stablehlo"], doc["target"]["stablehlo"], *shapes)
        programs = {"source": build(shapes, None), "target": build(shapes, policy)}
        for side, (module, _) in programs.items():
            if module != doc[side]["stablehlo"]:
                raise ValueError(f"{tag} {side} graph changed during lowering")

        unsafe = masked = tuples = comparisons = 0
        measured = False
        for starts in product(*(range(lo, hi + 1) for lo, hi in doc["intervals"])):
            tuples += 1
            scalars = [np.array(i, dtype=np.int32) for i in starts]
            outputs = {}
            recorded = list(starts) == doc["starts"]
            measured |= recorded
            for side, program in programs.items():
                origins = _addresses(doc, side, starts)
                outputs[side] = {}
                for kind, operands in inputs.items():
                    label = f"{tag} {starts} {side} {kind}"
                    result = observe(program, (*operands, *scalars), origins, label)
                    if recorded and result != doc[side][kind]:
                        raise ValueError(f"{label} disagrees with the derived record")
                    comparisons += 1
                    outputs[side][kind] = result
            if outputs["source"]["probe"] != outputs["target"]["probe"]:
                unsafe += 1
                masked += outputs["source"]["words"] == outputs["target"]["words"]

        if not measured:
            raise ValueError(f"{tag} missed the recorded call")
        results[tag] = {"differentOrigins": unsafe, "maskedByWords": masked,
                        "startTuples": tuples, "comparisons": comparisons}
    if build.cache_info().currsize != 4:
        raise ValueError("expected four lowered graphs")
    return results
