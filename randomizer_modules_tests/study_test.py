"""Learning cards and the Studies they come with (Arcana), e.g. Potter and Pottery.
Studies follow from the cards, like Heirlooms, but are shown as landscapes."""

import re

import pandas as pd
import pytest

import random_kingdominion as rk
from random_kingdominion.constants import STUDY_DICT
from random_kingdominion.kingdom.pool_container import PoolContainer
from random_kingdominion.utils.config import CustomConfigParser

_NINE_CARDS = "village, smithy, militia, moat, market, mine, witch, festival, library"
# As printed by DomBot
_DOMBOT_STR = (
    "Advisor, Animal Fair, Coinage, Cutpurse, Demand, Lab Rats, No Colonies, "
    "No Shelters, Port, Potter, Pottery, Scribe, Sheepdog, Specialist, Stables"
)


def _parse(dombot_str: str) -> rk.Kingdom:
    return rk.Kingdom.from_dombot_csv_string(dombot_str)


def test_study_dict_matches_the_card_texts():
    """A new Learning card needs an entry in STUDY_DICT."""
    raw_df = pd.read_csv(rk.FPATH_RAW_DATA, sep=";", dtype=str)
    learnings = raw_df[raw_df["Types"].str.contains("Learning")]
    studies = {
        re.search(r"Study: (.+)$", text)[1]: name  # type: ignore
        for name, text in zip(learnings["Name"], learnings["Text"])
    }
    assert studies == STUDY_DICT
    assert set(raw_df.loc[raw_df["Types"] == "Study", "Name"]) == set(STUDY_DICT)


def test_studies_are_landscapes_outside_of_the_supply():
    for study, card in STUDY_DICT.items():
        cso = rk.ALL_CSOS.loc[rk.sanitize_cso_name(study)]
        assert cso["IsExtendedLandscape"] and not cso["IsLandscape"]
        assert not cso["IsInSupply"] and not cso["IsRealSupplyCard"]
        assert cso["Extra Components"] == ["Project cubes"]
        learning = rk.ALL_CSOS.loc[rk.sanitize_cso_name(card)]
        assert learning["IsInSupply"]
        assert {study, "Project cubes"} <= set(learning["Extra Components"])


def test_dombot_string_with_a_study():
    kingdom = _parse(_DOMBOT_STR)
    assert kingdom.notes == "" and kingdom.is_valid
    assert len(kingdom.cards) == 10
    assert kingdom.landscapes == ["coinage", "demand"]
    assert kingdom.studies == {"pottery": "potter"}
    assert kingdom.kingdom_landscape_df.index[-1] == "pottery"
    assert kingdom.get_dombot_csv_string() == _DOMBOT_STR


@pytest.mark.parametrize(
    "dombot_str, studies",
    [
        (f"{_NINE_CARDS}, potter", {"pottery": "potter"}),
        (f"{_NINE_CARDS}, pottery", {"pottery": "potter"}),  # Brings its card
        (f"{_NINE_CARDS}, ferryman(potter)", {"pottery": "potter"}),
        (f"{_NINE_CARDS}, ferryman(potter), pottery", {"pottery": "potter"}),
        (
            f"{_NINE_CARDS}, archivist, way_of_the_mouse(footman), hunting",
            {"art_of_memory": "archivist", "hunting": "footman"},
        ),
        (f"{_NINE_CARDS}, chapel", {}),
    ],
)
def test_studies_follow_from_the_cards(dombot_str: str, studies: dict[str, str]):
    kingdom = _parse(dombot_str)
    assert kingdom.studies == studies
    assert kingdom.is_valid
    assert len(kingdom.cards) == 10
    assert not set(studies) & set(kingdom.landscapes)
    reparsed = _parse(kingdom.get_dombot_csv_string())
    assert reparsed == kingdom and reparsed.studies == studies


def test_studies_dont_count_as_landscapes_or_for_the_qualities():
    kingdom = _parse(f"{_NINE_CARDS}, potter, alms, ball, bonfire, borrow")
    assert kingdom.is_valid  # Up to 4 landscapes
    assert "pottery" not in kingdom.full_kingdom_df.index
    # Also if given explicitly, e.g. in a file edited by hand
    assert rk.Kingdom(["potter"], landscapes=["pottery"]) == rk.Kingdom(["potter"])


def test_studies_inside_divine_wind():
    """The piles compare equal with and without the Study, as printing adds it."""
    ten = "village, smithy, militia, moat, market, mine, witch, festival, library"
    base = "mountain_shrine, daimyo, dungeon, infirmary, poet, transmogrify, baker, "
    base += "footpad, lost_city, samurai, amass"
    kingdoms = [
        _parse(f"{base}, divine_wind({ten}, {extra})")
        for extra in ["potter", "pottery", "potter, pottery"]
    ]
    assert kingdoms[0] == kingdoms[1] == kingdoms[2]
    assert kingdoms[0].studies == {}  # Only once the piles join
    assert _parse(kingdoms[0].get_dombot_csv_string()) == kingdoms[0]


def test_studies_are_never_drawn():
    pool_con = PoolContainer(CustomConfigParser(load_default=True))
    keys = [rk.sanitize_cso_name(study) for study in STUDY_DICT] + ["village", "alms"]
    pool_con.main_pool = rk.ALL_CSOS.loc[keys].assign(CSOWeight=1)
    qualities = {qual: 0.0 for qual in rk.QUALITIES_AVAILABLE}
    assert pool_con.pick_next_card(qualities) == "village"
    assert pool_con.pick_next_card(qualities) == ""
    assert pool_con.pick_next_landscape(qualities, False) == "alms"
    assert pool_con.pick_next_landscape(qualities, False) == ""


def test_rerolling_a_learning_card_replaces_its_study():
    randomizer = rk.KingdomRandomizer()
    kingdom = randomizer.reroll_single_cso(_parse(_DOMBOT_STR), "potter")
    assert "potter" not in kingdom.cards and "pottery" not in kingdom.studies
    assert len(kingdom.cards) == 10


def test_required_study_brings_its_learning_card():
    config = CustomConfigParser(load_default=True)
    config.set("General", "required_csos", '["Pottery"]')
    config.set("General", "allow_required_csos_of_other_exps", "True")
    kingdom = rk.KingdomRandomizer(config).randomize_new_kingdom()
    assert "potter" in kingdom.cards and "pottery" in kingdom.studies
    assert len(kingdom.cards) == 10


def test_learning_card_is_shown_on_its_study():
    from random_kingdominion.streamlit_util.common_widgets.kingdom_display import (
        kingdom_as_images as images,
    )

    kingdom = rk.Kingdom(["potter", "village"], landscapes=["alms"])
    assert images.has_kingdom_overlay("pottery", kingdom)
    assert not images.has_kingdom_overlay("potter", kingdom)
    cso = rk.ALL_CSOS.loc["pottery"]
    with_card = images.get_cso_display_image(cso, kingdom)
    without = images.get_cso_display_image(cso, rk.Kingdom([]))
    assert with_card.size == without.size
    assert with_card.tobytes() != without.tobytes()


def _show_kingdom_with_reroll_buttons():
    import streamlit as st

    import random_kingdominion as rk
    from random_kingdominion.streamlit_util.common_widgets.kingdom_display import (
        kingdom_as_images as images,
    )

    st.session_state["show_reroll_buttons"] = True
    kingdom = rk.Kingdom(["potter", "village"], landscapes=["alms"])
    images.st_display_kingdom_images(kingdom, single_reroll_callback=print)


@pytest.mark.slow
def test_studies_have_no_reroll_button():
    """They only change together with their Learning card."""
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_function(_show_kingdom_with_reroll_buttons).run(timeout=30)
    assert not at.exception
    keys = {button.key for button in at.button}
    assert keys == {"reroll_Potter", "reroll_Village", "reroll_Alms"}
