"""Public result types for ECMA-404 JSON parsing."""

from dataclasses import dataclass
from typing import TypeAlias

JsonValue: TypeAlias = (
    None | bool | int | float | str | list["JsonValue"] | dict[str, "JsonValue"]
)


@dataclass(frozen=True, slots=True)
class SourceSpan:
    """A half-open range in the original source, measured in code points."""

    start: int
    end: int
    line: int
    column: int
    end_line: int
    end_column: int


@dataclass(frozen=True, slots=True)
class Document:
    """Decoded value together with the exact source that produced it."""

    value: JsonValue
    source: str
    span: SourceSpan

    def to_json(self) -> str:
        """Return the original source without normalizing or re-serializing it."""
        return self.source
