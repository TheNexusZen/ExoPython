"""Compatibility layer over the faithful ``exolvl`` binary primitives.

ExoPython historically exposed ``BinaryWriter``/``BinaryReader`` classes.  They
now delegate every primitive to :mod:`exopy.exolvl.binary`, so the Rust port is
the single implementation of the wire format.  The wrappers also implement the
small ``read_exact``/``write`` protocol the port's type classes expect, which
lets those classes read from and write to ExoPython objects directly.
"""

from __future__ import annotations

import time

from .exolvl.binary import (
    Reader as _Reader,
    Writer as _Writer,
    read_bool,
    read_bytes,
    read_f32,
    read_i32,
    read_i64,
    read_option,
    read_string,
    read_u8,
    read_varint,
    read_vec,
    write_bool,
    write_bytes,
    write_f32,
    write_i32,
    write_i64,
    write_option,
    write_string,
    write_u8,
    write_varint,
    write_vec,
)

_CS_EPOCH_TICKS = 621355968000000000
_CS_KIND_UTC = 1 << 62


def now_cs_ticks() -> int:
    """Return the current UTC timestamp as C# ``DateTime.ToBinary()`` ticks."""
    ticks = int(time.time() * 10_000_000) + _CS_EPOCH_TICKS
    return ticks | _CS_KIND_UTC


def parse_color(rgba):
    if isinstance(rgba, str):
        h = rgba.lstrip("#")
        if len(h) == 6:
            return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0, 1.0)
        if len(h) == 8:
            return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0, int(h[6:8], 16) / 255.0)
        raise ValueError(f"Invalid hex color: {rgba}")
    if len(rgba) == 3:
        return (float(rgba[0]), float(rgba[1]), float(rgba[2]), 1.0)
    return tuple(float(x) for x in rgba[:4])


def rgba_to_hex(rgba) -> str:
    r, g, b, a = [max(0, min(255, int(round(c * 255)))) for c in rgba]
    return f"#{r:02X}{g:02X}{b:02X}" if a == 255 else f"#{r:02X}{g:02X}{b:02X}{a:02X}"


class BinaryWriter:
    """Writer backed by :class:`exopy.exolvl.binary.Writer`."""

    def __init__(self):
        self._w = _Writer()

    # -- port protocol -------------------------------------------------
    def write(self, data: bytes) -> None:
        self._w.write(data)

    def getvalue(self) -> bytes:
        return self._w.getvalue()

    # -- legacy ExoPython API -----------------------------------------
    def write_raw(self, b: bytes):
        self._w.write(b)

    def write_u8(self, v: int):
        write_u8(self._w, v)

    def write_bool(self, v: bool):
        write_bool(self._w, v)

    def write_i32(self, v: int):
        write_i32(self._w, v)

    def write_i64(self, v: int):
        write_i64(self._w, v)

    def write_f32(self, v: float):
        write_f32(self._w, v)

    def write_varint(self, v: int):
        write_varint(self._w, v)

    def write_str(self, s: str):
        write_string(self._w, str(s))

    def write_bytes(self, b: bytes):
        write_bytes(self._w, b)

    def write_vec2(self, vec):
        write_f32(self._w, vec[0])
        write_f32(self._w, vec[1])

    def write_color(self, rgba):
        for c in parse_color(rgba):
            write_f32(self._w, c)

    def write_datetime_now(self):
        write_i64(self._w, now_cs_ticks())

    def write_vec(self, items, fn):
        items = list(items)
        write_i32(self._w, len(items))
        for item in items:
            fn(item)

    def write_option(self, val, fn):
        write_bool(self._w, val is not None)
        if val is not None:
            fn(val)

    def to_bytes(self) -> bytes:
        return self._w.getvalue()


class BinaryReader:
    """Reader backed by :class:`exopy.exolvl.binary.Reader`."""

    def __init__(self, b: bytes):
        self.b = bytes(b)
        self._r = _Reader(self.b)

    # -- port protocol -------------------------------------------------
    def read_exact(self, n: int) -> bytes:
        return self._r.read_exact(n)

    @property
    def pos(self) -> int:
        return self._r.pos

    @property
    def i(self) -> int:
        return self._r.pos

    # -- legacy ExoPython API -----------------------------------------
    def raw(self, n: int) -> bytes:
        return self._r.read_exact(n)

    def u8(self) -> int:
        return read_u8(self._r)

    def bool(self) -> bool:
        return read_bool(self._r)

    def i32(self) -> int:
        return read_i32(self._r)

    def i64(self) -> int:
        return read_i64(self._r)

    def f32(self) -> float:
        return round(read_f32(self._r), 4)

    def vec2(self):
        return (self.f32(), self.f32())

    def color(self):
        return tuple(read_f32(self._r) for _ in range(4))

    def varint(self) -> int:
        return read_varint(self._r)

    def string(self) -> str:
        return read_string(self._r)

    def bytes_vec(self) -> bytes:
        return read_bytes(self._r)

    def vec(self, fn):
        return read_vec(self._r, lambda _r: fn())

    def option(self, fn):
        return read_option(self._r, lambda _r: fn())
