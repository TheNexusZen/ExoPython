"""A call to a NovaScript function."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List

from ..binary import Reader, Writer, read_i32, read_vec, write_i32, write_vec
from .ids import ParameterId
from .novascript.nova_value import NovaValue


@dataclass
class FunctionCall:
    """A call to a script function, with arguments for each parameter."""

    id: int
    parameters: List["CallParameter"]

    @classmethod
    def read(cls, r: Reader) -> "FunctionCall":
        return cls(
            id=read_i32(r),
            parameters=read_vec(r, CallParameter.read),
        )

    def write(self, w: Writer) -> None:
        write_i32(w, self.id)
        write_vec(w, self.parameters, lambda w, p: p.write(w))


@dataclass
class CallParameter:
    """A single named argument passed to a function call."""

    parameter_id: ParameterId
    value: NovaValue

    @classmethod
    def read(cls, r: Reader) -> "CallParameter":
        return cls(
            parameter_id=ParameterId.read(r),
            value=NovaValue.read(r),
        )

    def write(self, w: Writer) -> None:
        self.parameter_id.write(w)
        self.value.write(w)
