from PIL import Image

from ...constants import ALL_CSOS, PATH_CARD_PICS


def load_cso_img_by_key(cso_key: str, resize: bool = True) -> Image.Image:
    """Load the image of the card specified by the cso_key"""
    if is_coin_curse := (cso_key == "curse_with_coin"):
        cso_key = "charlatan"
    cso = ALL_CSOS.loc[cso_key]
    fpath = PATH_CARD_PICS.joinpath(cso["ImagePath"])  # type: ignore
    if not fpath.exists():
        raise FileNotFoundError(f"Couldn't find the image at {fpath}")
    if is_coin_curse:
        fpath = fpath.with_stem("Curse_With_Coin")
    img = Image.open(fpath)
    if not resize or cso_key == "ruins":
        return img
    if img.width > img.height:
        img = img.resize((367, 224))
    else:
        img = img.resize((224, 367))
    return img


def crop_img_by_percentage(img: Image.Image, crop_rect: list[float]) -> Image.Image:
    """Crop the image according to the crop_rect, where the crop_rect is a list
    of four floats between 0 and 1, specifying the left, upper, right, and lower
    bounds of the crop rectangle, respectively."""
    assert len(crop_rect) == 4
    w, h = img.size
    vals = [crop_rect[0] * w, crop_rect[1] * h, crop_rect[2] * w, crop_rect[3] * h]
    return img.crop(vals)  # type: ignore


def get_square_cutout(cso_key: str) -> Image.Image:
    """Get a more or less square cutout of the central region of the given cso."""
    alt_key = cso_key if cso_key != "curse_with_coin" else "charlatan"
    entry = ALL_CSOS.loc[alt_key]
    crop_rect = [0.15, 0.11, 0.85, 0.51]
    if (
        entry["IsExtendedLandscape"]
        or entry["IsOtherThing"]
        and not "Loot" in entry["Types"]
    ):  # type: ignore
        crop_rect = [0.31, 0.13, 0.69, 0.71]
    # The cutout is shown at a fixed zoom, so a tighter crop is scaled up to
    # the usual size to show its subject larger instead of a smaller picture.
    scale_to_rect = None
    if cso_key in ["way_of_the_squirrel", "wolf_den"]:
        crop_rect = [0.16, 0.13, 0.54, 0.71]
    if cso_key in ["way_of_the_mouse"]:
        scale_to_rect = crop_rect
        crop_rect = [0.17, 0.15, 0.51, 0.67]
    if cso_key in ["way_of_the_chameleon"]:
        crop_rect = [0.48, 0.13, 0.86, 0.71]
    if cso_key in [
        "copper",
        "silver",
        "gold",
        "platinum",
        "potion",
        "estate",
        "duchy",
        "province",
        "colony",
        "curse",
    ]:
        crop_rect = [0.15, 0.15, 0.85, 0.55]
    img = load_cso_img_by_key(cso_key)
    cutout = crop_img_by_percentage(img, crop_rect)
    if scale_to_rect is not None:
        w, h = img.size
        size = (
            round((scale_to_rect[2] - scale_to_rect[0]) * w),
            round((scale_to_rect[3] - scale_to_rect[1]) * h),
        )
        cutout = cutout.resize(size, Image.Resampling.LANCZOS)
    return cutout


def crop_img_symmetrically(
    img: Image.Image, width_crop: float, height_crop: float
) -> Image.Image:
    """Crop the image symmetrically, where width- and height crops
    are percentages (i.e. floats between 0 and 1)"""
    return crop_img_by_percentage(
        img, [width_crop, height_crop, (1 - width_crop), (1 - height_crop)]
    )


def compose_images_vertically(img_1: Image.Image, img_2: Image.Image) -> Image.Image:
    """Combine two images vertically, i.e. one on top of the other, assuming
    that both images have the same width."""
    assert img_1.width == img_2.width
    # Create a new blank image with the combined height of both images
    total_height = img_1.height + img_2.height
    combined_image = Image.new("RGBA", (img_1.width, total_height))

    # Paste the images onto the new blank image
    combined_image.paste(img_1, (0, 0))
    combined_image.paste(img_2, (0, img_1.height))

    return combined_image


def get_cropped_card_img_without_text(cso_key: str):
    """Get the image of a card without the text box."""
    img = load_cso_img_by_key(cso_key)
    if cso_key == "ruins":
        return img
    upper_crop_rect = [0, 0, 1, 16 / 30]
    lower_crop_rect = [0, 62 / 70, 1, 1]
    crop_1 = crop_img_by_percentage(img, upper_crop_rect)
    crop_2 = crop_img_by_percentage(img, lower_crop_rect)
    return compose_images_vertically(crop_1, crop_2)


# On all landscape types (Events, Projects, Ways, Landmarks, Allies, Prophecies, Studies),
# the text box starts below 66 % of the image height. Traits have it a bit lower,
# and need the extra height for their name on the vertical side banners.
LANDSCAPE_TEXT_BOX_TOP = 0.65
TRAIT_TEXT_BOX_TOP = 0.71


def crop_landscape_text(img: Image.Image, is_trait: bool = False) -> Image.Image:
    """Cut off the text box of a landscape image, keeping the name, cost, type and art.
    Cropping instead of zooming, since zooming would cut off the cost and the
    type, and for Traits even the name (which is on the side banners)."""
    text_box_top = TRAIT_TEXT_BOX_TOP if is_trait else LANDSCAPE_TEXT_BOX_TOP
    return crop_img_by_percentage(img, [0, 0, 1, text_box_top])


def overlay_cutout(
    base_img: Image.Image,
    overlay_img: Image.Image,
    cutout_size: float,
    position: tuple[float, float],
):
    """Overlay a cutout from the overlay image onto the base image at the"""
    # Open the base image and the overlay image
    base_img = base_img.convert("RGBA")
    overlay_img = overlay_img.convert("RGBA")

    resize = int(overlay_img.width * cutout_size), int(overlay_img.height * cutout_size)
    cutout = overlay_img.resize(resize)

    # Paste the cutout onto the base image at the desired position
    pixel_pos = int(base_img.width * position[0]), int(base_img.height * position[1])
    base_img.paste(cutout, pixel_pos, cutout)

    return base_img
