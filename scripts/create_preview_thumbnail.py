"""Create a YouTube thumbnail for an expansion preview video.

Each video has a YAML config (see ``scripts/data/previews/``) naming the title,
the picture folder with the box art and the preview screenshots, and the pixel
boxes of the illustrations to show. Only these illustrations are cut out of the
screenshots, so no card text appears on the thumbnail.

Usage
-----
python scripts/create_preview_thumbnail.py scripts/data/previews/arcana_day1.yml
"""

import argparse
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import yaml
from matplotlib.axes import Axes
from matplotlib.colors import is_color_like
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
from matplotlib.text import Text
from PIL import Image

import random_kingdominion as rk
from random_kingdominion.utils.plotting import plot_gradient_image
from random_kingdominion.utils.plotting.util import (  # annotate_dominion_logo,
    set_up_fig_and_ax_for_img,
)

FIG_W, FIG_H = 12.8, 7.2
# Width over height of the axes, which keep plt.subplots' default margins
_RC = matplotlib.rcParams
AXES_ASPECT = (FIG_W * (_RC["figure.subplot.right"] - _RC["figure.subplot.left"])) / (
    FIG_H * (_RC["figure.subplot.top"] - _RC["figure.subplot.bottom"])
)
MIN_GAP = 0.02  # Between the pictures of a row, in axes units
MIN_STUDY_GAP = 0.05  # The same between a card and its Study, for the arrow
MIN_V_GAP = 0.05  # Between the rows; the highest ones are shrunk to keep it
HUB_HEIGHT = 0.22  # Of the picture in the centre, in axes units
HUB_V_GAP = 0.04  # Between the rows and the hub; replaces MIN_V_GAP
FRAME_PAD = 0.006  # Width of the pictures' frame, in axes units
BOX_PAD = 0.3  # Padding of the title boxes, as a fraction of the font size
TITLE_TOP = 1.0  # Upper edge of the title box, in axes units
TITLE_MAX_RIGHT = 0.985  # Longer titles are set smaller to end before this
MAX_TITLE_FONTSIZE = 28
SUBTITLE_FONTSIZE = 15
SUBTITLE_OVERLAP = 0.012  # How far the subtitle box reaches under the title box
TAG_COLORS = {"card": rk.DOM_BEIGE, "project": "#F2B8C0", "study": "#C3B5EA"}
STUDY_BAND_COLOR = "#7465A8"  # Behind a Learning card and its Study
FAN_WIDTH = 0.62  # Between the outer cards' centres, relative to the picture
FAN_ANGLE = 24  # Tilt of the outer cards, in degrees


@dataclass(frozen=True)
class CardFan:
    """Small copies of a card picture (relative to static/), fanned out in front of
    an illustration. ``height`` is relative to that of the illustration."""

    file: str
    count: int = 10
    height: float = 0.5


@dataclass(frozen=True)
class ArtCrop:
    """The illustration of a card: the screenshot it's in, its pixel box
    (left, upper, right, lower), the colour of the frame around it, and optionally
    small cards in front of it."""

    file: str
    box: tuple[int, int, int, int]
    kind: str = "card"
    outline: str = "white"
    fan: CardFan | None = None

    @classmethod
    def from_dict(cls, data: dict) -> "ArtCrop":
        fan = CardFan(**data["fan"]) if "fan" in data else None
        return cls(**{**data, "box": tuple(data["box"]), "fan": fan})


@dataclass(frozen=True)
class PreviewConfig:
    picture_dir: Path
    output: Path
    title: str
    subtitle: str
    box_art: str
    rows: list[list[str]]
    art_crops: dict[str, ArtCrop]
    color: str = "#9FD3E0"
    title_fontsize: float | None = None  # None: as large as fits, at most 28
    banner: str = "New Expansion!"
    box_art_side: str = "right"  # The illustrations go on the other side
    hub: str | None = None  # Shown between two rows, with a branch to each picture
    study_band: bool = True  # Purple band behind a Learning card and its Study

    @classmethod
    def from_yaml(cls, fpath: Path) -> "PreviewConfig":
        data = yaml.safe_load(fpath.read_text(encoding="utf-8"))
        picture_dir = rk.PATH_ASSETS.joinpath(data.pop("picture_dir"))
        crops = {
            name: ArtCrop.from_dict(c) for name, c in data.pop("art_crops").items()
        }
        config = cls(
            picture_dir=picture_dir,
            output=picture_dir.joinpath(data.pop("output")),
            art_crops=crops,
            **data,
        )
        config.validate()
        return config

    def validate(self):
        assert self.box_art_side in ("left", "right"), "box_art_side: left or right"
        for name, crop in self.art_crops.items():
            assert crop.kind in TAG_COLORS, f"Unknown kind '{crop.kind}'"
            assert is_color_like(crop.outline), f"{name}: bad outline '{crop.outline}'"
        shown = {n for row in self.rows for n in row} | ({self.hub} - {None})
        missing = shown - set(self.art_crops)
        assert not missing, f"No art_crops entry for {sorted(missing)}"
        for row in self.rows:
            assert not self.is_study(row[0]), f"No Learning card left of {row[0]}"
        assert self.hub is None or len(self.rows) == 2, "A hub needs exactly 2 rows"

    def is_study(self, name: str) -> bool:
        return self.art_crops[name].kind == "study"

    def min_gaps(self, names: list[str]) -> float:
        """Least total width of the gaps between the illustrations of a row."""
        return sum(MIN_STUDY_GAP if self.is_study(n) else MIN_GAP for n in names[1:])

    def load_art(self, name: str) -> np.ndarray:
        crop = self.art_crops[name]
        img = Image.open(self.picture_dir / crop.file).convert("RGB")
        return np.asarray(img.crop(crop.box))


def _width(img: np.ndarray, height: float) -> float:
    """Width in axes units of ``img`` shown at ``height``, keeping its aspect."""
    return height * img.shape[1] / img.shape[0] / AXES_ASPECT


def add_image(
    ax: Axes,
    img: np.ndarray,
    x0: float,
    y0: float,
    height: float,
    frame_lw: float = 3.0,
    frame_color: str = "white",
):
    """Draw ``img`` in a coloured frame with its lower left corner at (x0, y0)."""
    width = _width(img, height)
    ax.imshow(img, extent=(x0, x0 + width, y0, y0 + height), aspect="auto", zorder=2)
    pad = FRAME_PAD
    frame = FancyBboxPatch(
        (x0 - pad, y0 - pad * AXES_ASPECT),
        width + 2 * pad,
        height + 2 * pad * AXES_ASPECT,
        boxstyle="square,pad=0",
        facecolor=frame_color,
        edgecolor="black",
        lw=frame_lw / 2,
        zorder=1,
    )
    ax.add_patch(frame)


def add_name_tag(ax: Axes, name: str, x: float, y: float, color: str):
    ax.text(
        x,
        y,
        name,
        ha="center",
        va="center",
        fontsize=12,
        fontdict={"fontproperties": rk.XKCD_FONT, "color": "black"},
        bbox={"boxstyle": "round,pad=0.3", "facecolor": color, "linewidth": 2},
        zorder=3,
    )


def add_card_fan(ax: Axes, fan: CardFan, x0: float, y0: float, w: float, h: float):
    """Fan out small cards along the lower edge of the picture of size (w, h) with
    its lower left corner at (x0, y0), like a hand of cards."""
    card = Image.open(rk.PATH_ASSETS.joinpath(fan.file)).convert("RGBA")
    card_h = fan.height * h
    for t in np.linspace(-1, 1, fan.count):
        rotated = card.rotate(
            -t * FAN_ANGLE, expand=True, resample=Image.Resampling.BICUBIC
        )
        img = np.asarray(rotated)
        # The rotated picture's canvas is larger than the card
        height = card_h * rotated.height / card.height
        width = _width(img, height)
        x = x0 + w / 2 * (1 + t * FAN_WIDTH)
        y = y0 + card_h * (0.62 - 0.2 * t**2)  # The outer cards sit lower
        extent = (x - width / 2, x + width / 2, y - height / 2, y + height / 2)
        ax.imshow(img, extent=extent, aspect="auto", zorder=2.5)


def add_study_band(ax: Axes, x0: float, x1: float, y0: float, height: float):
    """Purple band behind the pictures between x0 and x1, a Learning card and its
    Study."""
    pad = 1.7 * FRAME_PAD
    band = FancyBboxPatch(
        (x0 - pad, y0 - pad * AXES_ASPECT),
        x1 - x0 + 2 * pad,
        height + 2 * pad * AXES_ASPECT,
        boxstyle="round,pad=0,rounding_size=0.01",
        facecolor=STUDY_BAND_COLOR,
        edgecolor="black",
        lw=2,
        zorder=0.5,
    )
    ax.add_patch(band)


def add_study_arrow(ax: Axes, y: float, gap: tuple[float, float]):
    """Arrow from a Learning card to its Study, in the gap between them."""
    arrow = FancyArrowPatch(
        (gap[0] + 1.5 * FRAME_PAD, y),
        (gap[1] - 1.5 * FRAME_PAD, y),
        arrowstyle="simple,head_length=14,head_width=26,tail_width=11",
        shrinkA=0,
        shrinkB=0,
        facecolor="white",
        edgecolor="black",
        lw=1.5,
        zorder=2,
    )
    ax.add_patch(arrow)


def add_art_row(
    ax: Axes,
    config: PreviewConfig,
    names: list[str],
    imgs: list[np.ndarray],
    x_left: float,
    x_right: float,
    y0: float,
    height: float,
) -> list[tuple[float, float]]:
    """Spread the illustrations evenly between x_left and x_right. A Study is
    linked to the Learning card on its left. Returns the pictures' centres."""
    widths = [_width(img, height) for img in imgs]
    gap = (x_right - x_left - sum(widths)) / max(len(imgs) - 1, 1)
    x = x_left
    centres = []
    for i, (name, img, w) in enumerate(zip(names, imgs, widths)):
        if config.is_study(name):
            if config.study_band:
                add_study_band(ax, x - gap - widths[i - 1], x + w, y0, height)
            add_study_arrow(ax, y0 + height / 2, (x - gap, x))
        crop = config.art_crops[name]
        add_image(ax, img, x, y0, height, frame_color=crop.outline)
        if crop.fan is not None:
            add_card_fan(ax, crop.fan, x, y0, w, height)
        add_name_tag(ax, name, x + w / 2, y0 + 0.005, TAG_COLORS[crop.kind])
        centres.append((x + w / 2, y0 + height / 2))
        x += w + gap
    return centres


def add_hub(
    ax: Axes,
    config: PreviewConfig,
    name: str,
    centre: tuple[float, float],
    targets: list[tuple[float, float]],
):
    """Draw the illustration ``name`` around ``centre``, with a branch to each of
    the ``targets`` (the centres of the other pictures, which cover its end)."""
    x, y = centre
    for x_target, y_target in targets:
        for color, lw in (("black", 15), ("white", 11)):
            ax.plot([x, x_target], [y, y_target], color=color, lw=lw, zorder=0.6)
    crop = config.art_crops[name]
    img = config.load_art(name)
    x0, y0 = x - _width(img, HUB_HEIGHT) / 2, y - HUB_HEIGHT / 2
    add_image(ax, img, x0, y0, HUB_HEIGHT, frame_color=crop.outline)
    add_name_tag(ax, name, x, y0 + 0.005, TAG_COLORS[crop.kind])


def _cap_heights(heights: list[float], max_total: float) -> list[float]:
    """Lower the highest ``heights`` to a common value so that all of them add up
    to at most ``max_total``.

    Examples
    --------
    >>> _cap_heights([5, 1, 4], 7)
    [3.0, 1, 3.0]
    """
    remaining = max_total
    for i, h in enumerate(sorted(heights)):
        cap = remaining / (len(heights) - i)
        if h > cap:
            return [min(h, cap) for h in heights]
        remaining -= h
    return heights


def add_art_panel(
    ax: Axes, config: PreviewConfig, x_left: float, x_right: float, top: float
):
    """Beige panel with one row of illustrations per entry of ``config.rows``,
    each row as large as fits the panel's width, spread evenly over its height.
    If the rows are too high together, the highest ones are shrunk. The hub, if
    there is one, sits between the two rows."""
    panel = FancyBboxPatch(
        (x_left, 0.0),
        x_right - x_left,
        top,
        boxstyle="round,pad=0.0,rounding_size=0.015",
        edgecolor="black",
        lw=2,
        facecolor=rk.DOM_BEIGE,
        zorder=0,
    )
    ax.add_patch(panel)
    margin = 0.02
    row_width = x_right - x_left - 2 * margin
    rows = [(names, [config.load_art(n) for n in names]) for names in config.rows]
    heights = [
        min(
            0.4,
            (row_width - config.min_gaps(names)) / sum(_width(i, 1) for i in imgs),
        )
        for names, imgs in rows
    ]
    hub_height = HUB_HEIGHT if config.hub else 0
    n_gaps = len(rows) + (2 if config.hub else 1)
    min_v_gap = HUB_V_GAP if config.hub else MIN_V_GAP
    heights = _cap_heights(heights, top - hub_height - min_v_gap * n_gaps)
    v_gap = (top - hub_height - sum(heights)) / n_gaps
    y = top
    centres = []
    for i, ((names, imgs), h) in enumerate(zip(rows, heights)):
        if config.hub and i == 1:
            y -= v_gap + hub_height
            hub_centre = ((x_left + x_right) / 2, y + hub_height / 2)
        y -= v_gap + h
        centres += add_art_row(
            ax, config, names, imgs, x_left + margin, x_right - margin, y, h
        )
    if config.hub:
        add_hub(ax, config, config.hub, hub_centre, centres)


def _pad_in_axes(ax: Axes, fontsize: float, horizontal: bool = False) -> float:
    """Padding around a text box (BOX_PAD times the font size) in axes units."""
    ax_size = ax.bbox.width if horizontal else ax.bbox.height
    return BOX_PAD * fontsize / 72 * ax.figure.dpi / ax_size


def _shrink_to_fit(ax: Axes, text: Text, max_right: float, min_fontsize: float = 8):
    """Lower the font size of ``text`` until its box ends left of ``max_right``."""
    renderer = ax.figure.canvas.get_renderer()
    while (fontsize := text.get_fontsize()) > min_fontsize:
        extent = text.get_window_extent(renderer)
        right = (extent.x1 - ax.bbox.x0) / ax.bbox.width
        if right + _pad_in_axes(ax, fontsize, horizontal=True) <= max_right:
            break
        text.set_fontsize(fontsize - 0.5)


def add_titles(ax: Axes, config: PreviewConfig):
    """Title and subtitle, as in the other thumbnails. The title box hangs from
    the top edge, and the subtitle box sits right below it whatever the title's
    font size. Both are clipped by the black border. An empty subtitle is left
    out."""
    fontdict = {"fontproperties": rk.XKCD_FONT, "color": "k"}
    bbox = {"boxstyle": f"round,pad={BOX_PAD}", "facecolor": config.color}
    title = ax.text(
        0.0,
        0.0,  # Set below, once the font size is known
        " " + config.title,
        va="top",
        fontsize=config.title_fontsize or MAX_TITLE_FONTSIZE,
        bbox=bbox,
        fontdict=fontdict,
        zorder=5,
        clip_on=True,
    )
    if config.title_fontsize is None:
        _shrink_to_fit(ax, title, TITLE_MAX_RIGHT)
    fontsize = title.get_fontsize()
    text_top = TITLE_TOP - _pad_in_axes(ax, fontsize)
    title.set_y(text_top)
    if not config.subtitle:
        return
    # The title's height is only known once it's laid out
    extent = title.get_window_extent(ax.figure.canvas.get_renderer())
    text_height = extent.height / ax.bbox.height
    title_bottom = text_top - text_height - _pad_in_axes(ax, fontsize)
    ax.text(
        0.015,
        title_bottom + SUBTITLE_OVERLAP - _pad_in_axes(ax, SUBTITLE_FONTSIZE),
        config.subtitle,
        va="top",
        fontsize=SUBTITLE_FONTSIZE,
        bbox=bbox,
        fontdict=fontdict,
        zorder=4,
        clip_on=True,
    )


def create_preview_thumbnail(config: PreviewConfig) -> Path:
    fig, ax = set_up_fig_and_ax_for_img((FIG_W, FIG_H))
    plot_gradient_image(ax, extent=(0, 1, 0, 1), direction="horizontal", cmap="gray_r")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)

    add_titles(ax, config)
    # annotate_dominion_logo(ax, 0.995, 0.845, 0.36)

    # Box art on one side, with the banner on its upper edge
    box_art = np.asarray(Image.open(config.picture_dir / config.box_art).convert("RGB"))
    box_h = 0.74
    box_w = _width(box_art, box_h)
    on_left = config.box_art_side == "left"
    box_x = 0.008 if on_left else 1 - box_w - 0.008
    add_image(ax, box_art, box_x, 0.015, box_h, frame_lw=4)
    ax.text(
        box_x + box_w / 2,
        box_h + 0.02,
        config.banner,
        ha="center",
        va="center",
        fontsize=24,
        color="white",
        bbox={"boxstyle": "round,pad=0.4", "facecolor": rk.DOM_BLUE, "linewidth": 2},
        zorder=5,
    )

    if on_left:
        add_art_panel(ax, config, box_x + box_w + 0.017, 1.0, 0.76)
    else:
        add_art_panel(ax, config, 0.0, box_x - 0.017, 0.76)

    fig.savefig(config.output, pad_inches=0.2, bbox_inches="tight", dpi=200)
    plt.close(fig)
    return config.output


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("config", type=Path, help="YAML config of the video")
    args = parser.parse_args()
    fpath = create_preview_thumbnail(PreviewConfig.from_yaml(args.config))
    rk.LOGGER.info(f"Saved the thumbnail to {fpath}")


if __name__ == "__main__":
    main()
