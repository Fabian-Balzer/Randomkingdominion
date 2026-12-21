"""Module to help with utilities for Series objects"""

from typing import Sequence

import pandas as pd


def listlike_contains(series: pd.Series, value) -> pd.Series:
    """Check whether the list values of the column contain the given value.

    Parameters
    ----------
    value : Same type as the entries of the list
        The value to search for

    Returns
    -------
    pd.Series
        A boolean Series

    Examples
    --------
        >>> series = pd.Series([["Butter", "Bread"], ["Butter", "Nothing"]])
        >>> series.list.contains("Bread")
    This would return pd.Series([True, False]).
    """
    return series.apply(lambda entries: value in entries)


def listlike_contains_any(series: pd.Series, value_list: Sequence) -> pd.Series:
    """Check whether the list values of the column have overlap with the value_list.

    Parameters
    ----------
    value_list : Same type as the entries of the list
        The values to check for

    Returns
    -------
    pd.Series
        A boolean Series

    Examples
    --------
        >>> series = pd.Series([["Butter", "Bread"], ["Butter", "Nothing"]])
        >>> series.list.contains_any(["Bread", "Nothing"])
    This would return pd.Series([True, True]).
    """
    # A set instead of np.intersect1d, which took ~19 ms instead of ~0.5 ms on
    # ALL_CSOS.Types; the entries have to be list-likes, not single strings
    values = set(value_list)
    return series.apply(lambda entries: not values.isdisjoint(entries)).astype(bool)


def listlike_contains_all(series: pd.Series, value_list: Sequence) -> pd.Series:
    """Check whether the list values of the column contain all values in value_list.

    Parameters
    ----------
    value_list : Same type as the entries of the list
        The values to check for

    Returns
    -------
    pd.Series
        A boolean Series

    Examples
    --------
        >>> series = pd.Series([["Butter", "Bread"], ["Butter", "Nothing"]])
        >>> listlike_contains_all(series, ["Bread", "Butter"]).tolist()
        [True, False]
    """
    # A set instead of np.intersect1d, which drops repeated values (so ["Attack",
    # "Attack"] never matched) and took ~19 ms instead of ~0.5 ms on ALL_CSOS.Types
    values = set(value_list)
    return series.apply(values.issubset).astype(bool)


def listlike_is_empty(series: pd.Series) -> pd.Series:
    """Return a mask with boolean entries that indicate
    whether the entries of the listlike column are empty lists
    """
    return series.apply(lambda entries: len(entries) == 0)
