"""A level layer."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

from ..binary import (
    Reader,
    Writer,
    read_bool,
    read_i32,
    read_string,
    read_vec,
    write_bool,
    write_i32,
    write_string,
    write_vec,
)
from .ids import LayerId
from .vec2 import Vec2


@dataclass
class Layer:
    """A layer in a level."""

    layer_id: LayerId = field(default_factory=LayerId)
    layer_name: str = ""
    selected: bool = False
    invisible: bool = False
    locked: bool = False
    foreground_type: int = 0
    parallax: Vec2 = field(default_factory=Vec2)
    fixed_size: bool = False
    children: List[int] = field(default_factory=list)

    @classmethod
    def read(cls, r: Reader) -> "Layer":
        return cls(
            layer_id=LayerId.read(r),
            layer_name=read_string(r),
            selected=read_bool(r),
            invisible=read_bool(r),
            locked=read_bool(r),
            foreground_type=read_i32(r),
            parallax=Vec2.read(r),
            fixed_size=read_bool(r),
            children=read_vec(r, read_i32),
        )

    def write(self, w: Writer) -> None:
        self.layer_id.write(w)
        write_string(w, self.layer_name)
        write_bool(w, self.selected)
        write_bool(w, self.invisible)
        write_bool(w, self.locked)
        write_i32(w, self.foreground_type)
        self.parallax.write(w)
        write_bool(w, self.fixed_size)
        write_vec(w, self.children, write_i32)
