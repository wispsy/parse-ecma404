# Supported syntax

The parser accepts JSON text as defined by ECMA-404 and decodes it into ordinary
Python values: dictionaries, lists, strings, integers, floats, booleans, and
`None`. Any JSON value may appear at the document root. Whitespace is limited
to the four JSON whitespace characters: space, tab, line feed, and carriage
return.

It rejects Python decoder extensions such as `NaN`, `Infinity`, and
`-Infinity`, as well as Python literal forms, leading-zero numbers, trailing
commas, and trailing non-whitespace data. Object member names are not required
to be unique by ECMA-404; duplicate names are therefore accepted and, as with
Python's standard decoder, the last value is retained.

Parsing is bounded by the source-length, decoded-value-count, and nesting
limits in `ParseOptions`. The input must be a `str`; byte decoding and
serialization are outside this package's scope. Integer tokens beyond the
running Python interpreter's configured decimal-digit conversion limit also
raise `ParseError` with code `limit-exceeded`.
