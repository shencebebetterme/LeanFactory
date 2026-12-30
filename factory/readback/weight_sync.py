"""Reconstruct the release timeline and both halves of each worker's tensor."""
from copy import deepcopy


def project(doc):
    return {k: deepcopy(doc[k]) for k in ("shape", "numTokens", "frames")}


def reconstruct(view):
    trace = deepcopy(view)
    for step in trace["frames"]:
        for worker in step["workers"]:
            for write in worker["writes"]:
                write["part"] = (write["part"],)
    return trace
