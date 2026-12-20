"""Tests for registering Dailies (random_kingdominion.scripting.daily_creation)."""

import doctest

from random_kingdominion.scripting import daily_creation


def test_docstring_examples():
    assert doctest.testmod(daily_creation).failed == 0


def test_missing_dates_get_empty_entries_across_months():
    kingdoms = {"2026-11-29": "village", "2026-12-02": "smithy", "2026-12-01": ""}
    daily_creation._add_missing_dates(kingdoms)
    assert kingdoms == {
        "2026-11-29": "village",
        "2026-11-30": "",
        "2026-12-01": "",
        "2026-12-02": "smithy",
    }


def test_missing_dates_keep_existing_entries_and_handle_empty_input():
    kingdoms = {"2026-12-16": "village", "2026-12-17": "moat"}
    daily_creation._add_missing_dates(kingdoms)
    assert kingdoms == {"2026-12-16": "village", "2026-12-17": "moat"}
    empty: dict[str, str] = {}
    daily_creation._add_missing_dates(empty)
    assert empty == {}
