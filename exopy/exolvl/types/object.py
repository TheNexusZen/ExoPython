"""An object placed in a level."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

from ..binary import (
    Reader,
    Writer,
    read_f32,
    read_i32,
    read_string,
    read_vec,
    write_f32,
    write_i32,
    write_string,
    write_vec,
)
from .ids import EntityId, LayerId, PrefabId, TileId
from .object_property import ObjectProperty
from .vec2 import Vec2


@dataclass
class Object:
    """An object in a level."""

    entity_id: EntityId = field(default_factory=EntityId)
    tile_id: TileId = field(default_factory=TileId)
    prefab_entity_id: EntityId = field(default_factory=EntityId)
    prefab_id: PrefabId = field(default_factory=PrefabId)
    position: Vec2 = field(default_factory=Vec2)
    scale: Vec2 = field(default_factory=Vec2)
    rotation: float = 0.0
    tag: str = ""
    properties: List[ObjectProperty] = field(default_factory=list)
    in_layer: LayerId = field(default_factory=LayerId)
    in_group: int = 0
    group_members: List[int] = field(default_factory=list)

    @classmethod
    def read(cls, r: Reader) -> "Object":
        return cls(
            entity_id=EntityId.read(r),
            tile_id=TileId.read(r),
            prefab_entity_id=EntityId.read(r),
            prefab_id=PrefabId.read(r),
            position=Vec2.read(r),
            scale=Vec2.read(r),
            rotation=read_f32(r),
            tag=read_string(r),
            properties=read_vec(r, ObjectProperty.read),
            in_layer=LayerId.read(r),
            in_group=read_i32(r),
            group_members=read_vec(r, read_i32),
        )

    def write(self, w: Writer) -> None:
        self.entity_id.write(w)
        self.tile_id.write(w)
        self.prefab_entity_id.write(w)
        self.prefab_id.write(w)
        self.position.write(w)
        self.scale.write(w)
        write_f32(w, self.rotation)
        write_string(w, self.tag)
        write_vec(w, self.properties, lambda w, p: p.write(w))
        self.in_layer.write(w)
        write_i32(w, self.in_group)
        write_vec(w, self.group_members, write_i32)
