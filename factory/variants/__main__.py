"""Check controlled changes to eight pinned commands. Use a fresh output directory."""

import sys

from ..experiment_cli import experiment_cli
from . import GENERATORS
from .runner import run


def summarize(item):
    cases = item["variants"]
    remains = sum(v["exit"] == 1 and v["resultHolds"] for v in cases)
    return (f"{len(cases)} variants, {item['wrongBodies']} mismatched bodies rejected, "
            f"original result holds for {remains} of the four refusals")


def main():
    return experiment_cli("variants", __doc__, GENERATORS, run, summarize)


if __name__ == "__main__":
    sys.exit(main())
