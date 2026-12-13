"""The author replay data."""

from __future__ import annotations

from dataclasses import dataclass

from ..binary import Reader, Writer, read_bytes, write_bytes


@dataclass(frozen=True)
class AuthorReplay:
    """The data for the author time replay."""

    data: bytes = b""

    @classmethod
    def read(cls, r: Reader) -> "AuthorReplay":
        return cls(read_bytes(r))

    def write(self, w: Writer) -> None:
        write_bytes(w, self.data)
