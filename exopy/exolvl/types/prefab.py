"""A prefab."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

from ..binary import Reader, Writer, read_vec, write_vec
from .ids import PrefabId
from .image import Image
from .object import Object


@dataclass
class Prefab:
    """A prefab: a reusable set of objects plus its image."""

    prefab_id: PrefabId = field(default_factory=PrefabId)
    prefab_image_data: Image = field(default_factory=Image)
    items: List[Object] = field(default_factory=list)

    @classmethod
    def read(cls, r: Reader) -> "Prefab":
        return cls(
            prefab_id=PrefabId.read(r),
            prefab_image_data=Image.read(r),
            items=read_vec(r, Object.read),
        )

    def write(self, w: Writer) -> None:
        self.prefab_id.write(w)
        self.prefab_image_data.write(w)
        write_vec(w, self.items, lambda w, o: o.write(w))
