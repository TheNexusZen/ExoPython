"""A NovaScript action."""

from __future__ import annotations

from dataclasses import dataclass

from ...binary import Reader, Writer, read_bool, read_i32, write_bool, write_i32
from ..action_type import ActionType


@dataclass
class Action:
    """A NovaScript action: a payload plus its ``closed``/``wait`` flags."""

    closed: bool
    wait: bool
    action_type: ActionType

    @classmethod
    def read(cls, r: Reader) -> "Action":
        tag = read_i32(r)
        closed = read_bool(r)
        wait = read_bool(r)
        return cls(closed=closed, wait=wait, action_type=ActionType.read(r, tag))

    def write(self, w: Writer) -> None:
        write_i32(w, self.action_type.tag)
        write_bool(w, self.closed)
        write_bool(w, self.wait)
        self.action_type.write(w)
