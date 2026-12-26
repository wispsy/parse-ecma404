import unittest
from unittest.mock import patch

from parse_ecma404 import (
    Document,
    JsonValue,
    ParseError,
    ParseOptions,
    SourceSpan,
    loads,
    parse,
)


class ParserTests(unittest.TestCase):
    def test_document_retains_source_and_parses_ecma_values(self) -> None:
        source = (
            '{ "name": "Ada", "active": true, "nothing": null, '
            '"items": [1, -2, 3.5, 6e2] }'
        )

        document = parse(source)

        self.assertIsInstance(document, Document)
        self.assertEqual(
            document.value,
            {
                "name": "Ada",
                "active": True,
                "nothing": None,
                "items": [1, -2, 3.5, 600.0],
            },
        )
        self.assertEqual(document.source, source)
        self.assertEqual(document.to_json(), source)
        self.assertEqual(
            document.span,
            SourceSpan(0, len(source), 1, 1, 1, len(source) + 1),
        )

    def test_loads_returns_typed_json_values(self) -> None:
        value: JsonValue = loads('{"text": "hello", "count": 3}')

        self.assertEqual(value, {"text": "hello", "count": 3})

    def test_accepts_all_json_root_value_forms(self) -> None:
        for source, expected in (
            ("null", None),
            ("true", True),
            ('"text"', "text"),
            ("-4", -4),
            ("[1, {}]", [1, {}]),
            ('{"key": "value"}', {"key": "value"}),
        ):
            with self.subTest(source=source):
                self.assertEqual(loads(source), expected)

    def test_rejects_nonstandard_python_constants_with_position(self) -> None:
        for token in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(token=token):
                source = f'{{"ok": true,\n "bad": {token}}}'
                with self.assertRaises(ParseError) as caught:
                    parse(source)

                self.assertEqual(caught.exception.code, "invalid-constant")
                self.assertEqual(caught.exception.position, source.index(token))
                self.assertEqual(caught.exception.line, 2)

    def test_constant_words_inside_strings_are_not_rejected(self) -> None:
        self.assertEqual(loads('["NaN", "Infinity", "-Infinity"]'), [
            "NaN",
            "Infinity",
            "-Infinity",
        ])

    def test_constant_like_fragments_are_syntax_errors_not_extensions(self) -> None:
        for source in ("NaNx", "xNaN", "trueNaN", "[NaNx]"):
            with self.subTest(source=source):
                with self.assertRaises(ParseError) as caught:
                    parse(source)
                self.assertEqual(caught.exception.code, "invalid-json")

    def test_invalid_json_fails_with_stable_code_and_source_location(self) -> None:
        for source in (
            '{"answer": 1,}',
            '{"answer": 01}',
            '{"answer": +1}',
            "{'answer': 1}",
            '{"answer": "unterminated}',
            "[1 2]",
            "",
            "true false",
            "\ufeff{}",
        ):
            with self.subTest(source=source):
                with self.assertRaises(ParseError) as caught:
                    parse(source)

                self.assertEqual(caught.exception.code, "invalid-json")
                self.assertGreaterEqual(caught.exception.line, 1)
                self.assertGreaterEqual(caught.exception.column, 1)
                self.assertIsNotNone(caught.exception.position)

    def test_error_reports_json_decoder_position(self) -> None:
        source = '{"good": 1,\n "bad": ]}'

        with self.assertRaises(ParseError) as caught:
            parse(source)

        self.assertEqual(caught.exception.position, source.index("]"))
        self.assertEqual(caught.exception.line, 2)
        self.assertEqual(caught.exception.column, 9)

    def test_error_locations_count_standalone_carriage_returns(self) -> None:
        source = '{\r "bad": ]}'

        with self.assertRaises(ParseError) as caught:
            parse(source)

        self.assertEqual(caught.exception.position, source.index("]"))
        self.assertEqual((caught.exception.line, caught.exception.column), (2, 9))

    def test_resource_limits_are_enforced(self) -> None:
        cases = (
            ("source limit", '{"a": true}', ParseOptions(max_characters=4)),
            ("node limit", "[1, 2]", ParseOptions(max_nodes=2)),
            ("nesting limit", "[[[1]]]", ParseOptions(max_depth=2)),
        )
        for label, source, options in cases:
            with self.subTest(label=label):
                with self.assertRaises(ParseError) as caught:
                    parse(source, options)
                self.assertEqual(caught.exception.code, "limit-exceeded")
                self.assertIsNotNone(caught.exception.position)

        self.assertEqual(loads("[1]", ParseOptions(max_depth=1)), [1])
        with self.assertRaisesRegex(ParseError, "nesting limit"):
            parse("[[]]", ParseOptions(max_depth=1))

    def test_integer_conversion_limit_is_reported_at_the_number(self) -> None:
        with patch("parse_ecma404.parser.sys.get_int_max_str_digits", return_value=3):
            with self.assertRaisesRegex(ParseError, "conversion limit") as caught:
                parse('{"large": 1234}')

        self.assertEqual(caught.exception.code, "limit-exceeded")
        self.assertEqual(caught.exception.position, 10)

    def test_integer_conversion_failures_from_decoder_are_mapped_to_source(self) -> None:
        source = '{"text": "1234", "large": 1234}'
        with (
            patch("parse_ecma404.parser.sys.get_int_max_str_digits", return_value=0),
            patch(
                "parse_ecma404.parser.int",
                side_effect=ValueError("conversion limit"),
                create=True,
            ),
            self.assertRaisesRegex(ParseError, "conversion limit") as caught,
        ):
            parse(source)

        self.assertEqual(caught.exception.code, "limit-exceeded")
        self.assertEqual(caught.exception.position, source.rindex("1234"))

    def test_node_limit_is_checked_before_decoding_and_ignores_strings_and_keys(self) -> None:
        with patch("parse_ecma404.parser.json.loads") as decoder:
            with self.assertRaises(ParseError) as caught:
                parse("[1, 2]", ParseOptions(max_nodes=2))
            decoder.assert_not_called()
        self.assertEqual(caught.exception.code, "limit-exceeded")

        self.assertEqual(
            loads('{"text": "[1, 2]", "NaN": "Infinity"}', ParseOptions(max_nodes=3)),
            {"text": "[1, 2]", "NaN": "Infinity"},
        )

    def test_parse_options_require_positive_limits(self) -> None:
        for field in ("max_characters", "max_nodes", "max_depth"):
            with self.subTest(field=field):
                with self.assertRaisesRegex(ValueError, field):
                    ParseOptions(**{field: 0})

    def test_parse_options_reject_non_integer_limits(self) -> None:
        for field in ("max_characters", "max_nodes", "max_depth"):
            for value in (True, 1.5, "2"):
                with self.subTest(field=field, value=value):
                    with self.assertRaisesRegex(TypeError, field):
                        ParseOptions(**{field: value})

    def test_input_and_options_types_are_checked(self) -> None:
        with self.assertRaisesRegex(TypeError, "source must be str"):
            parse(b'{"a": 1}')  # type: ignore[arg-type]
        with self.assertRaisesRegex(TypeError, "options must be ParseOptions"):
            parse("null", None)  # type: ignore[arg-type]

    def test_document_span_covers_empty_whitespace_around_scalar(self) -> None:
        source = " \r\n 42 \t"

        document = parse(source)

        self.assertEqual(document.span.start, 0)
        self.assertEqual(document.span.end, len(source))
        self.assertEqual((document.span.end_line, document.span.end_column), (2, 6))


if __name__ == "__main__":
    unittest.main()
