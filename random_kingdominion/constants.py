"""Module containing constants, not to be modified!"""

import ast
import os
import re
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Literal

import pandas as pd

from .cso_frame_utils import get_unique_entries_of_list_column
from .cso_series_utils import listlike_contains


def read_dataframe_from_file(fpath: str | Path, eval_lists=False):
    """Read a dataframe"""
    if os.path.isfile(fpath):
        df = pd.read_csv(fpath, sep=";", header=0)
        if eval_lists:
            for colname in df.columns:
                if "type" in colname.lower() or colname == "Extra Components":
                    # Make sure we properly handle lists
                    df[colname] = df[colname].apply(ast.literal_eval)
    else:
        raise FileNotFoundError(
            2, f"Couldn't find the file at {fpath}, please download it first."
        )
    return df


def extract_and_convert_cost(value: str) -> int:
    """Extract the first number from a string and convert it to an integer."""
    # Use regular expression to find all digits in the string
    numbers = re.findall(r"\d+", str(value))
    if numbers:
        # Convert the first found number to integer
        return int(numbers[0])
    else:
        # Return some default value or raise an error if no number is found
        return 0  # or use `raise ValueError(f"No numbers found in '{value}'")` for stricter handling


def _init_main_df():
    """Sets up the main DataFrame."""
    # category_types = [qual + "_quality" for qual in QUALITIES_AVAILABLE]
    category_types = ["Expansion"]
    unnecessary_cols = [
        "Actions / Villagers",
        "Cards",
        "Buys",
        "Coins / Coffers",
        "Trash / Return",
        "Exile",
        "Junk",
        "Gain",
        "Victory Points",
    ]
    df = read_dataframe_from_file(FPATH_CARD_DATA, True)
    df["index_name"] = df["Name"].str.lower().str.replace(" ", "_").str.replace("'", "")
    df = (
        df.set_index("index_name")
        .astype({cat: "category" for cat in category_types})
        .drop(unnecessary_cols, axis=1)
    )
    # Add interesting boolean columns:
    types_of_interest = [
        "Way",
        "Ally",
        "Liaison",
        "Trait",
        "Action",
        "Treasure",
        "Boon",
        "Hex",
        "Omen",
        "Prophecy",
        "Study",
    ]
    for type_ in types_of_interest:
        df["Is" + type_] = listlike_contains(df.Types, type_)
    df["IsCampaignEffect"] = df.Types.apply(
        lambda x: x[0] in ["Twist", "Stamp", "Setup Effect"]
    )
    df["Sanitized Cost"] = df["Cost"].apply(extract_and_convert_cost)
    return df


# Expansions with a second edition
RENEWED_EXPANSIONS = [
    "Base",
    "Intrigue",
    "Seaside",
    "Hinterlands",
    "Prosperity",
    "Cornucopia",
    "Guilds",
]

EXPANSION_DICT = {
    exp: (
        exp + ", 2E"
        if exp not in ["Cornucopia", "Guilds"]
        else "Cornucopia & Guilds, 2E"
    )
    for exp in RENEWED_EXPANSIONS
}


# Stuff that qualities are available for
QUALITIES_AVAILABLE = [
    "village",
    "draw",
    "thinning",
    "gain",
    "attack",
    "altvp",
    "interactivity",
]


PATH_MODULE = Path(__file__).resolve().parent
"""Path to the random_kingdominion python module."""
PATH_MAIN = PATH_MODULE.parent
"""Main path of the randomizer."""
PATH_CARD_INFO = PATH_MAIN.joinpath("card_info")
PATH_CARD_PICS = PATH_MAIN.joinpath("static/card_pictures")
PATH_ASSETS = PATH_MAIN.joinpath("static")

APP_DOMAIN = "randomkingdominion.streamlit.app"
"""Where the app is deployed, for links and watermarks."""

FPATH_RAW_DATA = PATH_CARD_INFO.joinpath("raw_card_data.csv")
FPATH_CARD_DATA = PATH_CARD_INFO.joinpath("good_card_data.csv")
FPATH_RANDOMIZER_CONFIG = PATH_ASSETS.joinpath("randomization_config.ini")
FPATH_RANDOMIZER_CONFIG_DEFAULTS = PATH_ASSETS.joinpath(
    "randomization_config_default.ini"
)


@dataclass(frozen=True)
class KingdomFiles:
    """The YAML files of the stored kingdom sets, one field per set, named like its
    file, so that a set can also be looked up by name (``getattr(files, name)``)."""

    recommended: Path
    last_100: Path
    tgg_dailies: Path
    reddit_kotw: Path
    fabi_recsets: Path
    campaigns: Path
    matches: Path

    @classmethod
    def from_dir(cls, directory: Path) -> "KingdomFiles":
        """The files of all sets in the given directory (``<set name>.yml``)."""
        return cls(**{f.name: directory.joinpath(f"{f.name}.yml") for f in fields(cls)})


KINGDOM_FILES = KingdomFiles.from_dir(PATH_ASSETS.joinpath("kingdoms"))
"""The stored kingdom sets, e.g. ``KINGDOM_FILES.tgg_dailies``."""


ROTATOR_DICT = {
    "Augurs": ["Herb Gatherer", "Acolyte", "Sorceress", "Sibyl"],
    "Wizards": ["Student", "Conjurer", "Sorcerer", "Lich"],
    "Forts": ["Tent", "Garrison", "Hill Fort", "Stronghold"],
    "Townsfolk": ["Town Crier", "Blacksmith", "Miller", "Elder"],
    "Clashes": ["Battle Plan", "Archer", "Warlord", "Territory"],
    "Odysseys": ["Old Map", "Voyage", "Sunken Treasure", "Distant Shore"],
}

HEIRLOOM_DICT = {
    "Haunted Mirror": "Cemetery",
    "Pouch": "Tracker",
    "Magic Lamp": "Secret Cave",
    "Goat": "Pixie",
    "Pasture": "Shepherd",
    "Cursed Gold": "Pooka",
    "Lucky Coin": "Fool",
}
STUDY_DICT = {
    "Art of Memory": "Archivist",
    "Hunting": "Footman",
    "Mathematics": "Gambler",
    "Pottery": "Potter",
}
"""The Learning card each Study comes with."""
UNIQUEPILE_LIST = ["Castles", "Knights", "Loot", "Ruins"]
LANDSCAPE_LIST = ["Event", "Project", "Way", "Landmark", "Trait"]
EXTENDED_LANDSCAPE_LIST = LANDSCAPE_LIST + ["Ally", "Prophecy", "Study"]
OTHER_OBJ_LIST = [
    "Hex",
    "Boon",
    "State",
    "Artifact",
    "Loot",
    "Stamp",
    "Twist",
    "Setup Effect",
]

SPLITPILE_DICT = {
    "Catapult/Rocks": 3,
    "Encampment/Plunder": 2,
    "Gladiator/Fortune": 3,
    "Sauna/Avanto": 4,
    "Patrician/Emporium": 2,
    "Settlers/Bustling Village": 2,
}
"""Tracks the different split piles, including their costs, as they do not exist in the list of cards."""
SPLITPILE_CARDS = [c for key in SPLITPILE_DICT.keys() for c in key.split("/")]
"""The cards of splitpiles that are 5 cards each."""
SPLIT_CARD_TYPES = [
    "Castle",
    "Knight",
    "Augur",
    "Wizard",
    "Townsfolk",
    "Odyssey",
    "Fort",
    "Clash",
]
"""All card types that denote split piles"""

CARD_TYPES_AVAILABLE = [
    "Action",
    "Attack",
    "Reaction",
    "Treasure",
    "Victory",
    "Duration",
    "Command",
    "Looter",
    "Gathering",
    "Night",
    "Doom",
    "Fate",
    "Reserve",
    # "Traveller",
    "Liaison",
    "Omen",
    "Shadow",
    "Learning",
]
"""Most of the available Card Types, excluding special split pile types, zombies and travellers"""


MECHANICS = [
    "Vanilla Effects",  # CSOs with only +Buy/Action/Card/Coin.
    "Reaction",  # CSOs with the reaction type.
    "Throne",  # CSOs behaving similar to Throne Room.
    "Cantrip",  # CSOs that are cantrips, i.e. somehow provide + 1 Card + 1 Action.
    "Peddler",  # CSOs that are Peddlers.
    "Attack defense",  # CSOs enabling to mitigate attacks.
    "Choice",  # CSOs giving a choice of options.
    "Cost Reduction",  # CSOs lowering costs of other cards (including Quarry etc.)
    "Extra Turn",  # CSOs providing extra turns in some way.
    "Coffers",  # CSOs providing Coffers.
    "Overpay",  # CSOs having the Overpay mechanic.
    "Victory Tokens",  # CSOs providing VP tokens.
    "On-trash",  # CSOs that do something on trash.
    "On-gain",  # CSOs that do something on gain.
    "Split Pile",  # Cards part of a split pile (not rotating).
    "Reserve",  # CSOs with the reserve type.
    "Debt",  # CSOs that can give you debt.
    "Back-to-Action",  # CSOs allowing to return to the Action phase.
    "Heirloom",  # CSOs coming with a Heirloom.
    "Doom/Hexes",  # CSOs able to give out Hexes.
    "Fate/Boons",  # CSOs able to give out Boons.
    "Night",  # CSOs having the night type.
    "Horses",  # CSOs providing Horses.
    "Exile",  # CSOs that exile stuff (+ Island).
    "Villagers",  # CSOs providing Villagers.
    "Rotating Split Pile",  # Cards part of rotating split piles.
    "Liaisons/Allies",  # Allies and Liaisons.
    "Loot",  # CSOs providing Loot.
    "Next time",  # CSOs that have the 'Next Time' mechanic.
    "Shadow",  # Shadow cards.
    "Omens/Prophecies",  # Omens and Prophecies.
]
"""Mechanics or themes in the game."""

ALL_CSOS = _init_main_df()
"""All card-shaped objects as a dataframe."""
ALL_CSOS["Final Expansion"] = ALL_CSOS["Expansion"].apply(
    lambda x: EXPANSION_DICT.get(x, x)
)
# Consolidated into one block per dtype (44 -> 5): every `.loc` of a kingdom's rows
# takes each block, so building a Kingdom got ~1 ms faster, its validity check ~0.7 ms
ALL_CSOS = ALL_CSOS.copy()
EXPANSION_LIST: list[str] = [
    "Base, 1E",
    "Base, 2E",
    "Intrigue, 1E",
    "Intrigue, 2E",
    "Seaside, 1E",
    "Seaside, 2E",
    "Alchemy",
    "Prosperity, 1E",
    "Prosperity, 2E",
    "Cornucopia, 1E",
    "Guilds, 1E",
    "Cornucopia & Guilds, 2E",
    "Hinterlands, 1E",
    "Hinterlands, 2E",
    "Dark Ages",
    "Adventures",
    "Empires",
    "Nocturne",
    "Menagerie",
    "Renaissance",
    "Allies",
    "Plunder",
    "Rising Sun",
    "Arcana",
    "Promo",
]
"""All expansions as a list."""

DEBT_INDUCERS = [
    "Root Cellar",
    "Craftsman",
    "Change",
    "Gold Mine",
    "Imperial Envoy",
    "Litter",
    "Credit",
    "Harsh Winter",
    "Tax",
    "Mountain Pass",
    "Capital",
    "Gladiator/Fortune",
]
COFFER_GIVERS = [
    "Candlestick Maker",
    "Plaza",
    "Merchant Guild",
    "Baker",
    "Butcher",
    "Joust",
    "Huge Turnip",
    "Footpad",
    "Ducat",
    "Patron",
    "Silk Merchant",
    "Swashbuckler",
    "Spices",
    "Villain",
    "Pageant",
    "Guildhall",
    "Exploration",
]

SPECIAL_QUAL_TYPES_AVAILABLE = {
    qual: get_unique_entries_of_list_column(ALL_CSOS, f"{qual}_types")
    for qual in QUALITIES_AVAILABLE
    if qual != "interactivity"
}
"""The qualities for which typization is available, mapped to all available types."""
ALL_CARDS = ALL_CSOS[
    ALL_CSOS["IsInSupply"] & ~ALL_CSOS["IsExtendedLandscape"]
].index.to_list()
"""All supply cards as a big list."""
ALL_LANDSCAPES = ALL_CSOS[(ALL_CSOS["IsExtendedLandscape"])].index.to_list()
"""All landscapes, allies and prophecies in a big list."""


VALID_COMBO_TYPES = ["Rush", "Combo", "Synergy", "Weak Synergy", "Counter", "Nombo"]


def load_combo_or_inter_df(pair_type: Literal["combo", "interaction"]) -> pd.DataFrame:
    """Load all interactions from file."""
    fpath = PATH_CARD_INFO.joinpath(f"good_{pair_type}_data.csv")
    df = read_dataframe_from_file(fpath)
    df["ident"] = df["CSO1"] + "___" + df["CSO2"]  # type: ignore
    df = df[
        df["CSO1"].isin(ALL_CSOS.index) & df["CSO2"].isin(ALL_CSOS.index)
    ].set_index("ident")
    if pair_type == "interaction":
        return df.sort_values(["CSO1", "CSO2"])
    df["type_order"] = df["Type"].apply(lambda x: VALID_COMBO_TYPES.index(x))
    df = df.sort_values(["type_order", "CSO1", "CSO2"]).drop("type_order", axis=1)
    return df


ALL_INTERACTIONS = load_combo_or_inter_df("interaction")
ALL_COMBOS = load_combo_or_inter_df("combo")


class EmptyError(Exception):
    """Empty error for the case that a list is empty."""

    some_test_var = ""
    pass
