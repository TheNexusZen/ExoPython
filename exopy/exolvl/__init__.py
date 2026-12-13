"""A library for reading and writing Exoracer level files.

This is a Python port of the Rust ``exolvl`` crate.  The binary format is
preserved exactly, so files can be read, modified and written back without
changing any of the bytes the library does not understand.

Typical usage::

    from exopython import exolvl

    level = exolvl.load("level.exolvl")   # decompresses gzip automatically
    print(level.level_data.level_name)
    exolvl.save("copy.exolvl", level)

For raw (already decompressed) bytes use :func:`loads` and :func:`dumps`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Union

from . import error, gzip, types
from .binary import Reader, Writer
from .error import Error
from .types import *  # noqa: F401,F403
from .types.exolvl import Exolvl

__version__ = "0.12.0"


def loads(data: bytes) -> Exolvl:
    """Parse a level from decompressed bytes."""
    return Exolvl.read(Reader(data))


def dumps(level: Exolvl) -> bytes:
    """Serialize a level to decompressed bytes."""
    writer = Writer()
    level.write(writer)
    return writer.getvalue()


def _read_file(path: Union[str, Path]) -> bytes:
    return Path(path).read_bytes()


def load(path: Union[str, Path]) -> Exolvl:
    """Read a level from ``path``, decompressing it when it is gzipped."""
    data = _read_file(path)
    if data[:2] == b"\x1f\x8b":
        data = gzip.extract(data)
    return loads(data)


def save(path: Union[str, Path], level: Exolvl, compress: bool = True) -> None:
    """Write ``level`` to ``path``, gzip-compressing it by default."""
    data = dumps(level)
    if compress:
        data = gzip.compress(data)
    Path(path).write_bytes(data)


__all__ = [
    "Error",
    "Exolvl",
    "Reader",
    "Writer",
    "dumps",
    "error",
    "gzip",
    "load",
    "loads",
    "save",
    "types",
]
