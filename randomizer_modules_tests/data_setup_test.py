"""Tests for reading the wiki's cards (saved List of cards page or JSON export)."""

import json

import pandas as pd
import pytest

from random_kingdominion.utils.data_setup import (
    add_image_paths,
    find_new_wiki_cards,
    read_wiki_card_list,
)


def _icon(kind: str, alt: str) -> str:
    """An icon as the wiki renders it: the picture plus a hidden copy of its value."""
    return (
        f'<span class="{kind}-icon"><span typeof="mw:File"><span>'
        f'<img alt="{alt}" src="x.png"/></span></span></span>'
        f'<span style="font-size: 0">{alt}</span>'
    )


def _card_row(
    name: str, card_set: str, types: str, cost: str, text: str, edition: str = ""
) -> str:
    popup = '<span class="noprint"><img src="200px-card.jpg"/></span>'
    if edition:
        edition = f', <abbr title="Only in this edition">{edition}</abbr>'
    return (
        f'<tr><td><span class="card-popup"><a href="#">{name}</a>{popup}</span></td>'
        f'<td><span class="card-popup"><a href="#">{card_set}</a>{popup}</span>'
        f"{edition}</td><td>{types}</td><td>{cost}</td><td>{text}</td></tr>"
    )


# The table class as saved by a browser, after the wiki's sorting script ran.
_SAVED_PAGE = (
    '<html><body><table class="wikitable sortable jquery-tablesorter">'
    "<tr><th>Name</th><th>Set</th><th>Types</th><th>Cost</th><th>Text</th></tr>"
    + _card_row(
        "Artisan",
        "Dominion",
        "Action",
        _icon("coin", "$6"),
        f"Gain a card costing up to {_icon('coin', '$5')}.<p>Put a card onto "
        "your deck.</p>",
        edition="2E",
    )
    + _card_row(
        "Lab Rats",
        "Arcana",
        "Action-Attack",
        _icon("coin", "$4"),
        "<b>+2\xa0Cards</b><p>Trash a card from your hand.</p><hr/>When you trash"
        " this, <b>+1\xa0Card</b>.",
    )
    + _card_row(
        "Golem", "Alchemy", "Action", _icon("coin", "$4") + _icon("coin", "P"), ""
    )
    + _card_row(
        "Fortune",
        "Empires",
        "Treasure",
        _icon("coin", "$8") + _icon("debt", "8D"),
        f"When you discard this, <b>+{_icon('debt', '6D')}</b>.",
    )
    + _card_row("Harem", "Intrigue", "Treasure-Victory", _icon("coin", "$6"), "")
    + "</table></body></html>"
)


def test_saved_card_list_is_parsed(tmp_path):
    html_path = tmp_path / "List_of_cards.html"
    html_path.write_text(_SAVED_PAGE, encoding="utf-8")
    df = read_wiki_card_list(html_path).set_index("Name")

    # Harem is the former name of Farm
    assert df.index.tolist() == ["Artisan", "Lab Rats", "Golem", "Fortune", "Farm"]
    assert df.loc["Artisan", "Expansion"] == "Base, 2E"
    assert df.loc["Lab Rats", "Types"] == "Action - Attack"
    # Costs are only in the icons' alt texts, each followed by a hidden copy
    assert df["Cost"].tolist() == ["$6", "$4", "$4P", "$8 8D", "$6"]
    assert df.loc["Artisan", "Text"] == (
        "Gain a card costing up to $5. Put a card onto your deck."
    )
    assert df.loc["Lab Rats", "Text"] == (
        "+2 Cards Trash a card from your hand. When you trash this, +1 Card."
    )
    assert df.loc["Fortune", "Text"] == "When you discard this, +6D."


def _json_card(name: str, types: list[str], cost: int | None, text: str) -> dict:
    return {
        "Name": name,
        "Expansion": "Arcana",
        "Types": types,
        "Cost Coin": cost,
        "Cost Extra": None,
        "Instructions": text,
    }


def test_json_export_is_parsed(tmp_path):
    """The export has escaped wikitext instead of the rendered page's HTML."""
    coin = (
        "&lt;span class=&quot;coin-icon&quot;&gt;[[File:Coin4.png|16px|link=|alt=$4]]"
        "&lt;/span&gt;&lt;span style=&quot;font-size: 0&quot;&gt;$4&lt;/span&gt;"
    )
    bold = "&#039;&#039;&#039;"
    cards = [
        _json_card(
            "Potter",
            ["Action", "Learning"],
            4,
            f"Gain a card costing up to {coin}. If you already have, "
            "[[File:Book.png|16px|alt=\U0001f56e]].&lt;p&gt;"
            "&#039;&#039;Study: Pottery&#039;&#039;",
        ),
        _json_card("Pottery", ["Study"], None, "Cards cost less."),
        _json_card(
            "Witch&#039;s Tower",
            ["Action"],
            1,
            f"{bold}+1&amp;nbsp;Action{bold}&lt;p&gt;Trash this.&lt;hr "
            "style=&quot;width:66%;&quot; /&gt;Worth 5&amp;#x200A;"
            "[[File:VP.png | 14px |  | link=Victory point | alt=VP]].",
        ),
    ]
    path = tmp_path / "cards.json"
    path.write_text(json.dumps(cards), encoding="utf-8")
    df = read_wiki_card_list(path).set_index("Name")

    assert df.index.tolist() == ["Potter", "Pottery", "Witch's Tower"]
    assert df["Types"].tolist() == ["Action - Learning", "Study", "Action"]
    assert df["Cost"].tolist() == ["$4", "", "$1"]
    assert df["Text"].tolist() == [
        "Gain a card costing up to $4. If you already have, \U0001f56e. Study: Pottery",
        "Cards cost less.",
        "+1 Action Trash this. Worth 5 VP.",
    ]


def test_json_export_marks_the_cost_of_non_supply_cards(tmp_path):
    card = _json_card("Cart", ["Action"], 4, "+1 Card") | {"Cost Extra": "*"}
    path = tmp_path / "cards.json"
    path.write_text(json.dumps([card]), encoding="utf-8")
    assert read_wiki_card_list(path)["Cost"].tolist() == ["$4*"]


def test_only_cards_missing_in_the_raw_data_are_new():
    raw_df = pd.DataFrame(
        {
            "Name": ["Village"],
            "Expansion": ["Base"],
            "Cards": ["+1"],
            "ImagePath": ["x"],
        }
    )
    wiki_df = pd.DataFrame(
        {"Name": ["Village", "Lab Rats"], "Expansion": ["Base"] * 2, "Text": ["", ""]}
    )
    new = find_new_wiki_cards(raw_df, wiki_df)
    assert new.columns.tolist() == ["Name", "Expansion", "Cards"]
    assert new["Name"].tolist() == ["Lab Rats"]


def test_page_without_card_table_is_rejected(tmp_path):
    html_path = tmp_path / "bot_check.html"
    html_path.write_text("<html><body>Making sure you're not a bot!</body></html>")
    with pytest.raises(ValueError, match="card table"):
        read_wiki_card_list(html_path)


def test_image_paths_follow_expansion_and_name():
    df = pd.DataFrame({"Name": ["Village", "Fake Card"], "Expansion": ["Base, 2E"] * 2})
    assert add_image_paths(df)["ImagePath"].tolist() == [
        "Base_2E/Village.jpg",
        "Base_2E/Fake_Card.jpg",
    ]


def test_image_paths_have_no_spaces_in_the_expansion_folder():
    """The folders are e.g. Rising_Sun; the paths used to keep the space and
    relied on the app replacing it when loading the data."""
    df = pd.DataFrame(
        {
            "Name": ["Rice Broker", "Butcher"],
            "Expansion": ["Rising Sun", "Cornucopia & Guilds, 2E"],
        }
    )
    assert add_image_paths(df)["ImagePath"].tolist() == [
        "Rising_Sun/Rice_Broker.jpg",
        "Cornucopia_&_Guilds_2E/Butcher.jpg",
    ]
