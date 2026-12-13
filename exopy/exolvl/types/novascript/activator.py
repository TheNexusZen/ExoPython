"""A NovaScript activator."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List

from ...binary import Reader, Writer, read_i32, read_vec, write_i32, write_vec
from .nova_value import NovaValue


@dataclass
class Activator:
    """An activation condition for a NovaScript."""

    activator_type: int
    parameters: List[NovaValue]

    @classmethod
    def read(cls, r: Reader) -> "Activator":
        return cls(
            activator_type=read_i32(r),
            parameters=read_vec(r, NovaValue.read),
        )

    def write(self, w: Writer) -> None:
        write_i32(w, self.activator_type)
        write_vec(w, self.parameters, lambda w, v: v.write(w))
