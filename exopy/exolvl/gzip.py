"""Helpers for the gzip compression used by regular ``.exolvl`` files."""

from __future__ import annotations

import gzip as _gzip

from .error import Io


def extract(data: bytes) -> bytes:
    """Decompress gzip ``data``.

    Regular ``.exolvl`` files are compressed by the game, so this is usually
    needed before parsing.
    """
    try:
        return _gzip.decompress(data)
    except OSError as exc:
        raise Io(str(exc)) from exc


def compress(data: bytes) -> bytes:
    """Compress ``data`` using gzip."""
    try:
        return _gzip.compress(data)
    except OSError as exc:
        raise Io(str(exc)) from exc
