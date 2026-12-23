from functools import cache
from math import ceil
from typing import Callable

import numpy as np
import pandas as pd
import streamlit as st
from PIL import Image, ImageDraw, ImageOps

from ....kingdom import Kingdom
from ....utils import get_cso_quality_description, sanitize_cso_name
from ....utils.plotting import (
    crop_img_by_percentage,
    crop_landscape_text,
    get_cropped_card_img_without_text,
    load_cso_img_by_key,
    overlay_cutout,
)
from ...constants import ALL_CACHED_CSOS, ST_ICONS
from ...image_util import display_html_image_with_tooltip, img_to_html
from .extra_components_display import st_build_small_extra_component_display

# CSOs that show another pile of the kingdom on top, and the attribute naming that pile
_OVERLAY_SOURCES = {
    "young_witch": "bane_pile",
    "ferryman": "ferryman_pile",
    "riverboat": "riverboat_card",
    "druid": "druid_boons",
    "way_of_the_mouse": "mouse_card",
    "obelisk": "obelisk_pile",
    "approaching_army": "army_pile",
}


def round_corners(img: Image.Image, radius: int, padding_px: int = 10) -> Image.Image:
    img = img.convert("RGBA")
    img = ImageOps.expand(img, border=padding_px, fill=(0, 0, 0, 0))
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle([0, 0, w, h], radius=radius, fill=255)
    img.putalpha(mask)
    return img


def get_cso_display_image(
    cso: pd.Series,
    kingdom: Kingdom,
    full_image: bool = False,
    hide_landscape_text: bool = False,
) -> Image.Image:
    """Compose the image of a CSO as displayed for the given kingdom, including
    overlays for e.g. the Bane, Ferryman, Trait or Obelisk piles.
    Landscapes are shown in full unless `hide_landscape_text` is set, independent of `full_image`.
    """
    cso_key = str(cso.name)
    is_landscape = bool(cso["IsExtendedLandscape"])
    img = (
        load_cso_img_by_key(cso_key)
        if full_image or is_landscape
        else get_cropped_card_img_without_text(cso_key)
    )
    # TODO: Add support for the full image positioning, currently it's ugly.
    if cso_key == "young_witch" and kingdom.bane_pile != "":
        bane_img = get_cropped_card_img_without_text(kingdom.bane_pile)
        img = overlay_cutout(img, bane_img, 0.4, (0.05, 0.4))
    elif cso_key == "ferryman" and kingdom.ferryman_pile != "":
        ferry_img = get_cropped_card_img_without_text(kingdom.ferryman_pile)
        img = overlay_cutout(img, ferry_img, 0.4, (0.55, 0.4))
    elif cso_key == "riverboat" and kingdom.riverboat_card != "":
        riv_img = get_cropped_card_img_without_text(kingdom.riverboat_card)
        img = overlay_cutout(img, riv_img, 0.35, (0.05, 0.4))
    elif cso_key == "druid" and len(kingdom.druid_boons) > 0:
        for i, boon in enumerate(kingdom.druid_boons):
            boon_img = load_cso_img_by_key(boon)
            boon_img = crop_img_by_percentage(boon_img, [0, 0, 1, 0.74])
            boon_img = ImageOps.expand(boon_img, border=3, fill="white")
            height_offset = 0.15 * i
            img = overlay_cutout(img, boon_img, 0.24, (0.56, 0.3 + height_offset))
    elif cso_key == "way_of_the_mouse" and kingdom.mouse_card != "":
        mouse_img = get_cropped_card_img_without_text(kingdom.mouse_card)
        img = overlay_cutout(img, mouse_img, 0.45, (0.65, 0.2))
    elif cso_key == "obelisk" and kingdom.obelisk_pile != "":
        obelisk_img = get_cropped_card_img_without_text(kingdom.obelisk_pile)
        img = overlay_cutout(img, obelisk_img, 0.45, (0.65, 0.2))
    elif cso_key == "approaching_army" and kingdom.army_pile != "":
        army_img = get_cropped_card_img_without_text(kingdom.army_pile)
        img = overlay_cutout(img, army_img, 0.45, (0.65, 0.2))
    if cso_key == kingdom.obelisk_pile:
        obelisk_img = load_cso_img_by_key("obelisk")
        obelisk_img = crop_img_by_percentage(obelisk_img, [0.28, 0, 0.72, 0.1])
        img = overlay_cutout(img, obelisk_img, 0.67, (0.28, 0.78))
    if cso_key == kingdom.bane_pile:
        witch = load_cso_img_by_key("young_witch")
        witch = crop_img_by_percentage(witch, [0.5, 0.1, 0.9, 0.5])
        witch = ImageOps.expand(witch, border=3, fill="white")
        img = overlay_cutout(img, witch, 0.5, (0.77, 0.18))
    if cso_key == kingdom.army_pile:
        army = load_cso_img_by_key("approaching_army")
        army = crop_img_by_percentage(army, [0.3, 0.1, 0.65, 0.65])
        army = ImageOps.expand(army, border=3, fill="white")
        img = overlay_cutout(img, army, 0.45, (0.08, 0.18))
    # Only room for one target or Trait; several only happen in campaigns
    if trait_targets := kingdom.trait_targets.get(cso_key):
        target_img = get_cropped_card_img_without_text(trait_targets[0])
        img = overlay_cutout(img, target_img, 0.45, (0.65, 0.2))
    if learning_card := kingdom.studies.get(cso_key):
        learning_img = get_cropped_card_img_without_text(learning_card)
        img = overlay_cutout(img, learning_img, 0.45, (0.65, 0.2))
    if traits_on_pile := kingdom.get_traits_on(cso_key):
        trait_img = load_cso_img_by_key(traits_on_pile[0])
        trait_img = crop_img_by_percentage(trait_img, [0, 0.12, 0.063, 0.88])
        img = overlay_cutout(img, trait_img, 0.95, (0.01, 0.15))
    if is_landscape and hide_landscape_text:
        # Only now, as the overlay positions above refer to the full landscape image
        img = crop_landscape_text(img, is_trait="Trait" in cso["Types"])
    return round_corners(img, 15)


def has_kingdom_overlay(cso_key: str, kingdom: Kingdom) -> bool:
    """Whether `get_cso_display_image` draws something specific to the kingdom onto
    the CSO, e.g. the Bane on Young Witch or the Obelisk marker on its pile."""
    source = _OVERLAY_SOURCES.get(cso_key)
    if source is not None and getattr(kingdom, source):
        return True
    marked_piles = {kingdom.obelisk_pile, kingdom.bane_pile, kingdom.army_pile} - {""}
    return (
        cso_key in marked_piles
        or cso_key in kingdom.trait_targets
        or cso_key in kingdom.studies
        or bool(kingdom.get_traits_on(cso_key))
    )


@cache
def _get_empty_kingdom() -> Kingdom:
    return Kingdom([])


# ~160-260 KB per image: 600 entries take at most ~150 MB of the app's memory
# (Community Cloud: 690 MB to 2.7 GB), enough for the default view of all cards
@st.cache_data(max_entries=600, show_spinner=False)
def get_cso_image_html_without_overlays(
    cso_key: str, full_image: bool, hide_landscape_text: bool
) -> str:
    """The image of a CSO as HTML for kingdoms that don't draw anything onto it.
    Cached across sessions, as composing and encoding it takes ~17 ms."""
    cso: pd.Series = ALL_CACHED_CSOS.loc[cso_key]  # type: ignore
    img = get_cso_display_image(
        cso, _get_empty_kingdom(), full_image, hide_landscape_text
    )
    return img_to_html(img)


def _get_cso_image_html(
    cso: pd.Series, kingdom: Kingdom, full_image: bool, hide_landscape_text: bool
) -> str:
    cso_key = str(cso.name)
    if has_kingdom_overlay(cso_key, kingdom):
        img = get_cso_display_image(cso, kingdom, full_image, hide_landscape_text)
        return img_to_html(img)
    # Landscapes are always shown in full, and only they can hide their text, so the
    # other flag doesn't change the image and mustn't split the cache entries
    is_landscape = bool(cso["IsExtendedLandscape"])
    return get_cso_image_html_without_overlays(
        cso_key, full_image and not is_landscape, hide_landscape_text and is_landscape
    )


def display_cso_image(
    cso: pd.Series,
    kingdom: Kingdom,
    full_image: bool = False,
    show_tooltip: bool = False,
    exclude_tooltip_qualities: bool = False,
    hide_landscape_text: bool = False,
):
    """Display the card image of a CSO with a tooltip containing the card's name, expansion, and text."""
    cso_key = str(cso.name)
    name = kingdom.get_cso_name_with_extra(cso_key)
    img_html = _get_cso_image_html(cso, kingdom, full_image, hide_landscape_text)
    if show_tooltip:
        tooltip = name + f"<br>From <b><em>{cso['Expansion']}</b></em>"
        quals = get_cso_quality_description(cso_key, True)
        if len(quals) > 0 and not exclude_tooltip_qualities:
            tooltip += (
                f"<br><div style='text-align: left;'><b>Qualities:</b><br>{quals}</div>"
            )
    else:
        tooltip = ""
    display_html_image_with_tooltip(img_html, tooltip, cso["WikiLink"])


def _build_single_reroll_button(cso_name: str, reroll_callback: Callable[[str], None]):
    # No st.rerun() afterwards: the click reruns the fragment showing the kingdom,
    # which is all that changes (a full rerun would also rebuild all options).
    # args instead of a lambda, as session state has to stay picklable.
    st.button(
        "Reroll",
        on_click=reroll_callback,
        args=(sanitize_cso_name(cso_name),),
        key=f"reroll_{cso_name}",
        width="stretch",
        type="primary",
    )


def _display_shelter_use(
    k: Kingdom,
    full_image: bool = False,
    show_tooltip: bool = False,
    exclude_tooltip_qualities: bool = False,
):
    # with st.container(border=True):
    st.write("Use Shelters.")
    cols = st.columns(5)
    for cso_name, col in zip(["hovel", "necropolis", "overgrown_estate"], cols):
        cso: pd.Series = ALL_CACHED_CSOS.loc[cso_name]  # type: ignore
        with col:
            display_cso_image(
                cso,
                k,
                full_image=full_image,
                show_tooltip=show_tooltip,
                exclude_tooltip_qualities=exclude_tooltip_qualities,
            )


def _display_colony_use(
    k: Kingdom,
    full_image: bool = False,
    show_tooltip: bool = False,
    exclude_tooltip_qualities: bool = False,
):
    st.write("Use Colony/Platinum.")
    cols = st.columns(5)
    for cso_name, col in zip(["colony", "platinum"], cols):
        cso: pd.Series = ALL_CACHED_CSOS.loc[cso_name]  # type: ignore
        with col:
            display_cso_image(
                cso,
                k,
                full_image=full_image,
                show_tooltip=show_tooltip,
                exclude_tooltip_qualities=exclude_tooltip_qualities,
            )


def st_display_kingdom_images(
    k: Kingdom,
    show_full_image: bool = False,
    show_tooltips: bool = False,
    exclude_tooltip_qualities: bool = False,
    sorting: str = "Cost",
    single_reroll_callback: Callable[[str], None] | None = None,
    hide_landscape_text: bool = False,
):
    """Display only the images of the cards and landscapes in the kingdom."""
    sorting_options = {
        "Alphabetical": ["Name"],
        "Cost": ["CostSort", "Name"],
        "Expansion": ["Expansion", "Name"],
    }
    cards = k.kingdom_card_df
    cards["CostSort"] = cards["Cost"].str.replace("$", "Z")
    cards = cards.sort_values(sorting_options[sorting])
    num_cols = ceil(len(cards) / 2)
    has_cost_sort = sorting == "Cost"
    iterable = reversed(list(cards.iterrows())) if has_cost_sort else cards.iterrows()
    for i, (card_index, card) in enumerate(iterable):
        if i % num_cols == 0:
            cols = st.columns(num_cols)
        index = num_cols - i % num_cols - 1 if has_cost_sort else i % num_cols
        with cols[index]:
            display_cso_image(
                card,
                k,
                full_image=show_full_image,
                show_tooltip=show_tooltips,
                exclude_tooltip_qualities=exclude_tooltip_qualities,
            )
            if single_reroll_callback is not None and st.session_state.get(
                "show_reroll_buttons", False
            ):
                _build_single_reroll_button(card["Name"], single_reroll_callback)
    num_cols = max(4, len(k.kingdom_landscape_df))
    for i, (_, ls) in enumerate(k.kingdom_landscape_df.iterrows()):
        if i % num_cols == 0:
            cols = st.columns(num_cols)
        with cols[i % num_cols]:
            display_cso_image(
                ls,
                k,
                full_image=show_full_image,
                show_tooltip=show_tooltips,
                exclude_tooltip_qualities=exclude_tooltip_qualities,
                hide_landscape_text=hide_landscape_text,
            )
            # Studies only change together with their Learning card
            if (
                single_reroll_callback is not None
                and st.session_state.get("show_reroll_buttons", False)
                and not ls["IsStudy"]
            ):
                _build_single_reroll_button(ls["Name"], single_reroll_callback)
    num_extra = np.array([k.use_shelters, k.use_colonies], dtype="bool").sum()
    if num_extra > 0:
        cols = st.columns(int(num_extra))
        if k.use_shelters:
            with cols[0]:
                _display_shelter_use(
                    k,
                    show_full_image,
                    show_tooltips,
                    exclude_tooltip_qualities=exclude_tooltip_qualities,
                )
            if k.use_colonies:
                with cols[1]:
                    _display_colony_use(
                        k,
                        show_full_image,
                        show_tooltips,
                        exclude_tooltip_qualities=exclude_tooltip_qualities,
                    )
        else:
            with cols[0]:
                _display_colony_use(
                    k,
                    show_full_image,
                    show_tooltips,
                    exclude_tooltip_qualities=exclude_tooltip_qualities,
                )


def st_build_kingdom_image_display_with_options(
    k: Kingdom, single_reroll_callback: Callable[[str], None] | None = None
):
    """Display the images of the cards and landscapes in the kingdom."""

    flex = st.container(horizontal=True, horizontal_alignment="center")
    sorting_options = ["Alphabetical", "Cost", "Expansion"]
    flex.radio(
        "Sorting options",
        sorting_options,
        index=1,
        key="Kingdom sorting",
        horizontal=True,
        width="stretch",
        help="Select how to sort the cards in the kingdom display.",
    )
    flex.checkbox("Show full images", False, key="kingdom_view_full_image")
    flex.checkbox(
        "Show Tooltips",
        False,
        key="kingdom_view_tooltips",
        help="Whether to show tooltips upon hovering over the card images, containing the card name, expansion, and qualities.",
    )
    if single_reroll_callback is not None:
        flex.checkbox("Show reroll buttons", True, key="show_reroll_buttons")

    st_display_kingdom_images(
        k,
        show_full_image=st.session_state["kingdom_view_full_image"],
        show_tooltips=st.session_state["kingdom_view_tooltips"],
        sorting=st.session_state["Kingdom sorting"],
        single_reroll_callback=single_reroll_callback,
    )
    # Extra components:
    with st.expander(
        "Extra setup components", expanded=False, icon=ST_ICONS["components"]
    ):
        st_build_small_extra_component_display(k)
