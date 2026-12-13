"""A 2D vector."""

from __future__ import annotations

from dataclasses import dataclass

from ..binary import Reader, Writer, read_f32, write_f32


@dataclass(frozen=True)
class Vec2:
    """A 2D vector."""

    x: float = 0.0
    y: float = 0.0

    @classmethod
    def read(cls, r: Reader) -> "Vec2":
        return cls(x=read_f32(r), y=read_f32(r))

    def write(self, w: Writer) -> None:
        write_f32(w, self.x)
        write_f32(w, self.y)
