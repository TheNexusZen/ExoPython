"""Local level metadata that is only kept in the level editor."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import timedelta
from typing import List

from ..binary import (
    Reader,
    Writer,
    read_bool,
    read_duration,
    read_i32,
    read_string,
    read_uuid,
    read_vec,
    write_bool,
    write_duration,
    write_i32,
    write_string,
    write_uuid,
    write_vec,
)
from .datetime import DateTime, read_datetime, write_datetime


def _nil_uuid() -> uuid.UUID:
    return uuid.UUID(int=0)


@dataclass
class LocalLevel:
    """The local level data for this level.

    This data is only ever used in the level editor and is not uploaded to the
    server.
    """

    serialization_version: int = 0
    level_id: uuid.UUID = field(default_factory=_nil_uuid)
    level_version: int = 0
    level_name: str = ""
    thumbnail: str = ""
    creation_date: DateTime = field(default_factory=DateTime)
    update_date: DateTime = field(default_factory=DateTime)
    author_time: timedelta = timedelta(0)
    author_lap_times: List[timedelta] = field(default_factory=list)
    silver_medal_time: timedelta = timedelta(0)
    gold_medal_time: timedelta = timedelta(0)
    laps: int = 0
    private: bool = False
    nova_level: bool = False

    @classmethod
    def read(cls, r: Reader) -> "LocalLevel":
        return cls(
            serialization_version=read_i32(r),
            level_id=read_uuid(r),
            level_version=read_i32(r),
            level_name=read_string(r),
            thumbnail=read_string(r),
            creation_date=read_datetime(r),
            update_date=read_datetime(r),
            author_time=read_duration(r),
            author_lap_times=read_vec(r, read_duration),
            silver_medal_time=read_duration(r),
            gold_medal_time=read_duration(r),
            laps=read_i32(r),
            private=read_bool(r),
            nova_level=read_bool(r),
        )

    def write(self, w: Writer) -> None:
        write_i32(w, self.serialization_version)
        write_uuid(w, self.level_id)
        write_i32(w, self.level_version)
        write_string(w, self.level_name)
        write_string(w, self.thumbnail)
        write_datetime(w, self.creation_date)
        write_datetime(w, self.update_date)
        write_duration(w, self.author_time)
        write_vec(w, self.author_lap_times, write_duration)
        write_duration(w, self.silver_medal_time)
        write_duration(w, self.gold_medal_time)
        write_i32(w, self.laps)
        write_bool(w, self.private)
        write_bool(w, self.nova_level)

    @classmethod
    def default_with_id(cls, level_id: uuid.UUID) -> "LocalLevel":
        now = DateTime.now()
        return cls(
            serialization_version=23,
            level_id=level_id,
            level_name="New level",
            creation_date=now,
            update_date=now,
            laps=1,
            nova_level=True,
            level_version=1,
            private=False,
        )
