"""A NovaScript variable."""

from __future__ import annotations

from dataclasses import dataclass

from ...binary import Reader, Writer, read_string, write_string
from ..ids import VariableId
from .nova_value import NovaValue
from .static_type import StaticType


@dataclass
class Variable:
    """A script variable."""

    variable_id: VariableId
    name: str
    static_type: StaticType
    initial_value: NovaValue
    unknown4: bytes = b"\x00\x00\x00\x00"

    @classmethod
    def read(cls, r: Reader) -> "Variable":
        return cls(
            variable_id=VariableId.read(r),
            name=read_string(r),
            static_type=StaticType.read(r),
            unknown4=r.read_exact(4),
            initial_value=NovaValue.read(r),
        )

    def write(self, w: Writer) -> None:
        self.variable_id.write(w)
        write_string(w, self.name)
        self.static_type.write(w)
        w.write(self.unknown4)
        self.initial_value.write(w)
