# parse-ecma404

Bounded, source-aware ECMA-404 JSON parsing for Python 3.14+, with no runtime
dependencies.

```python
from parse_ecma404 import loads, parse

document = parse('{"answer": 42, "valid": true}')
assert document.value == {"answer": 42, "valid": True}
assert document.source == '{"answer": 42, "valid": true}'
assert loads("[1, 2, 3]") == [1, 2, 3]
```

`parse()` returns a `Document` containing the decoded Python value, the
unchanged source, and its source span. `loads()` returns only the decoded value.
Invalid input raises `ParseError`, with a stable error code and a zero-based
source position alongside one-based line and column values. The parser rejects
Python's non-standard `NaN` and `Infinity` constants and enforces configurable
source-size, value-count, and nesting limits.

See the [API guide](https://github.com/wispsy/parse-ecma404/blob/main/docs/api.md)
and [supported syntax](https://github.com/wispsy/parse-ecma404/blob/main/docs/supported-syntax.md)
for details.
