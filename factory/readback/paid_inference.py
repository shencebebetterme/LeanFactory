"""Recover every paid inference field, including transfer parties and the streamed bodies."""
from copy import deepcopy


def terms(row):
    return dict(chain=row["chain"], asset=int(row["asset"], 16), payer=int(row["payer"], 16),
                merchant=int(row["merchant"], 16), amount=row["amount"])


def project(doc):
    view = deepcopy({name: doc[name] for name in
                     ("terms", "centers", "intents", "attempts", "charges", "runs", "jobs", "collected")})
    view["terms"] = terms(view["terms"])
    for a in view["attempts"]:
        a["auth"]["terms"] = terms(a["auth"]["terms"])
    for c in view["charges"]:
        c["terms"] = terms(c["terms"])
    return view


def reconstruct(view):
    return deepcopy(view)
