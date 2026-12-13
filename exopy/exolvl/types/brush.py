"""Brushes used for random object placement."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

from ..binary import (
    Reader,
    Writer,
    read_bool,
    read_f32,
    read_i32,
    read_vec,
    write_bool,
    write_f32,
    write_i32,
    write_vec,
)
from .ids import BrushId, EntityId
from .object_property import ObjectProperty
from .vec2 import Vec2


@dataclass
class Brush:
    """A brush."""

    brush_id: BrushId = field(default_factory=BrushId)
    spread: Vec2 = field(default_factory=Vec2)
    frequency: float = 0.0
    grid: "BrushGrid" = field(default_factory=lambda: BrushGrid())
    objects: List["BrushObject"] = field(default_factory=list)

    @classmethod
    def read(cls, r: Reader) -> "Brush":
        return cls(
            brush_id=BrushId.read(r),
            spread=Vec2.read(r),
            frequency=read_f32(r),
            grid=BrushGrid.read(r),
            objects=read_vec(r, BrushObject.read),
        )

    def write(self, w: Writer) -> None:
        self.brush_id.write(w)
        self.spread.write(w)
        write_f32(w, self.frequency)
        self.grid.write(w)
        write_vec(w, self.objects, lambda w, o: o.write(w))


@dataclass
class BrushObject:
    """One weighted object in a brush."""

    entity_id: EntityId = field(default_factory=EntityId)
    properties: List[ObjectProperty] = field(default_factory=list)
    weight: float = 0.0
    scale: float = 0.0
    rotation: float = 0.0
    flip_x: bool = False
    flip_y: bool = False

    @classmethod
    def read(cls, r: Reader) -> "BrushObject":
        return cls(
            entity_id=EntityId.read(r),
            properties=read_vec(r, ObjectProperty.read),
            weight=read_f32(r),
            scale=read_f32(r),
            rotation=read_f32(r),
            flip_x=read_bool(r),
            flip_y=read_bool(r),
        )

    def write(self, w: Writer) -> None:
        self.entity_id.write(w)
        write_vec(w, self.properties, lambda w, p: p.write(w))
        write_f32(w, self.weight)
        write_f32(w, self.scale)
        write_f32(w, self.rotation)
        write_bool(w, self.flip_x)
        write_bool(w, self.flip_y)


@dataclass(frozen=True)
class BrushGrid:
    """The grid size of a brush."""

    x: int = 0
    y: int = 0

    @classmethod
    def read(cls, r: Reader) -> "BrushGrid":
        return cls(x=read_i32(r), y=read_i32(r))

    def write(self, w: Writer) -> None:
        write_i32(w, self.x)
        write_i32(w, self.y)
