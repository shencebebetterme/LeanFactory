"""Inputs to the independent, finite calculations on archived observations."""

from dataclasses import dataclass

from ..projects import equal_json as same

__all__ = ["Record", "require", "same"]


@dataclass(frozen=True)
class Record:
    index: int
    raw: dict
    view: object
    status: int
    tag: str
    original: bool


def require(condition, message):
    if not condition:
        raise ValueError(message)
