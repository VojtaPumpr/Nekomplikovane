from __future__ import annotations

import unittest
from datetime import date

from xml_parser.timeanchor import get_timezone, parse_offset, to_fhir_datetime


class TimeAnchorTest(unittest.TestCase):
    def test_space_and_t_separator(self) -> None:
        tz = get_timezone("Europe/Prague")
        self.assertEqual(
            to_fhir_datetime("D-2 09:55:00", anchor=date(2020, 1, 6), tz=tz),
            "2020-01-04T09:55:00+01:00",
        )
        self.assertEqual(
            to_fhir_datetime("D+9T10:02:00", anchor=date(2020, 1, 6), tz=tz),
            "2020-01-15T10:02:00+01:00",
        )

    def test_date_only(self) -> None:
        parsed = parse_offset("D+0")
        self.assertFalse(parsed.has_time)
        self.assertEqual(parsed.days, 0)

    def test_invalid_value_raises(self) -> None:
        with self.assertRaises(ValueError):
            parse_offset("2020-01-01")


if __name__ == "__main__":
    unittest.main()
