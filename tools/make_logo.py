"""Redraw the TITAN logo as SVG in the website's colour palette.

The supplied logo (``logo/logo_A``, a 2172 x 724 px PNG) is a raster image
in navy, teal and gold. This script redraws the same shapes as vector paths,
using coordinates measured from that PNG, so the mark stays sharp at any size
and its colours match ``static/site.css``. The original colours map onto the
site palette as:

- navy  -> ink    (wordmark, constitutive exons, the first TF segment)
- teal  -> blue   (one isoform: the alternative exon and its splice arc)
- gold  -> red    (the other isoform: the skipping arc, the dot in the A)
- grey and light grey -> the site's neutral greys

Run ``python tools/make_logo.py`` after changing a colour. It writes:

- ``static/brand/titan-logo.svg``: full lockup for light backgrounds.
- ``static/brand/titan-logo-inverse.svg``: full lockup for dark backgrounds.
- ``static/brand/titan-wordmark-inverse.svg``: the TITAN letters alone, for
  dark backgrounds. The homepage hero uses it as its title so the large
  TITAN there matches the logo in the header.
- ``static/brand/titan-mark.svg``: the interaction-network glyph alone on a
  white rounded tile, used as the favicon. The tile keeps the ink node
  visible on dark browser tab bars.
"""

from __future__ import annotations

from math import cos, radians, sin
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
BRAND_DIR = PROJECT_DIR / "static" / "brand"

# Site palette, copied from the custom properties at the top of static/site.css.
INK = "#0b0b0c"
BLUE = "#1f3bff"
RED = "#e3120b"
WHITE = "#ffffff"

# Colour roles for each variant of the logo. "primary" is the original navy.
LIGHT_PALETTE = {
    "primary": INK,
    "on_primary": WHITE,
    "isoform_a": BLUE,
    "isoform_b": RED,
    "tail": "#e2e2de",
    "ring": "#8e8e96",
}
INVERSE_PALETTE = {
    "primary": WHITE,
    "on_primary": INK,
    "isoform_a": "#6f82ff",
    "isoform_b": "#ff4a3d",
    "tail": "#3a3a40",
    "ring": "#77777f",
}

# Measured from the source PNG, in its pixel coordinates. The viewBox crops
# away the PNG's empty margins.
VIEW_BOX = "255 45 1650 630"
STROKE_PX = 12

# Tight box around the TITAN letters (x 357-1818, y 437-667 in the wordmark paths).
WORDMARK_VIEW_BOX = "357 437 1461 230"

# Square favicon tile centred on the network glyph (x 1523-1892, y 53-384).
MARK_TILE = (1497, 8, 420)  # left x, top y, side length
MARK_TILE_CORNER = 84

# Gene model: backbone, three exons (the middle one alternative) and the two
# splice arcs that join exon 1 either to the alternative exon or past it.
GENE_LINE_Y = 294.5
EXONS = (  # x, width, role
    (332, 131, "primary"),
    (547, 152, "isoform_a"),
    (779, 124, "primary"),
)
EXON_Y = 262
EXON_HEIGHT = 65
EXON_CORNER = 10

# Two transcription factor isoforms: a shared region labelled TF, an
# isoform-specific segment and a common tail.
TF_BARS = ((129, "isoform_a"), (264, "isoform_b"))  # top y, segment role
TF_BAR_HEIGHT = 94
TF_BAR_LEFT = 1080
TF_SHARED_END = 1256
TF_SPECIFIC_END = 1386
TF_BAR_RIGHT = 1485

# Interaction network: three partners joined by edges inside a broken ring.
NODES = ((1713.5, 109.5, "isoform_b"), (1580, 294.5, "isoform_a"), (1835, 294.5, "primary"))
NODE_RADIUS = 57
RING_CENTRE = (1707, 237)
RING_RADIUS = 140
RING_ARCS_DEG = ((-176, -119), (-61, -4), (54, 126))


def ring_point(angle_deg: float) -> str:
    """Return the SVG coordinate pair for a point on the network's ring.

    Parameters
    ----------
    angle_deg : float
        Angle in degrees, measured clockwise from the positive x axis because
        SVG's y axis points down.

    Returns
    -------
    str
        ``"x y"`` rounded to one decimal place.
    """
    x = RING_CENTRE[0] + RING_RADIUS * cos(radians(angle_deg))
    y = RING_CENTRE[1] + RING_RADIUS * sin(radians(angle_deg))
    return f"{x:.1f} {y:.1f}"


def gene_row(colours: dict[str, str]) -> str:
    """Draw the gene model with its two splice arcs and the arrow.

    Parameters
    ----------
    colours : dict[str, str]
        Colour for each role in the palette.

    Returns
    -------
    str
        SVG markup.
    """
    exons = "".join(
        f'<rect x="{x}" y="{EXON_Y}" width="{width}" height="{EXON_HEIGHT}" '
        f'rx="{EXON_CORNER}" fill="{colours[role]}"/>'
        for x, width, role in EXONS
    )
    return (
        f'<g fill="none" stroke-width="{STROKE_PX}" stroke-linecap="round">'
        f'<path d="M426 245 A224 224 0 0 1 824 245" stroke="{colours["isoform_b"]}"/>'
        f'<path d="M466 247 A89 89 0 0 1 620 247" stroke="{colours["isoform_a"]}"/>'
        f'<path d="M271 {GENE_LINE_Y} H941" stroke="{colours["primary"]}"/>'
        f'<path d="M974 281 H1036 M1010 254 L1040 281 L1012 308" stroke="{colours["primary"]}" '
        'stroke-linejoin="round"/>'
        f"</g>{exons}"
    )


def tf_bars(colours: dict[str, str]) -> str:
    """Draw the two transcription factor isoform bars.

    Each bar is clipped to a pill shape and split into a shared TF region,
    an isoform-specific segment and a common tail.

    Parameters
    ----------
    colours : dict[str, str]
        Colour for each role in the palette.

    Returns
    -------
    str
        SVG markup, including the clip paths it uses.
    """
    radius = TF_BAR_HEIGHT / 2
    width = TF_BAR_RIGHT - TF_BAR_LEFT
    parts = []
    for index, (top, role) in enumerate(TF_BARS):
        clip_id = f"tf-bar-{index}"
        label_y = top + radius
        parts.append(
            f'<clipPath id="{clip_id}"><rect x="{TF_BAR_LEFT}" y="{top}" width="{width}" '
            f'height="{TF_BAR_HEIGHT}" rx="{radius}"/></clipPath>'
            f'<g clip-path="url(#{clip_id})">'
            f'<rect x="{TF_BAR_LEFT}" y="{top}" width="{width}" height="{TF_BAR_HEIGHT}" '
            f'fill="{colours["tail"]}"/>'
            f'<rect x="{TF_BAR_LEFT}" y="{top}" width="{TF_SHARED_END - TF_BAR_LEFT}" '
            f'height="{TF_BAR_HEIGHT}" fill="{colours["primary"]}"/>'
            f'<rect x="{TF_SHARED_END}" y="{top}" width="{TF_SPECIFIC_END - TF_SHARED_END}" '
            f'height="{TF_BAR_HEIGHT}" fill="{colours[role]}"/>'
            "</g>"
            f'<text x="1168" y="{label_y}" dy="0.36em" text-anchor="middle" '
            f'fill="{colours["on_primary"]}" font-family="Inter, Helvetica, Arial, sans-serif" '
            'font-size="62" font-weight="800">TF</text>'
        )
    return "".join(parts)


def network(colours: dict[str, str]) -> str:
    """Draw the three-node interaction network and its broken ring.

    Parameters
    ----------
    colours : dict[str, str]
        Colour for each role in the palette.

    Returns
    -------
    str
        SVG markup.
    """
    arcs = " ".join(
        f"M{ring_point(start)} A{RING_RADIUS} {RING_RADIUS} 0 0 1 {ring_point(end)}"
        for start, end in RING_ARCS_DEG
    )
    nodes = "".join(
        f'<circle cx="{x}" cy="{y}" r="{NODE_RADIUS}" fill="{colours[role]}"/>'
        for x, y, role in NODES
    )
    return (
        f'<g fill="none" stroke-linecap="round">'
        f'<path d="{arcs}" stroke="{colours["ring"]}" stroke-width="14"/>'
        f'<path d="M1676 170 L1622 240 M1748 171 L1796 238 M1653 294.5 H1762" '
        f'stroke="{colours["primary"]}" stroke-width="13"/>'
        f"</g>{nodes}"
    )


def wordmark(colours: dict[str, str]) -> str:
    """Draw the TITAN letters, including the dot inside the A.

    Parameters
    ----------
    colours : dict[str, str]
        Colour for each role in the palette.

    Returns
    -------
    str
        SVG markup.
    """
    letters = (
        "M357 437 H592 V476 H500 V667 H450 V476 H357 Z"  # T
        " M712 437 H763 V667 H712 Z"  # I
        " M886 437 H1120 V476 H1028 V667 H977 V476 H886 Z"  # T
        " M1300 437 H1333 L1481 667 H1424 L1316 493 L1212 667 H1158 Z"  # A
        " M1557 437 H1588 L1770 597 V437 H1818 V667 H1784 L1605 510 V667 H1557 Z"  # N
    )
    return (
        f'<path d="{letters}" fill="{colours["primary"]}"/>'
        f'<circle cx="1317" cy="609.5" r="27" fill="{colours["isoform_b"]}"/>'
    )


def svg_document(view_box: str, title: str, body: str) -> str:
    """Wrap SVG markup in a standalone, accessible document.

    Parameters
    ----------
    view_box : str
        The ``viewBox`` attribute value.
    title : str
        Accessible name for the graphic.
    body : str
        Inner SVG markup.

    Returns
    -------
    str
        Complete SVG file contents.
    """
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view_box}" role="img" '
        f'aria-labelledby="title"><title id="title">{title}</title>{body}</svg>\n'
    )


def main() -> None:
    """Write the four logo files into ``static/brand/``."""
    BRAND_DIR.mkdir(parents=True, exist_ok=True)
    for file_name, colours in (
        ("titan-logo.svg", LIGHT_PALETTE),
        ("titan-logo-inverse.svg", INVERSE_PALETTE),
    ):
        body = gene_row(colours) + tf_bars(colours) + network(colours) + wordmark(colours)
        (BRAND_DIR / file_name).write_text(svg_document(VIEW_BOX, "TITAN", body), encoding="utf-8")
    tile_x, tile_y, tile_side = MARK_TILE
    tile = (
        f'<rect x="{tile_x}" y="{tile_y}" width="{tile_side}" height="{tile_side}" '
        f'rx="{MARK_TILE_CORNER}" fill="{WHITE}"/>'
    )
    mark_view_box = f"{tile_x} {tile_y} {tile_side} {tile_side}"
    mark = svg_document(mark_view_box, "TITAN", tile + network(LIGHT_PALETTE))
    (BRAND_DIR / "titan-mark.svg").write_text(mark, encoding="utf-8")
    letters_only = svg_document(WORDMARK_VIEW_BOX, "TITAN", wordmark(INVERSE_PALETTE))
    (BRAND_DIR / "titan-wordmark-inverse.svg").write_text(letters_only, encoding="utf-8")
    print(f"Wrote logo files to {BRAND_DIR.relative_to(PROJECT_DIR)}/")


if __name__ == "__main__":
    main()
