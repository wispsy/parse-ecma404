"""A bounded, source-aware ECMA-404 JSON parser with no runtime dependencies."""

from .nodes import Document, JsonValue, SourceSpan
from .parser import ParseError, ParseOptions, loads, parse

__all__ = [
    "Document",
    "JsonValue",
    "ParseError",
    "ParseOptions",
    "SourceSpan",
    "loads",
    "parse",
]
