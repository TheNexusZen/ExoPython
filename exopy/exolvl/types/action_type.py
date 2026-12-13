"""NovaScript actions, stored as a tagged union of field groups."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

from ..binary import (
    Reader,
    Writer,
    read_i32,
    read_option,
    read_vec,
    write_i32,
    write_option,
    write_vec,
)
from ..error import InvalidActionType
from ._schema import ACTION_TYPE_FIELDS


def _read_field(r: Reader, kind: str) -> Any:
    if kind == "nova":
        from .novascript.nova_value import NovaValue

        return NovaValue.read(r)
    if kind == "opt_nova":
        from .novascript.nova_value import NovaValue

        return read_option(r, NovaValue.read)
    if kind == "int":
        return read_i32(r)
    if kind == "actions":
        from .novascript.action import Action

        return read_vec(r, Action.read)
    if kind == "function":
        from .function_call import FunctionCall

        return FunctionCall.read(r)
    raise AssertionError(f"unknown action field kind: {kind}")


def _write_field(w: Writer, kind: str, value: Any) -> None:
    if kind == "nova":
        value.write(w)
    elif kind == "opt_nova":
        write_option(w, value, lambda w, v: v.write(w))
    elif kind == "int":
        write_i32(w, value)
    elif kind == "actions":
        write_vec(w, value, lambda w, a: a.write(w))
    elif kind == "function":
        value.write(w)
    else:
        raise AssertionError(f"unknown action field kind: {kind}")


@dataclass
class ActionType:
    """The typed payload of a NovaScript action.

    ``tag`` identifies the action and ``fields`` holds its named arguments.  The
    individual fields can be read as attributes (``action.duration``).
    """

    tag: int
    fields: Dict[str, Any] = field(default_factory=dict)

    @property
    def name(self) -> str:
        return ACTION_TYPE_FIELDS[self.tag][0]

    def __getattr__(self, item: str) -> Any:
        fields = self.__dict__.get("fields", {})
        if item in fields:
            return fields[item]
        # ``global`` is a Python keyword, so allow the ``global_`` spelling.
        if item.endswith("_") and item[:-1] in fields:
            return fields[item[:-1]]
        raise AttributeError(item)

    @classmethod
    def from_name(cls, name: str, **fields: Any) -> "ActionType":
        for tag, (field_name, schema) in ACTION_TYPE_FIELDS.items():
            if field_name == name:
                schema_names = {field for field, _kind in schema}
                normalized = {}
                for key, value in fields.items():
                    if key in schema_names:
                        normalized[key] = value
                    elif key.endswith("_") and key[:-1] in schema_names:
                        normalized[key[:-1]] = value
                    else:
                        normalized[key] = value
                return cls(tag, normalized)
        raise KeyError(name)

    @classmethod
    def read(cls, r: Reader, tag: int) -> "ActionType":
        try:
            _name, schema = ACTION_TYPE_FIELDS[tag]
        except KeyError:
            raise InvalidActionType(tag) from None
        values = {name: _read_field(r, kind) for name, kind in schema}
        return cls(tag, values)

    def write(self, w: Writer) -> None:
        _name, schema = ACTION_TYPE_FIELDS[self.tag]
        for name, kind in schema:
            _write_field(w, kind, self.fields[name])

    def __repr__(self) -> str:
        args = ", ".join(f"{k}={v!r}" for k, v in self.fields.items())
        return f"ActionType.{self.name}({args})"


def read_action_list(r: Reader) -> List["Any"]:
    from .novascript.action import Action

    return read_vec(r, Action.read)
