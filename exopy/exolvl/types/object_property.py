"""Object properties, stored as a tagged value."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, List

from ..binary import (
    Reader,
    Writer,
    read_bool,
    read_f32,
    read_i32,
    read_string,
    read_vec,
    write_bool,
    write_f32,
    write_i32,
    write_string,
    write_vec,
)
from ..error import InvalidObjectPropertyType
from ._schema import OBJECT_PROPERTY_FIELDS
from .color import Color
from .vec2 import Vec2


def _read_value(r: Reader, kind: str) -> Any:
    if kind == "color":
        return Color.read(r)
    if kind == "i32":
        return read_i32(r)
    if kind == "f32":
        return read_f32(r)
    if kind == "vec2":
        return Vec2.read(r)
    if kind == "bool":
        return read_bool(r)
    if kind == "str":
        return read_string(r)
    if kind == "vec_i32":
        return read_vec(r, read_i32)
    if kind == "vec_vec_vec2":
        return read_vec(r, lambda r: read_vec(r, Vec2.read))
    raise AssertionError(f"unknown object property kind: {kind}")


def _write_value(w: Writer, kind: str, value: Any) -> None:
    if kind == "color":
        value.write(w)
    elif kind == "i32":
        write_i32(w, value)
    elif kind == "f32":
        write_f32(w, value)
    elif kind == "vec2":
        value.write(w)
    elif kind == "bool":
        write_bool(w, value)
    elif kind == "str":
        write_string(w, value)
    elif kind == "vec_i32":
        write_vec(w, value, write_i32)
    elif kind == "vec_vec_vec2":
        write_vec(w, value, lambda w, row: write_vec(w, row, lambda w, v: v.write(w)))
    else:
        raise AssertionError(f"unknown object property kind: {kind}")


@dataclass
class ObjectProperty:
    """A single object property: a numeric tag plus its value."""

    tag: int
    value: Any

    @property
    def name(self) -> str:
        return OBJECT_PROPERTY_FIELDS[self.tag][0]

    @classmethod
    def from_name(cls, name: str, value: Any) -> "ObjectProperty":
        for tag, (field_name, _kind) in OBJECT_PROPERTY_FIELDS.items():
            if field_name == name:
                return cls(tag, value)
        raise KeyError(name)

    @classmethod
    def read(cls, r: Reader) -> "ObjectProperty":
        tag = read_i32(r)
        try:
            _name, kind = OBJECT_PROPERTY_FIELDS[tag]
        except KeyError:
            raise InvalidObjectPropertyType(tag) from None
        return cls(tag, _read_value(r, kind))

    def write(self, w: Writer) -> None:
        _name, kind = OBJECT_PROPERTY_FIELDS[self.tag]
        write_i32(w, self.tag)
        _write_value(w, kind, self.value)

    def __repr__(self) -> str:
        return f"ObjectProperty({self.name}, {self.value!r})"


def read_object_property_vec(r: Reader) -> List[ObjectProperty]:
    return read_vec(r, ObjectProperty.read)
