"""ExoPython's public dataclasses, serialized through the exolvl port.

The classes keep the historical ExoPython field names and value shapes (for
example colours are hex strings and dates are raw .NET ticks), but every
``read``/``write`` delegates to the corresponding type in
:mod:`exopy.exolvl.types`.  That makes the port the single implementation of
the wire format.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import timedelta
from typing import List, Tuple

from .binary import BinaryReader, BinaryWriter, now_cs_ticks, parse_color, rgba_to_hex
from .constants import OBJECT_PROPERTIES
from .errors import InvalidObjectPropertyError
from .exolvl import types as p
from .exolvl.binary import (
    read_bool,
    read_f32,
    read_i32,
    read_vec,
    write_bool,
    write_f32,
    write_i32,
    write_vec,
)
from .exolvl.types._schema import OBJECT_PROPERTY_FIELDS

_EPOCH_TICKS = 621355968000000000
_TICK_MASK = 0x3FFF_FFFF_FFFF_FFFF


def _ticks_to_datetime(ticks: int) -> p.DateTime:
    return p.DateTime(((int(ticks) & _TICK_MASK) - _EPOCH_TICKS) * 100)


def _datetime_to_ticks(value: p.DateTime) -> int:
    return (value.nanos // 100 + _EPOCH_TICKS) | (1 << 62)


def _ms_to_timedelta(ms: int) -> timedelta:
    return timedelta(milliseconds=int(ms))


def _timedelta_to_ms(value: timedelta) -> int:
    return (
        value.days * 86_400_000
        + value.seconds * 1000
        + value.microseconds // 1000
    )


def _vec(value: p.Vec2) -> Tuple[float, float]:
    return (round(value.x, 4), round(value.y, 4))


def _color_hex(value: p.Color) -> str:
    return rgba_to_hex((value.r, value.g, value.b, value.a))


def _port_color(value) -> p.Color:
    return p.Color(*parse_color(value))


def _from_port_prop(prop: p.ObjectProperty):
    name, kind = OBJECT_PROPERTY_FIELDS[prop.tag]
    value = prop.value
    if kind == "color":
        value = _color_hex(value)
    elif kind == "vec2":
        value = _vec(value)
    elif kind == "f32":
        value = round(value, 4)
    elif kind == "vec_i32":
        value = list(value)
    elif kind == "vec_vec_vec2":
        value = [[_vec(point) for point in polygon] for polygon in value]
    return name, value


def _to_port_prop(name: str, value) -> p.ObjectProperty:
    tag, kind = OBJECT_PROPERTIES[name]
    if kind == "color":
        port_value = _port_color(value)
    elif kind == "vec2":
        port_value = p.Vec2(float(value[0]), float(value[1]))
    elif kind == "vi32":
        port_value = [int(v) for v in value]
    elif kind == "tcorners":
        port_value = [
            [p.Vec2(float(x), float(y)) for x, y in polygon] for polygon in value
        ]
    elif kind == "f32":
        port_value = float(value)
    elif kind == "i32":
        port_value = int(value)
    elif kind == "bool":
        port_value = bool(value)
    elif kind == "str":
        port_value = str(value)
    else:
        raise InvalidObjectPropertyError(kind)
    return p.ObjectProperty(tag, port_value)


def from_port_props(props) -> List[Tuple[str, object]]:
    return [_from_port_prop(prop) for prop in props]


def to_port_props(props) -> List[p.ObjectProperty]:
    return [_to_port_prop(name, value) for name, value in props]


def read_prop_list(r: BinaryReader) -> List[Tuple[str, object]]:
    return from_port_props(read_vec(r, p.ObjectProperty.read))


def write_prop_list(w: BinaryWriter, props: List[Tuple[str, object]]):
    write_vec(
        w,
        [_to_port_prop(name, value) for name, value in props],
        lambda w, prop: prop.write(w),
    )


@dataclass
class BrushGrid:
    x: int = 0
    y: int = 0

    @classmethod
    def read(cls, r: BinaryReader) -> "BrushGrid":
        grid = p.BrushGrid.read(r)
        return cls(x=grid.x, y=grid.y)

    def write(self, w: BinaryWriter):
        p.BrushGrid(self.x, self.y).write(w)


@dataclass
class BrushObject:
    entity_id: int
    properties: List[Tuple[str, object]] = field(default_factory=list)
    weight: float = 1.0
    scale: float = 1.0
    rotation: float = 0.0
    flip_x: bool = False
    flip_y: bool = False

    @classmethod
    def from_port(cls, obj: p.BrushObject) -> "BrushObject":
        return cls(
            entity_id=obj.entity_id.value,
            properties=[_from_port_prop(prop) for prop in obj.properties],
            weight=round(obj.weight, 4),
            scale=round(obj.scale, 4),
            rotation=round(obj.rotation, 4),
            flip_x=obj.flip_x,
            flip_y=obj.flip_y,
        )

    def to_port(self) -> p.BrushObject:
        return p.BrushObject(
            entity_id=p.EntityId(self.entity_id),
            properties=[_to_port_prop(name, value) for name, value in self.properties],
            weight=self.weight,
            scale=self.scale,
            rotation=self.rotation,
            flip_x=self.flip_x,
            flip_y=self.flip_y,
        )

    @classmethod
    def read(cls, r: BinaryReader) -> "BrushObject":
        return cls.from_port(p.BrushObject.read(r))

    def write(self, w: BinaryWriter):
        self.to_port().write(w)


@dataclass
class Brush:
    brush_id: int
    spread: Tuple[float, float] = (0.0, 0.0)
    frequency: float = 1.0
    grid: BrushGrid = field(default_factory=BrushGrid)
    objects: List[BrushObject] = field(default_factory=list)

    @classmethod
    def from_port(cls, brush: p.Brush) -> "Brush":
        return cls(
            brush_id=brush.brush_id.value,
            spread=_vec(brush.spread),
            frequency=round(brush.frequency, 4),
            grid=BrushGrid(brush.grid.x, brush.grid.y),
            objects=[BrushObject.from_port(obj) for obj in brush.objects],
        )

    @classmethod
    def read(cls, r: BinaryReader) -> "Brush":
        return cls.from_port(p.Brush.read(r))

    def to_port(self) -> p.Brush:
        return p.Brush(
            brush_id=p.BrushId(self.brush_id),
            spread=p.Vec2(float(self.spread[0]), float(self.spread[1])),
            frequency=self.frequency,
            grid=p.BrushGrid(self.grid.x, self.grid.y),
            objects=[obj.to_port() for obj in self.objects],
        )

    def write(self, w: BinaryWriter):
        self.to_port().write(w)


@dataclass
class Pattern:
    pattern_id: int
    pattern_frames: List[bytes] = field(default_factory=list)

    @classmethod
    def from_port(cls, pattern: p.Pattern) -> "Pattern":
        return cls(
            pattern_id=pattern.pattern_id.value,
            pattern_frames=[bytes(frame.data) for frame in pattern.pattern_frames],
        )

    @classmethod
    def read(cls, r: BinaryReader) -> "Pattern":
        return cls.from_port(p.Pattern.read(r))

    def to_port(self) -> p.Pattern:
        return p.Pattern(
            pattern_id=p.PatternId(self.pattern_id),
            pattern_frames=[p.Image(bytes(frame)) for frame in self.pattern_frames],
        )

    def write(self, w: BinaryWriter):
        self.to_port().write(w)


@dataclass
class RawObject:
    entity_id: int
    tile_id: int
    prefab_entity_id: int = 0
    prefab_id: int = 0
    position: Tuple[float, float] = (0.0, 0.0)
    scale: Tuple[float, float] = (1.0, 1.0)
    rotation: float = 0.0
    tag: str = ""
    properties: List[Tuple[str, object]] = field(default_factory=list)
    in_layer: int = 1
    in_group: int = 0
    group_members: List[int] = field(default_factory=list)

    @classmethod
    def from_port(cls, obj: p.Object) -> "RawObject":
        return cls(
            entity_id=obj.entity_id.value,
            tile_id=obj.tile_id.value,
            prefab_entity_id=obj.prefab_entity_id.value,
            prefab_id=obj.prefab_id.value,
            position=_vec(obj.position),
            scale=_vec(obj.scale),
            rotation=round(obj.rotation, 4),
            tag=obj.tag,
            properties=[_from_port_prop(prop) for prop in obj.properties],
            in_layer=obj.in_layer.value,
            in_group=obj.in_group,
            group_members=list(obj.group_members),
        )

    def to_port(self) -> p.Object:
        return p.Object(
            entity_id=p.EntityId(self.entity_id),
            tile_id=p.TileId(self.tile_id),
            prefab_entity_id=p.EntityId(self.prefab_entity_id),
            prefab_id=p.PrefabId(self.prefab_id),
            position=p.Vec2(float(self.position[0]), float(self.position[1])),
            scale=p.Vec2(float(self.scale[0]), float(self.scale[1])),
            rotation=self.rotation,
            tag=self.tag,
            properties=[_to_port_prop(name, value) for name, value in self.properties],
            in_layer=p.LayerId(self.in_layer),
            in_group=self.in_group,
            group_members=[int(v) for v in self.group_members],
        )

    @classmethod
    def read(cls, r: BinaryReader) -> "RawObject":
        return cls.from_port(p.Object.read(r))

    def write(self, w: BinaryWriter):
        self.to_port().write(w)


@dataclass
class Prefab:
    prefab_id: int
    prefab_image_data: bytes = b""
    items: List[RawObject] = field(default_factory=list)

    @classmethod
    def from_port(cls, prefab: p.Prefab) -> "Prefab":
        return cls(
            prefab_id=prefab.prefab_id.value,
            prefab_image_data=bytes(prefab.prefab_image_data.data),
            items=[RawObject.from_port(item) for item in prefab.items],
        )

    @classmethod
    def read(cls, r: BinaryReader) -> "Prefab":
        return cls.from_port(p.Prefab.read(r))

    def to_port(self) -> p.Prefab:
        return p.Prefab(
            prefab_id=p.PrefabId(self.prefab_id),
            prefab_image_data=p.Image(bytes(self.prefab_image_data)),
            items=[item.to_port() for item in self.items],
        )

    def write(self, w: BinaryWriter):
        self.to_port().write(w)


@dataclass
class OldActionProperty:
    name: str
    value: str

    @classmethod
    def read(cls, r: BinaryReader) -> "OldActionProperty":
        prop = p.OldActionProperty.read(r)
        return cls(name=prop.name, value=prop.value)

    def write(self, w: BinaryWriter):
        p.OldActionProperty(self.name, self.value).write(w)


@dataclass
class OldAction:
    action_type: int
    wait: bool = False
    properties: List[OldActionProperty] = field(default_factory=list)

    @classmethod
    def read(cls, r: BinaryReader) -> "OldAction":
        action = p.OldAction.read(r)
        return cls(
            action_type=int(action.action_type),
            wait=action.wait,
            properties=[
                OldActionProperty(name=prop.name, value=prop.value)
                for prop in action.properties
            ],
        )

    def write(self, w: BinaryWriter):
        p.OldAction(
            action_type=p.OldActionType(int(self.action_type)),
            wait=self.wait,
            properties=[
                p.OldActionProperty(prop.name, prop.value) for prop in self.properties
            ],
        ).write(w)


@dataclass
class OldScript:
    script_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = "New Script"
    creation_date_ticks: int = field(default_factory=now_cs_ticks)
    actions: List[OldAction] = field(default_factory=list)

    @classmethod
    def read(cls, r: BinaryReader) -> "OldScript":
        script = p.Script.read(r)
        return cls(
            script_id=str(script.script_id),
            name=script.name,
            creation_date_ticks=_datetime_to_ticks(script.creation_date),
            actions=[
                OldAction(
                    action_type=int(action.action_type),
                    wait=action.wait,
                    properties=[
                        OldActionProperty(name=prop.name, value=prop.value)
                        for prop in action.properties
                    ],
                )
                for action in script.actions
            ],
        )

    def write(self, w: BinaryWriter):
        p.Script(
            script_id=uuid.UUID(str(self.script_id)),
            name=self.name,
            creation_date=_ticks_to_datetime(self.creation_date_ticks),
            actions=[
                p.OldAction(
                    action_type=p.OldActionType(int(action.action_type)),
                    wait=action.wait,
                    properties=[
                        p.OldActionProperty(prop.name, prop.value)
                        for prop in action.properties
                    ],
                )
                for action in self.actions
            ],
        ).write(w)

    def to_bytes(self) -> bytes:
        w = BinaryWriter()
        self.write(w)
        return w.to_bytes()

    @classmethod
    def from_bytes(cls, data: bytes) -> "OldScript":
        return cls.read(BinaryReader(data))


@dataclass
class LocalLevel:
    serialization_version: int = 18
    level_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    level_version: int = 1
    level_name: str = "New level"
    thumbnail: str = ""
    creation_date_ticks: int = field(default_factory=now_cs_ticks)
    update_date_ticks: int = field(default_factory=now_cs_ticks)
    author_time: int = 0
    author_lap_times: List[int] = field(default_factory=list)
    silver_medal_time: int = 0
    gold_medal_time: int = 0
    laps: int = 1
    private: bool = False
    nova_level: bool = True

    @classmethod
    def read(cls, r: BinaryReader) -> "LocalLevel":
        level = p.LocalLevel.read(r)
        return cls(
            serialization_version=level.serialization_version,
            level_id=str(level.level_id),
            level_version=level.level_version,
            level_name=level.level_name,
            thumbnail=level.thumbnail,
            creation_date_ticks=_datetime_to_ticks(level.creation_date),
            update_date_ticks=_datetime_to_ticks(level.update_date),
            author_time=_timedelta_to_ms(level.author_time),
            author_lap_times=[_timedelta_to_ms(t) for t in level.author_lap_times],
            silver_medal_time=_timedelta_to_ms(level.silver_medal_time),
            gold_medal_time=_timedelta_to_ms(level.gold_medal_time),
            laps=level.laps,
            private=level.private,
            nova_level=level.nova_level,
        )

    def write(self, w: BinaryWriter):
        p.LocalLevel(
            serialization_version=self.serialization_version,
            level_id=uuid.UUID(str(self.level_id)),
            level_version=self.level_version,
            level_name=self.level_name,
            thumbnail=self.thumbnail,
            creation_date=_ticks_to_datetime(self.creation_date_ticks),
            update_date=_ticks_to_datetime(self.update_date_ticks),
            author_time=_ms_to_timedelta(self.author_time),
            author_lap_times=[_ms_to_timedelta(t) for t in self.author_lap_times],
            silver_medal_time=_ms_to_timedelta(self.silver_medal_time),
            gold_medal_time=_ms_to_timedelta(self.gold_medal_time),
            laps=self.laps,
            private=self.private,
            nova_level=self.nova_level,
        ).write(w)

    def to_bytes(self) -> bytes:
        w = BinaryWriter()
        self.write(w)
        return w.to_bytes()

    @classmethod
    def from_bytes(cls, data: bytes) -> "LocalLevel":
        return cls.read(BinaryReader(data))


@dataclass
class LegacyTileLayers:
    under_decoration_tiles: List[int] = field(default_factory=list)
    background_decoration_tiles: List[int] = field(default_factory=list)
    terrain_tiles: List[int] = field(default_factory=list)
    floating_zone_tiles: List[int] = field(default_factory=list)
    object_tiles: List[int] = field(default_factory=list)
    foreground_decoration_tiles: List[int] = field(default_factory=list)

    @classmethod
    def read(cls, r: BinaryReader) -> "LegacyTileLayers":
        return cls(
            under_decoration_tiles=[t.value for t in read_vec(r, p.TileId.read)],
            background_decoration_tiles=[t.value for t in read_vec(r, p.TileId.read)],
            terrain_tiles=[t.value for t in read_vec(r, p.TileId.read)],
            floating_zone_tiles=[t.value for t in read_vec(r, p.TileId.read)],
            object_tiles=[t.value for t in read_vec(r, p.TileId.read)],
            foreground_decoration_tiles=[t.value for t in read_vec(r, p.TileId.read)],
        )

    def write(self, w: BinaryWriter):
        for values in (
            self.under_decoration_tiles,
            self.background_decoration_tiles,
            self.terrain_tiles,
            self.floating_zone_tiles,
            self.object_tiles,
            self.foreground_decoration_tiles,
        ):
            write_vec(w, [p.TileId(int(v)) for v in values], lambda w, t: t.write(w))


@dataclass
class TerrainCopyStyle:
    unknown1: bytes = b"\x00\x00\x00\x00"
    pattern_id: int = 0
    pattern_tiling: Tuple[float, float] = (0.0, 0.0)
    pattern_offset: Tuple[float, float] = (0.0, 0.0)
    color: Tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    secondary_color: Tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    blend_mode: int = 0
    border_color: Tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    border_thickness: float = 0.0
    border_corner_radius: float = 0.0
    round_reflex_angles: bool = False
    round_collider: bool = False
    friction: float = 0.0

    @classmethod
    def read(cls, r: BinaryReader) -> "TerrainCopyStyle":
        return cls(
            unknown1=r.read_exact(4),
            pattern_id=p.PatternId.read(r).value,
            pattern_tiling=_vec(p.Vec2.read(r)),
            pattern_offset=_vec(p.Vec2.read(r)),
            color=tuple(read_f32(r) for _ in range(4)),
            secondary_color=tuple(read_f32(r) for _ in range(4)),
            blend_mode=read_i32(r),
            border_color=tuple(read_f32(r) for _ in range(4)),
            border_thickness=round(read_f32(r), 4),
            border_corner_radius=round(read_f32(r), 4),
            round_reflex_angles=read_bool(r),
            round_collider=read_bool(r),
            friction=round(read_f32(r), 4),
        )

    def write(self, w: BinaryWriter):
        w.write_raw(bytes(self.unknown1)[:4].ljust(4, b"\x00"))
        p.PatternId(int(self.pattern_id)).write(w)
        p.Vec2(float(self.pattern_tiling[0]), float(self.pattern_tiling[1])).write(w)
        p.Vec2(float(self.pattern_offset[0]), float(self.pattern_offset[1])).write(w)
        for value in self.color:
            write_f32(w, value)
        for value in self.secondary_color:
            write_f32(w, value)
        write_i32(w, self.blend_mode)
        for value in self.border_color:
            write_f32(w, value)
        write_f32(w, self.border_thickness)
        write_f32(w, self.border_corner_radius)
        write_bool(w, self.round_reflex_angles)
        write_bool(w, self.round_collider)
        write_f32(w, self.friction)


@dataclass
class AuthorReplay:
    data: bytes = b""

    @classmethod
    def read(cls, r: BinaryReader) -> "AuthorReplay":
        return cls(data=p.AuthorReplay.read(r).data)

    def write(self, w: BinaryWriter):
        p.AuthorReplay(bytes(self.data)).write(w)

    def parse(self):
        from .replay import ParsedReplay

        return ParsedReplay.from_bytes(self.data)


__all__ = [
    "AuthorReplay",
    "Brush",
    "BrushGrid",
    "BrushObject",
    "LegacyTileLayers",
    "LocalLevel",
    "OldAction",
    "OldActionProperty",
    "OldScript",
    "Pattern",
    "Prefab",
    "RawObject",
    "TerrainCopyStyle",
    "read_prop_list",
    "write_prop_list",
]
