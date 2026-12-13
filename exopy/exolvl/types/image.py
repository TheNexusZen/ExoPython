"""Image data.

The Rust crate has an optional ``image`` feature that decodes images with the
``image`` crate.  This port mirrors the default (feature disabled) build, where
an ``Image`` is simply the raw, length-prefixed byte buffer stored in the file.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..binary import Reader, Writer, read_bytes, write_bytes


@dataclass(frozen=True)
class Image:
    """Raw image bytes."""

    data: bytes = b""

    @classmethod
    def read(cls, r: Reader) -> "Image":
        return cls(read_bytes(r))

    def write(self, w: Writer) -> None:
        write_bytes(w, self.data)

    def __bytes__(self) -> bytes:
        return self.data
