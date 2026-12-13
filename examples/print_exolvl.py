#!/usr/bin/env python3
"""Print the parsed contents of an ``.exolvl`` file.

Usage:
    python examples/print_exolvl.py level.exolvl
"""

from __future__ import annotations

import sys
from pprint import pprint

from exopython import exolvl


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("No filename given")
    pprint(exolvl.load(sys.argv[1]), width=120)


if __name__ == "__main__":
    main()
