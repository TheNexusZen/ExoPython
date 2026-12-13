"""The static types used by NovaScript parameters and variables."""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar, Dict

from ...binary import Reader, Writer, read_i32, write_i32
from .._schema import STATIC_TYPE_NAMES, STATIC_TYPE_VALUES


@dataclass(frozen=True)
class StaticType:
    """A NovaScript static type. Unknown values are preserved."""

    value: int

    NAMES: ClassVar[Dict[int, str]] = STATIC_TYPE_NAMES
    VALUES: ClassVar[Dict[str, int]] = STATIC_TYPE_VALUES

    @property
    def name(self) -> str:
        return self.NAMES.get(self.value, f"Unknown({self.value})")

    @classmethod
    def from_name(cls, name: str) -> "StaticType":
        return cls(cls.VALUES[name])

    @classmethod
    def read(cls, r: Reader) -> "StaticType":
        return cls(read_i32(r))

    def write(self, w: Writer) -> None:
        write_i32(w, self.value)

    def __repr__(self) -> str:
        return f"StaticType.{self.name}"


for _name, _value in STATIC_TYPE_VALUES.items():
    setattr(StaticType, _name, StaticType(_value))
