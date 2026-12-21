"""Tests for the helpers on Series with list-like entries."""

import doctest

import pandas as pd
import pytest

from random_kingdominion.constants import ALL_CSOS
from random_kingdominion.cso_series_utils import (
    listlike_contains_all,
    listlike_contains_any,
)


@pytest.mark.parametrize(
    "value_list, expected",
    [
        (["Action", "Attack"], [True, False, False, True]),
        # The order of the values doesn't matter
        (("Attack", "Action"), [True, False, False, True]),
        (["Duration"], [False, False, False, True]),
        # Repeated values count once (np.intersect1d dropped them, so this was
        # always False)
        (["Attack", "Attack"], [True, False, False, True]),
        (["Night"], [False, False, False, False]),
        # Every entry contains all of no values
        ([], [True, True, True, True]),
    ],
)
def test_listlike_contains_all(value_list, expected):
    series = pd.Series(
        [
            ["Action", "Attack"],
            ["Action"],
            [],
            ("Action", "Duration", "Attack"),
        ],
        index=["militia", "village", "nothing", "sea_witch"],
    )
    mask = listlike_contains_all(series, value_list)
    assert mask.tolist() == expected
    assert mask.index.tolist() == series.index.tolist()


@pytest.mark.parametrize(
    "value_list, expected",
    [
        (["Duration", "Night"], [False, False, False, True]),
        (("Night", "Attack"), [True, False, False, True]),
        (["Night"], [False, False, False, False]),
        ([], [False, False, False, False]),
    ],
)
def test_listlike_contains_any(value_list, expected):
    series = pd.Series(
        [["Action", "Attack"], ["Action"], [], ("Action", "Duration", "Attack")]
    )
    mask = listlike_contains_any(series, value_list)
    assert mask.tolist() == expected
    assert mask.dtype == bool


def test_listlike_contains_any_on_an_empty_series_is_a_bool_mask():
    """An empty object mask would select columns instead of rows."""
    mask = listlike_contains_any(pd.Series([], dtype=object), ["Attack"])
    assert mask.dtype == bool


def test_listlike_contains_all_finds_duration_attacks():
    mask = listlike_contains_all(ALL_CSOS["Types"], ["Duration", "Attack"])
    duration_attacks = set(ALL_CSOS[mask].index)
    assert {"sea_witch", "bridge_troll", "samurai"} <= duration_attacks
    # Only one of the two types
    assert not {"militia", "caravan", "witch"} & duration_attacks


def test_docstring_example_of_listlike_contains_all():
    # Only this one: the other helpers' examples aren't runnable doctests
    globs = {"pd": pd, "listlike_contains_all": listlike_contains_all}
    runner = doctest.DocTestRunner()
    for test in doctest.DocTestFinder().find(listlike_contains_all, globs=globs):
        runner.run(test)
    assert runner.summarize(verbose=False).attempted == 2
    assert runner.summarize(verbose=False).failed == 0
