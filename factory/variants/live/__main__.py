"""Internal Python worker. Standard input comes from the pinned generators."""
from importlib import import_module
import json
from pathlib import Path
import sys

from .. import GENERATORS


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in GENERATORS or sys.argv[1] in {"custody", "receipt-window"}:
        raise SystemExit("Use python3 -m factory.variants.measure")
    label, folder = sys.argv[1:]
    module = import_module("." + label.replace("-", "_"), package=__package__)
    records = json.load(sys.stdin)
    snapshot = json.dumps(records, sort_keys=True)
    data = module.run(Path(folder), records)
    if json.dumps(records, sort_keys=True) != snapshot:
        raise ValueError(f"{label} measurement altered the inputs")
    print(json.dumps(data, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
