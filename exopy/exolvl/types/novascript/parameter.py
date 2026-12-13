"""A NovaScript parameter."""

from __future__ import annotations

from dataclasses import dataclass

from ...binary import Reader, Writer, read_string, write_string
from ..ids import ParameterId
from .nova_value import NovaValue
from .static_type import StaticType


@dataclass
class Parameter:
    """A script parameter."""

    parameter_id: ParameterId
    name: str
    static_type: StaticType
    default_value: NovaValue

    @classmethod
    def read(cls, r: Reader) -> "Parameter":
        return cls(
            parameter_id=ParameterId.read(r),
            name=read_string(r),
            static_type=StaticType.read(r),
            default_value=NovaValue.read(r),
        )

    def write(self, w: Writer) -> None:
        self.parameter_id.write(w)
        write_string(w, self.name)
        self.static_type.write(w)
        self.default_value.write(w)
