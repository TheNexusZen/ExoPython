"""Errors that the library can return."""

from __future__ import annotations


class Error(Exception):
    """Base class for all errors raised by this library."""


class WrongMagic(Error):
    """The file doesn't have the correct magic number. ("NYA^")"""

    def __init__(self) -> None:
        super().__init__("wrong magic number")


class InvalidDynamicType(Error):
    """The value of a ``DynamicType`` is invalid."""

    def __init__(self, value: int) -> None:
        self.value = value
        super().__init__(f"invalid dynamic type: {value}")


class InvalidStaticType(Error):
    """The value of a ``StaticType`` is invalid."""

    def __init__(self, value: int) -> None:
        self.value = value
        super().__init__(f"invalid static type: {value}")


class InvalidObjectPropertyType(Error):
    """The value of an ``ObjectProperty`` type is invalid."""

    def __init__(self, value: int) -> None:
        self.value = value
        super().__init__(f"invalid object property type: {value}")


class InvalidOldActionType(Error):
    """The value of an ``OldActionType`` is invalid."""

    def __init__(self, value: int) -> None:
        self.value = value
        super().__init__(f"invalid old action type: {value}")


class InvalidActionType(Error):
    """The value of an ``ActionType`` is invalid."""

    def __init__(self, value: int) -> None:
        self.value = value
        super().__init__(f"invalid action type: {value}")


class InvalidTheme(Error):
    """The theme is invalid."""

    def __init__(self, value: str) -> None:
        self.value = value
        super().__init__(f"invalid theme: {value}")


class LebRead(Error):
    """An error occurred while reading a LEB128 value."""


class Io(Error):
    """An I/O error occurred while reading/writing to a file."""
