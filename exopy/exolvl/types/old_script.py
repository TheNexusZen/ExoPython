"""Types for the legacy (pre-NovaScript) scripting system."""

from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass
from typing import List

from ..binary import (
    Reader,
    Writer,
    read_bool,
    read_i32,
    read_string,
    read_uuid,
    read_vec,
    write_bool,
    write_i32,
    write_string,
    write_uuid,
    write_vec,
)
from ..error import InvalidDynamicType
from ._schema import OLD_ACTION_TYPE_VALUES
from .datetime import DateTime, read_datetime, write_datetime

OldActionType = enum.IntEnum("OldActionType", OLD_ACTION_TYPE_VALUES)


def _read_old_action_type(r: Reader) -> OldActionType:
    value = read_i32(r)
    try:
        return OldActionType(value)
    except ValueError:
        # Mirrors the Rust implementation, which reports InvalidDynamicType here.
        raise InvalidDynamicType(value) from None


@dataclass
class Script:
    """A legacy script."""

    script_id: uuid.UUID
    name: str
    creation_date: DateTime
    actions: List["OldAction"]

    @classmethod
    def read(cls, r: Reader) -> "Script":
        return cls(
            script_id=read_uuid(r),
            name=read_string(r),
            creation_date=read_datetime(r),
            actions=read_vec(r, OldAction.read),
        )

    def write(self, w: Writer) -> None:
        write_uuid(w, self.script_id)
        write_string(w, self.name)
        write_datetime(w, self.creation_date)
        write_vec(w, self.actions, lambda w, a: a.write(w))


@dataclass
class OldAction:
    """An action in a legacy script."""

    action_type: OldActionType
    wait: bool
    properties: List["OldActionProperty"]

    @classmethod
    def read(cls, r: Reader) -> "OldAction":
        return cls(
            action_type=_read_old_action_type(r),
            wait=read_bool(r),
            properties=read_vec(r, OldActionProperty.read),
        )

    def write(self, w: Writer) -> None:
        write_i32(w, int(self.action_type))
        write_bool(w, self.wait)
        write_vec(w, self.properties, lambda w, p: p.write(w))


@dataclass
class OldActionProperty:
    """A name/value property of a legacy action."""

    name: str
    value: str

    @classmethod
    def read(cls, r: Reader) -> "OldActionProperty":
        return cls(name=read_string(r), value=read_string(r))

    def write(self, w: Writer) -> None:
        write_string(w, self.name)
        write_string(w, self.value)
