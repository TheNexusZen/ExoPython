"""Newtype wrappers around ``i32`` identifiers."""

from __future__ import annotations

from dataclasses import dataclass

from ..binary import Reader, Writer, read_i32, write_i32


@dataclass(frozen=True)
class Id:
    """Base class for the newtype identifiers."""

    value: int = 0

    @classmethod
    def read(cls, r: Reader) -> "Id":
        return cls(read_i32(r))

    def write(self, w: Writer) -> None:
        write_i32(w, self.value)


class EntityId(Id):
    """The id of an object in the level."""


class TileId(Id):
    """The id of a tile type."""


class PrefabId(Id):
    """The id of a prefab."""


class PatternId(Id):
    """The id of a pattern."""


class BrushId(Id):
    """The id of a brush."""


class LayerId(Id):
    """The id of a layer."""


class ScriptId(Id):
    """The id of a script."""


class VariableId(Id):
    """The id of a script variable."""


class ParameterId(Id):
    """The id of a script parameter."""
