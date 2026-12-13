"""The dynamic types used by the NovaScript expression system."""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar, Dict

from ..binary import Reader, Writer, read_i32, write_i32
from ._schema import DYNAMIC_TYPE_NAMES, DYNAMIC_TYPE_VALUES


@dataclass(frozen=True)
class DynamicType:
    """A NovaScript dynamic type.

    Unknown values are preserved as-is so that they can be written back
    unchanged.
    """

    value: int

    NAMES: ClassVar[Dict[int, str]] = DYNAMIC_TYPE_NAMES
    VALUES: ClassVar[Dict[str, int]] = DYNAMIC_TYPE_VALUES

    @property
    def name(self) -> str:
        return self.NAMES.get(self.value, f"Unknown({self.value})")

    @classmethod
    def from_name(cls, name: str) -> "DynamicType":
        return cls(cls.VALUES[name])

    @classmethod
    def read(cls, r: Reader) -> "DynamicType":
        return cls(read_i32(r))

    def write(self, w: Writer) -> None:
        write_i32(w, self.value)

    def __repr__(self) -> str:
        return f"DynamicType.{self.name}"


for _name, _value in DYNAMIC_TYPE_VALUES.items():
    setattr(DynamicType, _name, DynamicType(_value))
