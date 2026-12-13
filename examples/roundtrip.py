#!/usr/bin/env python3
"""Round-trip check: read each level, write it back and compare the bytes.

The argument may be a single ``.exolvl`` file or a folder (default: ``samples``).
The comparison is made on the decompressed bytes, so gzip settings do not
matter.

Usage:
    python examples/roundtrip.py samples
    python examples/roundtrip.py samples/allactions.exolvl
"""

from __future__ import annotations

import sys
from pathlib import Path

from exopython import exolvl


def hexdump(data: bytes) -> str:
    return " ".join(f"{byte:02x}" for byte in data)


def check(path: Path) -> bool:
    name = str(path)
    try:
        raw = path.read_bytes()
    except OSError as exc:
        print(f"FAIL  {name}: cannot read file: {exc}")
        return False

    try:
        in_bytes = exolvl.gzip.extract(raw)
    except exolvl.Error as exc:
        print(f"FAIL  {name}: cannot decompress: {exc}")
        return False

    try:
        level = exolvl.loads(in_bytes)
    except exolvl.Error as exc:
        print(f"FAIL  {name}: read error: {exc}")
        return False

    try:
        out_bytes = exolvl.dumps(level)
    except exolvl.Error as exc:
        print(f"FAIL  {name}: write error: {exc}")
        return False

    if in_bytes == out_bytes:
        print(f"OK    {name} ({len(in_bytes)} bytes)")
        return True

    print(f"DIFF  {name}: original {len(in_bytes)} bytes, written {len(out_bytes)} bytes")
    first = next(
        (i for i, (a, b) in enumerate(zip(in_bytes, out_bytes)) if a != b),
        min(len(in_bytes), len(out_bytes)),
    )
    start = max(0, first - 8)
    print(f"      first difference at byte {first} (starting 8 bytes earlier)")
    print(f"      original: {hexdump(in_bytes[start:first + 24])}")
    print(f"      written : {hexdump(out_bytes[start:first + 24])}")
    return False


def main() -> None:
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "samples")
    if target.is_dir():
        files = sorted(p for p in target.iterdir() if p.suffix == ".exolvl")
    else:
        files = [target]

    passed = sum(1 for path in files if check(path))
    print()
    print(f"{passed} of {len(files)} files round-tripped byte for byte.")


if __name__ == "__main__":
    main()
