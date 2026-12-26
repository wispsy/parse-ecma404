<table>
  <tr>
    <td valign="middle">
      <img src="https://raw.githubusercontent.com/wispsy/parse-ecma404/main/docs/assets/parse-ecma404-avatar.png" width="75" alt="parse-ecma404 mark" />
    </td>
    <td valign="middle">
      <h1>parse-ecma404</h1>
      <a href="#development"><img src="https://img.shields.io/badge/CI%20%F0%9F%8D%91-private-blue" alt="CI 🍑 | private" /></a>
      <a href="https://pypi.org/project/parse-ecma404/"><img src="https://img.shields.io/pypi/v/parse-ecma404" alt="pypi | version" /></a>
      <a href="#quickstart"><img src="https://img.shields.io/badge/python-3.14%2B-blue" alt="python | 3.14+" /></a>
    </td>
  </tr>
</table>

Bounded, source-aware ECMA-404 JSON parsing for Python 3.14+, with no runtime
dependencies.

## Quickstart

```sh
python -m pip install parse-ecma404
```

In an existing [evok](https://github.com/wispsy/evok) project:

```sh
ev add parse-ecma404
ev install
```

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

## Development

Run the locked verifier with CPython 3.14:

```sh
python scripts/verify.py --mode all --reports /tmp/parse-ecma404-reports
```

See [release instructions](https://github.com/wispsy/parse-ecma404/blob/main/docs/releasing.md).

## License

[MIT](https://github.com/wispsy/parse-ecma404/blob/main/LICENSE).
