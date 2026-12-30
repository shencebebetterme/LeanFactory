"""Read usage fields from stream responses and the provider statement."""
from copy import deepcopy


def project(doc):
    trace = {k: deepcopy(doc[k]) for k in ("retail", "provider", "attempts", "statement", "ledger")}
    for row in trace["attempts"] + trace["statement"]:
        u = row["usage"]
        if u is not None:
            row["usage"] = dict(prompt=u["prompt_tokens"], cached=u["prompt_tokens_details"]["cached_tokens"],
                                completion=u["completion_tokens"], total=u["total_tokens"])
    return trace


def reconstruct(view):
    trace = deepcopy(view)
    for a in trace["attempts"]:
        if a["usage"] is not None:
            a["usage"] = ("some", a["usage"])
    return trace
