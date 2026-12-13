"""An RGBA color."""

from __future__ import annotations

from dataclasses import dataclass

from ..binary import Reader, Writer, read_f32, write_f32


@dataclass(frozen=True)
class Color:
    """An RGBA color with float components."""

    r: float = 0.0
    g: float = 0.0
    b: float = 0.0
    a: float = 0.0

    @classmethod
    def read(cls, r: Reader) -> "Color":
        return cls(
            r=read_f32(r),
            g=read_f32(r),
            b=read_f32(r),
            a=read_f32(r),
        )

    def write(self, w: Writer) -> None:
        write_f32(w, self.r)
        write_f32(w, self.g)
        write_f32(w, self.b)
        write_f32(w, self.a)
