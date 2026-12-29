"""The validated schema tag is external to the single-channel Q16 record."""

from copy import deepcopy


def project(doc: dict) -> dict:
    if doc["schema"] != "batchnorm1d-f64-cpu-q16-v1":
        raise ValueError("unexpected batchnorm input format")

    record = deepcopy(doc)
    del record["schema"]
    return record


def reconstruct(value: dict) -> dict:
    record = deepcopy(value)
    # A fixed zero weight differs from cumulative averaging.
    if record["momentum"] is not None:
        record["momentum"] = ("some", record["momentum"])

    def snapshot(state):
        return dict(batches=state["num_batches_tracked"], mean=state["running_mean"],
                    variance=state["running_var"])

    for key in ("initial", "frozen"):
        record[key] = snapshot(value[key])
    record["steps"] = [dict(step, after=snapshot(step["after"])) for step in record["steps"]]
    return record
