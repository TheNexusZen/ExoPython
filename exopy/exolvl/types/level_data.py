"""The level data for an Exoracer level."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import timedelta
from typing import List, Optional

from ..binary import (
    Reader,
    Writer,
    read_bool,
    read_duration,
    read_f32,
    read_i32,
    read_string,
    read_uuid,
    read_vec,
    write_bool,
    write_duration,
    write_f32,
    write_i32,
    write_string,
    write_uuid,
    write_vec,
)
from .brush import Brush
from .color import Color
from .ids import PatternId, TileId
from .layer import Layer
from .novascript import NovaScript, Variable
from .object import Object
from .pattern import Pattern
from .prefab import Prefab
from .theme import Theme
from .vec2 import Vec2


def _nil_uuid() -> uuid.UUID:
    return uuid.UUID(int=0)


@dataclass
class LevelData:
    """The level data for an Exoracer level."""

    level_id: uuid.UUID = field(default_factory=_nil_uuid)
    level_version: int = 0
    nova_level: bool = False
    under_decoration_tiles: List[TileId] = field(default_factory=list)
    background_decoration_tiles: List[TileId] = field(default_factory=list)
    terrain_tiles: List[TileId] = field(default_factory=list)
    floating_zone_tiles: List[TileId] = field(default_factory=list)
    object_tiles: List[TileId] = field(default_factory=list)
    foreground_decoration_tiles: List[TileId] = field(default_factory=list)
    objects: List[Object] = field(default_factory=list)
    layers: List[Layer] = field(default_factory=list)
    prefabs: List[Prefab] = field(default_factory=list)
    brushes: List[Brush] = field(default_factory=list)
    patterns: List[Pattern] = field(default_factory=list)
    color_palette: Optional[List[Color]] = None
    author_time: timedelta = timedelta(0)
    author_lap_times: List[timedelta] = field(default_factory=list)
    silver_medal_time: timedelta = timedelta(0)
    gold_medal_time: timedelta = timedelta(0)
    laps: int = 0
    center_camera: bool = False
    scripts: List[int] = field(default_factory=list)
    unknown2: bytes = b"\x00\x00\x00\x00"
    nova_scripts: List[NovaScript] = field(default_factory=list)
    unknown3: bytes = b"\x00\x00\x00\x00"
    global_variables: List[Variable] = field(default_factory=list)
    theme: Theme = Theme.MOUNTAINS
    custom_background_color: Color = field(default_factory=Color)
    unknown1: bytes = b"\x00\x00\x00\x00"
    custom_terrain_pattern_id: PatternId = field(default_factory=PatternId)
    custom_terrain_pattern_tiling: Vec2 = field(default_factory=Vec2)
    custom_terrain_pattern_offset: Vec2 = field(default_factory=Vec2)
    custom_terrain_color: Color = field(default_factory=Color)
    custom_terrain_secondary_color: Color = field(default_factory=Color)
    custom_terrain_blend_mode: int = 0
    custom_terrain_border_color: Color = field(default_factory=Color)
    custom_terrain_border_thickness: float = 0.0
    custom_terrain_border_corner_radius: float = 0.0
    custom_terrain_round_reflex_angles: bool = False
    custom_terrain_round_collider: bool = False
    custom_terrain_friction: float = 0.0
    default_music: bool = False
    music_ids: List[str] = field(default_factory=list)
    allow_direction_change: bool = False
    disable_replays: bool = False
    disable_revive_pads: bool = False
    disable_start_animation: bool = False
    enable_sensors: bool = False
    disable_screen_rotation: bool = False
    gravity: Vec2 = field(default_factory=Vec2)

    @classmethod
    def default_with_id(cls, level_id: uuid.UUID) -> "LevelData":
        return cls(
            level_id=level_id,
            level_version=1,
            nova_level=True,
            color_palette=[],
            laps=1,
            default_music=True,
            gravity=Vec2(0.0, -75.0),
        )

    @classmethod
    def read(cls, r: Reader, version: int) -> "LevelData":
        data = cls()
        data.level_id = read_uuid(r)
        data.level_version = read_i32(r)
        data.nova_level = read_bool(r)
        data.under_decoration_tiles = read_vec(r, TileId.read)
        data.background_decoration_tiles = read_vec(r, TileId.read)
        data.terrain_tiles = read_vec(r, TileId.read)
        data.floating_zone_tiles = read_vec(r, TileId.read)
        data.object_tiles = read_vec(r, TileId.read)
        data.foreground_decoration_tiles = read_vec(r, TileId.read)
        data.objects = read_vec(r, Object.read)
        data.layers = read_vec(r, Layer.read)
        data.prefabs = read_vec(r, Prefab.read)
        data.brushes = read_vec(r, Brush.read)
        data.patterns = read_vec(r, Pattern.read)
        if version >= 17:
            data.color_palette = read_vec(r, Color.read)
        data.author_time = read_duration(r)
        data.author_lap_times = read_vec(r, read_duration)
        data.silver_medal_time = read_duration(r)
        data.gold_medal_time = read_duration(r)
        data.laps = read_i32(r)
        data.center_camera = read_bool(r)
        data.scripts = read_vec(r, read_i32)
        data.unknown2 = r.read_exact(4)
        data.nova_scripts = read_vec(r, NovaScript.read)
        data.unknown3 = r.read_exact(4)
        data.global_variables = read_vec(r, Variable.read)
        data.theme = Theme.read(r)
        data.custom_background_color = Color.read(r)
        data.unknown1 = r.read_exact(4)
        data.custom_terrain_pattern_id = PatternId.read(r)
        data.custom_terrain_pattern_tiling = Vec2.read(r)
        data.custom_terrain_pattern_offset = Vec2.read(r)
        data.custom_terrain_color = Color.read(r)
        data.custom_terrain_secondary_color = Color.read(r)
        data.custom_terrain_blend_mode = read_i32(r)
        data.custom_terrain_border_color = Color.read(r)
        data.custom_terrain_border_thickness = read_f32(r)
        data.custom_terrain_border_corner_radius = read_f32(r)
        data.custom_terrain_round_reflex_angles = read_bool(r)
        data.custom_terrain_round_collider = read_bool(r)
        data.custom_terrain_friction = read_f32(r)
        data.default_music = read_bool(r)
        data.music_ids = read_vec(r, read_string)
        data.allow_direction_change = read_bool(r)
        data.disable_replays = read_bool(r)
        data.disable_revive_pads = read_bool(r)
        data.disable_start_animation = read_bool(r)
        data.enable_sensors = read_bool(r)
        data.disable_screen_rotation = read_bool(r)
        data.gravity = Vec2.read(r)
        return data

    def write(self, w: Writer) -> None:
        write_uuid(w, self.level_id)
        write_i32(w, self.level_version)
        write_bool(w, self.nova_level)
        write_vec(w, self.under_decoration_tiles, lambda w, v: v.write(w))
        write_vec(w, self.background_decoration_tiles, lambda w, v: v.write(w))
        write_vec(w, self.terrain_tiles, lambda w, v: v.write(w))
        write_vec(w, self.floating_zone_tiles, lambda w, v: v.write(w))
        write_vec(w, self.object_tiles, lambda w, v: v.write(w))
        write_vec(w, self.foreground_decoration_tiles, lambda w, v: v.write(w))
        write_vec(w, self.objects, lambda w, v: v.write(w))
        write_vec(w, self.layers, lambda w, v: v.write(w))
        write_vec(w, self.prefabs, lambda w, v: v.write(w))
        write_vec(w, self.brushes, lambda w, v: v.write(w))
        write_vec(w, self.patterns, lambda w, v: v.write(w))
        if self.color_palette is not None:
            write_vec(w, self.color_palette, lambda w, v: v.write(w))
        write_duration(w, self.author_time)
        write_vec(w, self.author_lap_times, write_duration)
        write_duration(w, self.silver_medal_time)
        write_duration(w, self.gold_medal_time)
        write_i32(w, self.laps)
        write_bool(w, self.center_camera)
        write_vec(w, self.scripts, write_i32)
        w.write(self.unknown2)
        write_vec(w, self.nova_scripts, lambda w, v: v.write(w))
        w.write(self.unknown3)
        write_vec(w, self.global_variables, lambda w, v: v.write(w))
        self.theme.write(w)
        self.custom_background_color.write(w)
        w.write(self.unknown1)
        self.custom_terrain_pattern_id.write(w)
        self.custom_terrain_pattern_tiling.write(w)
        self.custom_terrain_pattern_offset.write(w)
        self.custom_terrain_color.write(w)
        self.custom_terrain_secondary_color.write(w)
        write_i32(w, self.custom_terrain_blend_mode)
        self.custom_terrain_border_color.write(w)
        write_f32(w, self.custom_terrain_border_thickness)
        write_f32(w, self.custom_terrain_border_corner_radius)
        write_bool(w, self.custom_terrain_round_reflex_angles)
        write_bool(w, self.custom_terrain_round_collider)
        write_f32(w, self.custom_terrain_friction)
        write_bool(w, self.default_music)
        write_vec(w, self.music_ids, write_string)
        write_bool(w, self.allow_direction_change)
        write_bool(w, self.disable_replays)
        write_bool(w, self.disable_revive_pads)
        write_bool(w, self.disable_start_animation)
        write_bool(w, self.enable_sensors)
        write_bool(w, self.disable_screen_rotation)
        self.gravity.write(w)
