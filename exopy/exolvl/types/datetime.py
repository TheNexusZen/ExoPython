"""A nanosecond-precision UTC date time, mirroring ``chrono::DateTime<Utc>``.

The on-disk representation is the .NET ``DateTime`` binary format (100 ns ticks
since 0001-01-01, with the kind stored in the top two bits).  Python's
``datetime`` only has microsecond precision, so this wrapper keeps nanoseconds
to allow exact byte-for-byte round-tripping.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Union

from ..binary import Reader, Writer, read_i64, write_i64

_TICKS_AT_UNIX_EPOCH = 621_355_968_000_000_000
_TICK_MASK = 0x3FFF_FFFF_FFFF_FFFF
_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def _trunc_div(dividend: int, divisor: int) -> int:
    quotient = abs(dividend) // abs(divisor)
    return quotient if (dividend < 0) == (divisor < 0) else -quotient


def _round_division(dividend: int, divisor: int) -> int:
    quotient = _trunc_div(dividend, divisor)
    remainder = dividend - quotient * divisor
    double_remainder = remainder * 2
    if abs(double_remainder) >= abs(divisor):
        if (dividend < 0) == (divisor < 0):
            quotient += 1
        else:
            quotient -= 1
    return quotient


@dataclass(frozen=True)
class DateTime:
    """A UTC point in time stored as nanoseconds since the Unix epoch."""

    nanos: int = 0

    @classmethod
    def from_datetime(cls, value: datetime) -> "DateTime":
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        value = value.astimezone(timezone.utc)
        delta = value - _EPOCH
        nanos = (delta.days * 86_400 + delta.seconds) * 1_000_000_000
        nanos += delta.microseconds * 1000
        return cls(nanos)

    @classmethod
    def now(cls) -> "DateTime":
        return cls.from_datetime(datetime.now(timezone.utc))

    def to_datetime(self) -> datetime:
        seconds, remainder = divmod(self.nanos, 1_000_000_000)
        return _EPOCH + timedelta(seconds=seconds, microseconds=remainder // 1000)

    @property
    def datetime(self) -> datetime:
        return self.to_datetime()

    @classmethod
    def read(cls, r: Reader) -> "DateTime":
        raw = read_i64(r)
        kind = (raw & 0xFFFF_FFFF_FFFF_FFFF) >> 62
        if kind == 2:
            raise ValueError("local DateTime values are not supported")
        ticks = raw & _TICK_MASK
        return cls((ticks - _TICKS_AT_UNIX_EPOCH) * 100)

    def write(self, w: Writer) -> None:
        ticks = _round_division(self.nanos, 100) + _TICKS_AT_UNIX_EPOCH
        write_i64(w, ticks | (1 << 62))

    def __str__(self) -> str:
        return self.to_datetime().isoformat()


def read_datetime(r: Reader) -> DateTime:
    return DateTime.read(r)


def write_datetime(w: Writer, value: Union[DateTime, datetime]) -> None:
    if isinstance(value, datetime):
        value = DateTime.from_datetime(value)
    value.write(w)
