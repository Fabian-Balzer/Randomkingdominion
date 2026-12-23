"""Tests for expanding placeholders like 'Loot' in the combo data."""

import pandas as pd
import pytest

from random_kingdominion.utils.interaction_setup.combo_util import (
    _set_up_replacements_for_combos,
    set_up_all_replacements,
)
from random_kingdominion.utils.kingdom_helper_funcs import sanitize_cso_name


def _combo_df(pair: str, description: str) -> pd.DataFrame:
    """A combo row as get_combo_df prepares it."""
    cso1, cso2 = (sanitize_cso_name(cso) for cso in sorted(pair.split("/")))
    return pd.DataFrame(
        {
            "CSO1/CSO2": [pair],
            "CSO1": [cso1],
            "CSO2": [cso2],
            "Type": ["Weak Synergy"],
            "Description": [description],
            "temp_ident": [f"{cso1}/{cso2}"],
        }
    )


@pytest.mark.parametrize(
    "pair, placeholder, replacements, expected",
    [
        # Several words: sanitized to 'duration_attack', which used to be kept as
        # the other CSO (pairs like 'duration_attack/sea_witch')
        (
            "Witch's Apprentice/Duration Attack",
            "Duration Attack",
            ["sea_witch", "bridge_troll"],
            ["bridge_troll/witchs_apprentice", "sea_witch/witchs_apprentice"],
        ),
        ("Keep/Loot", "Loot", ["pickaxe"], ["keep/pickaxe"]),
    ],
)
def test_placeholders_are_replaced_by_each_cso(
    pair, placeholder, replacements, expected
):
    df = _combo_df(pair, f"Something about {{{placeholder}}}.")
    result = _set_up_replacements_for_combos(df, placeholder, replacements)
    assert sorted(result["temp_ident"]) == expected
    assert not result["Description"].str.contains("{", regex=False).any()


def test_cart_stands_for_every_card_gaining_carts():
    df = _combo_df("Harsh Winter/Cart", "Gaining Carts with {Cart} is punishing.")
    result = set_up_all_replacements(df).set_index("temp_ident")
    expected = ["bourg", "carriage_house", "transportation", "trinkets"]
    assert {"/".join(sorted([cso, "harsh_winter"])) for cso in expected} <= set(
        result.index
    )
    assert result.loc["bourg/harsh_winter", "Description"] == (
        "Gaining Carts with Bourg is punishing."
    )


def test_cards_with_cart_in_their_name_are_no_placeholder():
    df = _combo_df("Death Cart/Fortress", "Fortress is a great target.")
    assert set_up_all_replacements(df)["temp_ident"].tolist() == ["death_cart/fortress"]
