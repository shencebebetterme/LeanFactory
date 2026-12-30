"""Export independent merchant and bridge records using the LF_PG_SERVICE connection."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from factory.projects import Failure
from .package import export
from .records import Invalid


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # A pasted DSN is an invalid option. Never echo its contents.
        self.print_usage(sys.stderr)
        self.exit(2, "Invalid arguments. Use --help and configure LF_PG_SERVICE separately.\n")


def main(argv=None):
    parser = Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--batch", required=True, help="registered batch identifier")
    parser.add_argument("--out", type=Path, required=True, help="new directory, outside the input")
    parser.add_argument("--evidence", type=Path, help="independent RPC files for a full credit case")
    args = parser.parse_args(argv)
    try:
        result = export(args.batch, args.out, args.evidence)
    except Invalid as error:
        print("export failed:", error, file=sys.stderr)
        return 2
    except (Failure, OSError, ValueError, TypeError, LookupError, AttributeError, ArithmeticError, RuntimeError):
        print("export failed: invalid evidence, file location or data format", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
