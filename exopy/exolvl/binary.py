"""Low level readers and writers for the exolvl binary format.

The Rust library expresses these as ``Read``/``Write`` trait impls.  In Python
every type exposes a ``read(reader)`` classmethod and a ``write(writer)`` method,
and the helpers below implement the primitives they build on.
"""

from __future__ import annotations

import io
import struct
import uuid
from datetime import timedelta
from typing import Any, BinaryIO, Callable, Iterable, List, Optional, TypeVar

from .error import Io

T = TypeVar("T")

_U32_MAX = (1 << 64) - 1


class Reader:
    """A small wrapper around a binary stream used by all ``read`` methods."""

    def __init__(self, source: Any) -> None:
        if isinstance(source, (bytes, bytearray, memoryview)):
            self._stream: BinaryIO = io.BytesIO(bytes(source))
        else:
            self._stream = source

    def read_exact(self, n: int) -> bytes:
        data = self._stream.read(n)
        if len(data) != n:
            raise Io(f"unexpected end of file: wanted {n} bytes, got {len(data)}")
        return data

    @property
    def pos(self) -> int:
        return self._stream.tell()


class Writer:
    """A small wrapper around a binary stream used by all ``write`` methods."""

    def __init__(self, stream: Optional[BinaryIO] = None) -> None:
        self._stream: BinaryIO = stream if stream is not None else io.BytesIO()

    def write(self, data: bytes) -> None:
        self._stream.write(data)

    def getvalue(self) -> bytes:
        if isinstance(self._stream, io.BytesIO):
            return self._stream.getvalue()
        raise TypeError("underlying stream is not a BytesIO")


def read_u8(r: Reader) -> int:
    return r.read_exact(1)[0]


def write_u8(w: Writer, value: int) -> None:
    w.write(bytes((value & 0xFF,)))


def read_bool(r: Reader) -> bool:
    return read_u8(r) != 0


def write_bool(w: Writer, value: bool) -> None:
    write_u8(w, 1 if value else 0)


def read_i32(r: Reader) -> int:
    return struct.unpack("<i", r.read_exact(4))[0]


def write_i32(w: Writer, value: int) -> None:
    w.write(struct.pack("<i", value))


def read_u32(r: Reader) -> int:
    return struct.unpack("<I", r.read_exact(4))[0]


def write_u32(w: Writer, value: int) -> None:
    w.write(struct.pack("<I", value))


def read_i64(r: Reader) -> int:
    return struct.unpack("<q", r.read_exact(8))[0]


def write_i64(w: Writer, value: int) -> None:
    w.write(struct.pack("<q", value))


def read_f32(r: Reader) -> float:
    return struct.unpack("<f", r.read_exact(4))[0]


def write_f32(w: Writer, value: float) -> None:
    w.write(struct.pack("<f", value))


def read_varint(r: Reader) -> int:
    """Read an unsigned LEB128 integer (``leb128::read::unsigned``)."""
    result = 0
    shift = 0
    while True:
        byte = read_u8(r)
        result |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return result & _U32_MAX
        shift += 7


def write_varint(w: Writer, value: int) -> None:
    """Write an unsigned LEB128 integer (``leb128::write::unsigned``)."""
    value &= _U32_MAX
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            w.write(bytes((byte | 0x80,)))
        else:
            w.write(bytes((byte,)))
            return


def read_string(r: Reader) -> str:
    length = read_varint(r)
    # The Rust code reads one byte per character and maps it to a ``char``.
    return "".join(chr(b) for b in r.read_exact(length))


def write_string(w: Writer, value: str) -> None:
    # ``String::len`` is the UTF-8 byte length while the loop writes one byte per
    # ``char``.  Mirror that behaviour exactly (this matches Rust for ASCII).
    write_varint(w, len(value.encode("utf-8")))
    for char in value:
        w.write(bytes((ord(char) & 0xFF,)))


def read_bytes(r: Reader) -> bytes:
    length = read_i32(r)
    if length < 0:
        raise Io(f"negative byte length: {length}")
    return r.read_exact(length)


def write_bytes(w: Writer, value: bytes) -> None:
    write_i32(w, len(value))
    w.write(bytes(value))


def read_uuid(r: Reader) -> uuid.UUID:
    return uuid.UUID(read_string(r))


def write_uuid(w: Writer, value: uuid.UUID) -> None:
    write_string(w, str(value))


def read_duration(r: Reader) -> timedelta:
    return timedelta(milliseconds=read_i64(r))


def write_duration(w: Writer, value: timedelta) -> None:
    milliseconds = (
        value.days * 86_400_000
        + value.seconds * 1000
        + value.microseconds // 1000
    )
    write_i64(w, milliseconds)


def read_vec(r: Reader, item_read: Callable[[Reader], T]) -> List[T]:
    length = read_i32(r)
    if length < 0:
        raise Io(f"negative vector length: {length}")
    return [item_read(r) for _ in range(length)]


def write_vec(w: Writer, items: Iterable[T], item_write: Callable[[Writer, T], None]) -> None:
    items = list(items)
    write_i32(w, len(items))
    for item in items:
        item_write(w, item)


def read_option(r: Reader, item_read: Callable[[Reader], T]) -> Optional[T]:
    if read_bool(r):
        return item_read(r)
    return None


def write_option(
    w: Writer, value: Optional[T], item_write: Callable[[Writer, T], None]
) -> None:
    write_bool(w, value is not None)
    if value is not None:
        item_write(w, value)


def read_array(r: Reader, length: int, item_read: Callable[[Reader], T]) -> List[T]:
    return [item_read(r) for _ in range(length)]


def write_array(w: Writer, items: Iterable[T], item_write: Callable[[Writer, T], None]) -> None:
    for item in items:
        item_write(w, item)
