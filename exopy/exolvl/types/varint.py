"""An unsigned LEB128 integer."""

from __future__ import annotations

from dataclasses import dataclass

from ..binary import Reader, Writer, read_varint, write_varint


@dataclass(frozen=True)
class Varint:
    """An unsigned LEB128 encoded integer."""

    value: int = 0

    @classmethod
    def read(cls, r: Reader) -> "Varint":
        return cls(read_varint(r))

    def write(self, w: Writer) -> None:
        write_varint(w, self.value)
