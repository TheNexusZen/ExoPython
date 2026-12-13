"""A full Exoracer level."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from ..binary import Reader, Writer
from ..error import WrongMagic
from .author_replay import AuthorReplay
from .level_data import LevelData
from .local_level import LocalLevel

EXPECTED_MAGIC = b"NYA^"


@dataclass
class Exolvl:
    """A full Exoracer level."""

    local_level: LocalLevel = field(default_factory=LocalLevel)
    level_data: LevelData = field(default_factory=LevelData)
    author_replay: AuthorReplay = field(default_factory=AuthorReplay)

    @classmethod
    def read(cls, r: Reader) -> "Exolvl":
        magic = r.read_exact(4)
        if magic != EXPECTED_MAGIC:
            raise WrongMagic
        local_level = LocalLevel.read(r)
        level_data = LevelData.read(r, local_level.serialization_version)
        author_replay = AuthorReplay.read(r)
        return cls(
            local_level=local_level,
            level_data=level_data,
            author_replay=author_replay,
        )

    def write(self, w: Writer) -> None:
        w.write(EXPECTED_MAGIC)
        self.local_level.write(w)
        self.level_data.write(w)
        self.author_replay.write(w)

    @classmethod
    def default(cls) -> "Exolvl":
        level_id = uuid.uuid4()
        return cls(
            local_level=LocalLevel.default_with_id(level_id),
            level_data=LevelData.default_with_id(level_id),
            author_replay=AuthorReplay(),
        )
