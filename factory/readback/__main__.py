"""Compare compiled Lean records with independent projections of pinned JSON. Use a fresh output directory."""

import sys

from ..experiment_cli import experiment_cli
from . import MODELS
from .runner import run


def summarize(item):
    return f"{len(item['inputs'])} inputs, {item['equalities']} equalities, {item['separations']} pairwise distinctions"


def main():
    return experiment_cli("readback", __doc__, MODELS, run, summarize)


if __name__ == "__main__":
    sys.exit(main())
