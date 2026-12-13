"""The NovaScript (new level editor) scripting types."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List

from ...binary import Reader, Writer, read_bool, read_i32, read_string, read_vec, write_bool, write_i32, write_string, write_vec
from ..ids import ScriptId
from .action import Action
from .activator import Activator
from .nova_value import NovaValue
from .parameter import Parameter
from .variable import Variable


@dataclass
class NovaScript:
    """A script in the new level editor."""

    script_id: ScriptId
    script_name: str
    is_function: bool
    activation_count: int
    condition: NovaValue
    activation_list: List[Activator]
    parameters: List[Parameter]
    variables: List[Variable]
    actions: List[Action]

    @classmethod
    def read(cls, r: Reader) -> "NovaScript":
        return cls(
            script_id=ScriptId.read(r),
            script_name=read_string(r),
            is_function=read_bool(r),
            activation_count=read_i32(r),
            condition=NovaValue.read(r),
            activation_list=read_vec(r, Activator.read),
            parameters=read_vec(r, Parameter.read),
            variables=read_vec(r, Variable.read),
            actions=read_vec(r, Action.read),
        )

    def write(self, w: Writer) -> None:
        self.script_id.write(w)
        write_string(w, self.script_name)
        write_bool(w, self.is_function)
        write_i32(w, self.activation_count)
        self.condition.write(w)
        write_vec(w, self.activation_list, lambda w, a: a.write(w))
        write_vec(w, self.parameters, lambda w, p: p.write(w))
        write_vec(w, self.variables, lambda w, v: v.write(w))
        write_vec(w, self.actions, lambda w, a: a.write(w))


__all__ = [
    "Action",
    "Activator",
    "NovaScript",
    "NovaValue",
    "Parameter",
    "Variable",
]
