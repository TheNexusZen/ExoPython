"""The level theme."""

from __future__ import annotations

import enum

from ..binary import Reader, Writer, read_string, write_string
from ..error import InvalidTheme


class Theme(enum.Enum):
    """The theme of a level."""

    MOUNTAINS = "mountains"
    HALLOWEEN = "halloween"
    CHRISTMAS = "christmas"
    CUSTOM = "custom"

    @classmethod
    def read(cls, r: Reader) -> "Theme":
        value = read_string(r)
        try:
            return cls(value)
        except ValueError:
            raise InvalidTheme(value) from None

    def write(self, w: Writer) -> None:
        write_string(w, self.value)
