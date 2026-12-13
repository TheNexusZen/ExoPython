"""A terrain pattern."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

from ..binary import Reader, Writer, read_vec, write_vec
from .ids import PatternId
from .image import Image


@dataclass
class Pattern:
    """A terrain pattern made up of one or more frames."""

    pattern_id: PatternId = field(default_factory=PatternId)
    pattern_frames: List[Image] = field(default_factory=list)

    @classmethod
    def read(cls, r: Reader) -> "Pattern":
        return cls(
            pattern_id=PatternId.read(r),
            pattern_frames=read_vec(r, Image.read),
        )

    def write(self, w: Writer) -> None:
        self.pattern_id.write(w)
        write_vec(w, self.pattern_frames, lambda w, f: f.write(w))
