# API

`parse_ecma404` accepts a JSON text as a Python `str` and exports:

- `parse(source, options=ParseOptions()) -> Document`
- `loads(source, options=ParseOptions()) -> JsonValue`
- `ParseError`, `ParseOptions`, `Document`, `SourceSpan`, and `JsonValue`

`Document.value` is the decoded value, `Document.source` is the exact original
text, and `Document.span` covers the entire source. Source offsets count Unicode
code points; line and column numbers are one-based. `Document.to_json()` returns
the retained source unchanged.

`ParseError` is a `ValueError` with `message`, `code`, `position`, `line`, and
`column` attributes. `position` is a zero-based source offset. Syntax errors use
`invalid-json`; Python's non-standard `NaN` and `Infinity` constants use
`invalid-constant`; configured resource limits and the interpreter's integer
conversion limit use `limit-exceeded`.

The frozen `ParseOptions` dataclass provides positive limits:

| Option | Default | Meaning |
|---|---:|---|
| `max_characters` | 1,000,000 | Maximum source code points |
| `max_nodes` | 100,000 | Maximum decoded values, including the root |
| `max_depth` | 64 | Maximum nested array/object levels |

Both entry points accept `options` positionally or by keyword. Non-string
sources and non-`ParseOptions` options raise `TypeError`.
