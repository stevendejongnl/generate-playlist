import logging

import pytest

from playlist_generator.timefmt import to_amsterdam, use_amsterdam_in_logs


def test_winter_iso_time_is_one_hour_ahead_of_utc():
    assert to_amsterdam("2026-12-23T13:50:00Z") == "2026-12-23 14:50"


def test_summer_iso_time_is_two_hours_ahead_of_utc():
    assert to_amsterdam("2026-07-01T13:50:00.322Z") == "2026-07-01 15:50"


def test_unix_timestamp_uses_amsterdam_time():
    assert to_amsterdam(1798033800.0) == "2026-12-23 14:50"


def test_missing_value_shows_a_dash():
    assert to_amsterdam(None) == "-"


def test_log_lines_use_amsterdam_time():
    use_amsterdam_in_logs()
    record = logging.LogRecord("x", logging.INFO, "f", 1, "m", None, None)
    record.created = 1798033800.0

    line = logging.Formatter("%(asctime)s").format(record)

    assert line.startswith("2026-12-23 14:50:00")
