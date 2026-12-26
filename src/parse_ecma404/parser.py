"""Bounded ECMA-404 JSON parsing backed by Python's standard-library decoder."""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass
from typing import NoReturn

from .nodes import Document, JsonValue, SourceSpan


class ParseError(ValueError):
    """Invalid JSON or an exceeded resource limit with a source location."""

    def __init__(
        self,
        message: str,
        line: int,
        column: int,
        code: str = "invalid-json",
        position: int | None = None,
    ) -> None:
        self.message = message
        self.line = line
        self.column = column
        self.code = code
        self.position = position
        super().__init__(f"{message} at line {line}, column {column}")


@dataclass(frozen=True, slots=True)
class ParseOptions:
    """Resource limits applied to one parse operation."""

    max_characters: int = 1_000_000
    max_nodes: int = 100_000
    max_depth: int = 64

    def __post_init__(self) -> None:
        for field in ("max_characters", "max_nodes", "max_depth"):
            value = getattr(self, field)
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"{field} must be an integer")
            if value < 1:
                raise ValueError(f"{field} must be at least 1")


_NON_JSON_CONSTANT = object()
_NUMBER = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?")


class _IntegerConversionLimit(ValueError):
    def __init__(self, position: int) -> None:
        self.position = position
        super().__init__("integer conversion limit exceeded")


def parse(source: str, options: ParseOptions = ParseOptions()) -> Document:
    """Parse ECMA-404 JSON *source* while retaining it exactly."""
    if not isinstance(source, str):
        raise TypeError("source must be str")
    if not isinstance(options, ParseOptions):
        raise TypeError("options must be ParseOptions")
    if len(source) > options.max_characters:
        _raise_limit(
            source,
            0,
            f"source exceeds the {options.max_characters}-character limit",
        )

    _check_source_limits(source, options.max_depth, options.max_nodes)

    def parse_integer(token: str) -> int:
        try:
            return int(token)
        except ValueError as error:
            position = _find_number_position(source, token)
            if position is None:
                raise RuntimeError("could not locate the rejected integer token") from error
            raise _IntegerConversionLimit(position) from error

    try:
        value = json.loads(
            source,
            parse_constant=lambda _value: _NON_JSON_CONSTANT,
            parse_int=parse_integer,
        )
    except json.JSONDecodeError as error:
        line, column = _line_column(source, error.pos)
        raise ParseError(
            error.msg,
            line,
            column,
            position=error.pos,
        ) from error
    except _IntegerConversionLimit as error:
        _raise_limit(
            source,
            error.position,
            "integer exceeds Python's decimal-digit conversion limit",
        )
    except RecursionError:
        _raise_limit(source, 0, "document exceeds the parser nesting limit")

    _check_no_non_json_constants(source, value)
    _check_value_limits(source, value, options)
    end_line, end_column = _line_column(source, len(source))
    return Document(
        value=value,
        source=source,
        span=SourceSpan(0, len(source), 1, 1, end_line, end_column),
    )


def loads(source: str, options: ParseOptions = ParseOptions()) -> JsonValue:
    """Parse *source* and return the decoded Python value."""
    return parse(source, options).value


def _check_source_limits(source: str, max_depth: int, max_nodes: int) -> None:
    depth = 0
    nodes = 0
    constants = ("-Infinity", "NaN", "Infinity")
    index = 0

    while index < len(source):
        char = source[index]
        if char == '"':
            end = _string_end(source, index)
            if (
                _is_value_boundary_before(source, index)
                and _next_non_whitespace(source, end + 1) != ":"
            ):
                nodes = _add_node(source, index, nodes, max_nodes)
            if end == len(source):
                break
            index = end + 1
            continue

        if char in "[{" and _is_value_boundary_before(source, index):
            nodes = _add_node(source, index, nodes, max_nodes)
            depth += 1
            if depth > max_depth:
                _raise_limit(
                    source,
                    index,
                    f"document exceeds the {max_depth}-level nesting limit",
                )
        elif char in "]}" and depth:
            depth -= 1

        if _is_value_boundary_before(source, index):
            constant = next(
                (
                    token
                    for token in constants
                    if source.startswith(token, index)
                    and _is_value_boundary_after(source, index + len(token))
                    and _next_non_whitespace(source, index + len(token)) != ":"
                ),
                None,
            )
            if constant is not None:
                raise ParseError(
                    f"non-standard JSON constant {constant!r}",
                    *_line_column(source, index),
                    "invalid-constant",
                    index,
                )
            literal = next(
                (
                    token
                    for token in ("true", "false", "null")
                    if source.startswith(token, index)
                    and _is_value_boundary_after(source, index + len(token))
                ),
                None,
            )
            number = _NUMBER.match(source, index)
            if literal is not None:
                nodes = _add_node(source, index, nodes, max_nodes)
                index += len(literal)
                continue
            if number is not None and _is_value_boundary_after(source, number.end()):
                nodes = _add_node(source, index, nodes, max_nodes)
                integer_limit = sys.get_int_max_str_digits()
                integer = number.group()
                if (
                    integer_limit
                    and "." not in integer
                    and "e" not in integer.lower()
                    and len(integer.lstrip("-")) > integer_limit
                ):
                    _raise_limit(
                        source,
                        index,
                        f"integer exceeds Python's {integer_limit}-digit conversion limit",
                    )
                index = number.end()
                continue

        index += 1


def _add_node(source: str, position: int, nodes: int, max_nodes: int) -> int:
    nodes += 1
    if nodes > max_nodes:
        _raise_limit(source, position, f"document exceeds the {max_nodes}-node limit")
    return nodes


def _string_end(source: str, start: int) -> int:
    index = start + 1
    while index < len(source):
        if source[index] == "\\":
            index += 2
        elif source[index] == '"':
            return index
        else:
            index += 1
    return len(source)


def _find_number_position(source: str, token: str) -> int | None:
    index = 0
    while index < len(source):
        if source[index] == '"':
            end = _string_end(source, index)
            if end == len(source):
                return None
            index = end + 1
            continue
        if _is_value_boundary_before(source, index):
            number = _NUMBER.match(source, index)
            if (
                number is not None
                and number.group() == token
                and _is_value_boundary_after(source, number.end())
            ):
                return index
        index += 1
    return None


def _is_value_boundary_before(source: str, position: int) -> bool:
    if position == 0:
        return True
    previous = source[position - 1]
    return previous in " \t\r\n[,{:"


def _is_value_boundary_after(source: str, position: int) -> bool:
    return position == len(source) or source[position] in " \t\r\n,]}"


def _next_non_whitespace(source: str, position: int) -> str | None:
    while position < len(source) and source[position] in " \t\r\n":
        position += 1
    return source[position] if position < len(source) else None


def _check_no_non_json_constants(source: str, value: JsonValue) -> None:
    pending = [value]
    while pending:
        current = pending.pop()
        if current is _NON_JSON_CONSTANT:
            for constant in ("-Infinity", "NaN", "Infinity"):
                position = _find_constant(source, constant)
                if position >= 0:
                    line, column = _line_column(source, position)
                    raise ParseError(
                        f"non-standard JSON constant {constant!r}",
                        line,
                        column,
                        "invalid-constant",
                        position,
                    )
            raise ParseError("non-standard JSON constant", 1, 1, "invalid-constant", 0)
        if isinstance(current, dict):
            pending.extend(current.values())
        elif isinstance(current, list):
            pending.extend(current)


def _check_value_limits(
    source: str,
    value: JsonValue,
    options: ParseOptions,
) -> None:
    nodes = 0
    pending: list[tuple[JsonValue, int]] = [(value, 0)]
    while pending:
        current, depth = pending.pop()
        nodes += 1
        if nodes > options.max_nodes:
            _raise_limit(
                source,
                0,
                f"document exceeds the {options.max_nodes}-node limit",
            )
        if isinstance(current, (dict, list)):
            container_depth = depth + 1
            if container_depth > options.max_depth:
                _raise_limit(
                    source,
                    0,
                    f"document exceeds the {options.max_depth}-level nesting limit",
                )
            children = current.values() if isinstance(current, dict) else current
            pending.extend((child, container_depth) for child in children)


def _find_constant(source: str, constant: str) -> int:
    position = 0
    while True:
        position = source.find(constant, position)
        if position < 0:
            return -1
        if (
            _is_value_boundary_before(source, position)
            and _is_value_boundary_after(source, position + len(constant))
        ):
            return position
        position += 1


def _raise_limit(source: str, position: int, message: str) -> NoReturn:
    line, column = _line_column(source, position)
    raise ParseError(message, line, column, "limit-exceeded", position)


def _line_column(source: str, position: int) -> tuple[int, int]:
    prefix = source[:position]
    last_newline = max(prefix.rfind("\n"), prefix.rfind("\r"))
    line = prefix.count("\n") + prefix.count("\r") - prefix.count("\r\n") + 1
    return line, position - last_newline
