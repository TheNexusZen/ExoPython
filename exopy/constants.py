"""Constants used by the high level ExoPython API.

The tag tables are derived from the faithful ``exolvl`` port so there is a
single source of truth for the binary format.
"""

from __future__ import annotations

from .exolvl.types._schema import (
    ACTION_TYPE_FIELDS,
    DYNAMIC_TYPE_VALUES,
    OBJECT_PROPERTY_FIELDS,
    OLD_ACTION_TYPE_VALUES,
    STATIC_TYPE_VALUES,
)

THEMES = {
    "mountains": "mountains",
    "halloween": "halloween",
    "christmas": "christmas",
    "custom": "custom",
}

DEFAULT_SETTINGS = {
    "music": None,
    "AllowDirectionChange": False,
    "DisableRevivePads": False,
    "DisableStartAnim": False,
    "DisableReplays": False,
    "EnableSensors": False,
    "DisableScreenRotation": False,
    "CenterCamera": False,
    "Private": False,
}

TILE_IDS = {
    "start": -1356673834,
    "finish": -957301678,
    "terrain": 1078723247,
    "text": 589791300,
    "rect": -1718767673,
    "rect_outline": -168878848,
    "sprite": 1718870758,
    "booster": 968991814,
    "pattern_quad": -319845761,
    "arc": 2044847310,
}

# The port uses the Rust variant names for the value kinds; ExoPython has
# historically exposed two shorter spellings.
_KIND_ALIASES = {"vec_i32": "vi32", "vec_vec_vec2": "tcorners"}

OBJECT_PROPERTIES = {
    name: (tag, _KIND_ALIASES.get(kind, kind))
    for tag, (name, kind) in OBJECT_PROPERTY_FIELDS.items()
}
# Backwards compatible aliases for the two misspelled Rust variants.
OBJECT_PROPERTIES["SpeedLimit"] = OBJECT_PROPERTIES["SpeeLimit"]
OBJECT_PROPERTIES["RotationSpeed"] = OBJECT_PROPERTIES["Rotationspeed"]


def _int_enum(name: str, values) -> type:
    """Build a plain int-constant class (the historical ExoPython API)."""
    cls = type(name, (), {})
    cls.__module__ = __name__
    for key, value in values.items():
        setattr(cls, key, int(value))
    return cls


StaticType = _int_enum("StaticType", STATIC_TYPE_VALUES)
DynamicType = _int_enum("DynamicType", DYNAMIC_TYPE_VALUES)
OldActionType = _int_enum("OldActionType", OLD_ACTION_TYPE_VALUES)
ActionID = _int_enum(
    "ActionID", {name: tag for tag, (name, _fields) in ACTION_TYPE_FIELDS.items()}
)

__all__ = [
    "ActionID",
    "DEFAULT_SETTINGS",
    "DynamicType",
    "OBJECT_PROPERTIES",
    "OldActionType",
    "StaticType",
    "THEMES",
    "TILE_IDS",
]
