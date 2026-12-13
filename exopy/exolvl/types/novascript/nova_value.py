"""A NovaScript value, capable of holding any of the script value kinds."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

from ...binary import (
    Reader,
    Writer,
    read_bool,
    read_f32,
    read_i32,
    read_option,
    read_string,
    read_vec,
    write_bool,
    write_f32,
    write_i32,
    write_option,
    write_string,
    write_vec,
)
from ..color import Color
from ..dynamic_type import DynamicType
from ..vec2 import Vec2


@dataclass
class NovaValue:
    """A NovaScript value.

    The Rust type keeps these fields in a private ``NovaValueInner`` struct; this
    port stores them directly on the value for convenience.
    """

    dynamic_type: DynamicType
    bool_value: bool = False
    int_value: int = 0
    float_value: float = 0.0
    string_value: Optional[str] = None
    color_value: Color = field(default_factory=Color)
    vector_value: Vec2 = field(default_factory=Vec2)
    unknown5: bytes = b"\x00"
    int_list_value: Optional[List[int]] = None
    unknown6: bytes = b"\x00\x00\x00\x00"
    sub_values: Optional[List["NovaValue"]] = None

    @classmethod
    def new_bool(cls, ty: DynamicType, value: bool) -> "NovaValue":
        return cls(ty, bool_value=value)

    @classmethod
    def new_int(cls, ty: DynamicType, value: int) -> "NovaValue":
        return cls(ty, int_value=value)

    @classmethod
    def new_float(cls, ty: DynamicType, value: float) -> "NovaValue":
        return cls(ty, float_value=value)

    @classmethod
    def new_string(cls, ty: DynamicType, value: str) -> "NovaValue":
        return cls(ty, string_value=value)

    @classmethod
    def new_color(cls, ty: DynamicType, value: Color) -> "NovaValue":
        return cls(ty, color_value=value)

    @classmethod
    def new_vector(cls, ty: DynamicType, value: Vec2) -> "NovaValue":
        return cls(ty, vector_value=value)

    @classmethod
    def new_int_list(cls, ty: DynamicType, value: List[int]) -> "NovaValue":
        return cls(ty, int_list_value=value)

    @classmethod
    def new_sub_values(cls, ty: DynamicType, value: List["NovaValue"]) -> "NovaValue":
        return cls(ty, sub_values=value)

    @classmethod
    def read(cls, r: Reader) -> "NovaValue":
        return cls(
            dynamic_type=DynamicType.read(r),
            bool_value=read_bool(r),
            int_value=read_i32(r),
            float_value=read_f32(r),
            string_value=read_option(r, read_string),
            color_value=Color.read(r),
            vector_value=Vec2.read(r),
            unknown5=r.read_exact(1),
            int_list_value=read_option(r, lambda r: read_vec(r, read_i32)),
            unknown6=r.read_exact(4),
            sub_values=read_option(r, lambda r: read_vec(r, NovaValue.read)),
        )

    def write(self, w: Writer) -> None:
        self.dynamic_type.write(w)
        write_bool(w, self.bool_value)
        write_i32(w, self.int_value)
        write_f32(w, self.float_value)
        write_option(w, self.string_value, write_string)
        self.color_value.write(w)
        self.vector_value.write(w)
        w.write(self.unknown5)
        write_option(w, self.int_list_value, lambda w, v: write_vec(w, v, write_i32))
        w.write(self.unknown6)
        write_option(w, self.sub_values, lambda w, v: write_vec(w, v, lambda w, x: x.write(w)))
