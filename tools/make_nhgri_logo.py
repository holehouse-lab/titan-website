"""Redraw the NIH / NHGRI logo as a vector SVG.

The source is a 784 x 182 px PNG of the logo (the NIH box with its teal
chevron, then "National Human Genome Research Institute" in two lines). This
script redraws it as vector shapes, using geometry measured from that PNG in
its pixel coordinates, so the result stays sharp at any size and opens as
editable shapes in Illustrator.

- The NIH box, the teal chevron and the white N, I and H are simple straight
  shapes, drawn from the measured edges.
- The two text lines are Helvetica Neue Medium at one size, with the font's
  own kerning and no extra letter spacing. That face, size and placement came
  from fitting rendered outlines to the source pixels. Medium matched about
  four times better than Regular (RMS error 0.026 against 0.12 to 0.15), and
  letting each line take its own size and spacing barely improved it. The
  letters are traced from the copy of Helvetica Neue that ships with macOS and
  written as outlines, so the SVG needs no font to display.

This is a redraw, not NIH's official artwork. Use the official file if NHGRI
supplies one, and check that the center may use the logo before it appears on
the site. Colours are sampled from the source PNG.

Run ``python tools/make_nhgri_logo.py`` (on a Mac, for the font) to write
``static/brand/nhgri-logo.svg``.
"""

from __future__ import annotations

from pathlib import Path

# fontTools ships without type hints, so mypy treats its classes as Any.
from fontTools.pens.boundsPen import BoundsPen  # type: ignore[import-untyped]
from fontTools.pens.svgPathPen import SVGPathPen  # type: ignore[import-untyped]
from fontTools.pens.transformPen import TransformPen  # type: ignore[import-untyped]
from fontTools.ttLib import TTCollection, TTFont  # type: ignore[import-untyped]

PROJECT_DIR = Path(__file__).resolve().parent.parent
OUTPUT_PATH = PROJECT_DIR / "static" / "brand" / "nhgri-logo.svg"

# Helvetica Neue as installed with macOS (see the module docstring for the fit).
FONT_COLLECTION_PATH = Path("/System/Library/Fonts/HelveticaNeue.ttc")
FONT_FACE_NAME = "Helvetica Neue Medium"

# Colours sampled from the source PNG (sRGB). Both blacks measured 8-13 out of
# 255, which is rendering noise around pure black.
BLACK = "#000000"
TEAL = "#4ca68d"  # mean of fully teal pixels: (76, 166, 141)
WHITE = "#ffffff"

# All lengths below are in source-PNG pixels.
# The box and the chevron share a top, bottom and centre line.
SHAPE_TOP = 51.0
SHAPE_BOTTOM = 140.2
SHAPE_MIDDLE = (SHAPE_TOP + SHAPE_BOTTOM) / 2
# Horizontal run per unit of vertical drop for every slanted edge. Six edges
# were fitted separately (0.5415 to 0.5487); this is their mean.
SLANT = 0.5445

# Black box: straight left side with rounded corners, pointed right end.
BOX_LEFT = 20.0
BOX_CORNER_RADIUS = 7.0
BOX_TIP_X = 143.03

# Teal chevron: a band parallel to the box's point, with slightly rounded
# outer corners.
CHEVRON_INNER_TIP_X = 147.45
CHEVRON_OUTER_TIP_X = 162.53
CHEVRON_CORNER_RADIUS = 3.0

# White NIH letters: cap top and baseline, then each stroke's left and right edges.
NIH_TOP = 75.82
NIH_BASELINE = 116.33
N_LEFT_STEM = (34.00, 42.04)
N_RIGHT_STEM = (60.54, 68.14)
# The N's diagonal: x of its left and right edges at the cap top and at the
# baseline, from straight-line fits to 12 rows where it stands clear of the stems.
N_DIAGONAL_LEFT_EDGE_X = (34.28, 59.74)
N_DIAGONAL_RIGHT_EDGE_X = (43.19, 68.78)
I_STEM = (73.00, 81.00)
H_LEFT_STEM = (85.57, 93.04)
H_RIGHT_STEM = (108.78, 116.27)
H_CROSSBAR = (91.88, 100.12)  # top and bottom

# Text: one font size (px per em) and left pen position for both lines, then
# each line's words and baseline.
TEXT_SIZE_PX = 44.83
TEXT_ORIGIN_X = 191.97
TEXT_LINES = (
    ("National Human Genome", 84.18),
    ("Research Institute", 139.53),
)


def load_font() -> TTFont:
    """Load Helvetica Neue Medium from the macOS font collection.

    Returns
    -------
    TTFont
        The Medium face.

    Raises
    ------
    FileNotFoundError
        If the collection or the face is missing (for example, not on a Mac).
    """
    if not FONT_COLLECTION_PATH.is_file():
        raise FileNotFoundError(
            f"{FONT_COLLECTION_PATH} not found; this script needs macOS's Helvetica Neue."
        )
    for font in TTCollection(str(FONT_COLLECTION_PATH)).fonts:
        if font["name"].getDebugName(4) == FONT_FACE_NAME:
            return font
    raise FileNotFoundError(f"No face named {FONT_FACE_NAME!r} in {FONT_COLLECTION_PATH}.")


def chevron_x(tip_x: float, y: float) -> float:
    """Return the x of a slanted edge at height y, given where it meets the centre line.

    Parameters
    ----------
    tip_x : float
        x of the edge on the centre line (its rightmost point), in px.
    y : float
        Height in px.

    Returns
    -------
    float
        The edge's x at that height, in px.
    """
    return tip_x - SLANT * abs(y - SHAPE_MIDDLE)


def box_path() -> str:
    """Draw the black NIH box: rounded left corners, pointed right end.

    Returns
    -------
    str
        SVG path markup.
    """
    radius = BOX_CORNER_RADIUS
    top_right = chevron_x(BOX_TIP_X, SHAPE_TOP)
    bottom_right = chevron_x(BOX_TIP_X, SHAPE_BOTTOM)
    path = (
        f"M{BOX_LEFT + radius:.2f} {SHAPE_TOP:.2f} H{top_right:.2f} "
        f"L{BOX_TIP_X:.2f} {SHAPE_MIDDLE:.2f} L{bottom_right:.2f} {SHAPE_BOTTOM:.2f} "
        f"H{BOX_LEFT + radius:.2f} A{radius} {radius} 0 0 1 {BOX_LEFT:.2f} {SHAPE_BOTTOM - radius:.2f} "
        f"V{SHAPE_TOP + radius:.2f} A{radius} {radius} 0 0 1 {BOX_LEFT + radius:.2f} {SHAPE_TOP:.2f} Z"
    )
    return f'<path d="{path}" fill="{BLACK}"/>'


def chevron_path() -> str:
    """Draw the teal chevron, rounding its two outer corners.

    Each outer corner joins a horizontal edge to a slanted one. The rounding
    is a circular arc tangent to both, set back from the corner by
    ``radius * tan(turn / 2)``, where ``turn`` is the change in direction.

    Returns
    -------
    str
        SVG path markup.
    """
    radius = CHEVRON_CORNER_RADIUS
    inner_top = chevron_x(CHEVRON_INNER_TIP_X, SHAPE_TOP)
    outer_top = chevron_x(CHEVRON_OUTER_TIP_X, SHAPE_TOP)
    inner_bottom = chevron_x(CHEVRON_INNER_TIP_X, SHAPE_BOTTOM)
    outer_bottom = chevron_x(CHEVRON_OUTER_TIP_X, SHAPE_BOTTOM)
    # Direction change at an outer corner: from horizontal to the slant.
    slant_length = (1 + SLANT**2) ** 0.5
    unit_dx, unit_dy = SLANT / slant_length, 1 / slant_length
    cos_turn = unit_dx  # cosine of the angle between (1, 0) and the slant direction
    tan_half_turn = ((1 - cos_turn) / (1 + cos_turn)) ** 0.5
    setback = radius * tan_half_turn
    path = (
        f"M{inner_top:.2f} {SHAPE_TOP:.2f} H{outer_top - setback:.2f} "
        f"A{radius} {radius} 0 0 1 {outer_top + setback * unit_dx:.2f} {SHAPE_TOP + setback * unit_dy:.2f} "
        f"L{CHEVRON_OUTER_TIP_X:.2f} {SHAPE_MIDDLE:.2f} "
        f"L{outer_bottom + setback * unit_dx:.2f} {SHAPE_BOTTOM - setback * unit_dy:.2f} "
        f"A{radius} {radius} 0 0 1 {outer_bottom - setback:.2f} {SHAPE_BOTTOM:.2f} "
        f"H{inner_bottom:.2f} L{CHEVRON_INNER_TIP_X:.2f} {SHAPE_MIDDLE:.2f} Z"
    )
    return f'<path d="{path}" fill="{TEAL}"/>'


def nih_letters_path() -> str:
    """Draw the white N, I and H inside the box from their measured strokes.

    The N's diagonal runs from the top of the left stem to the bottom of the
    right stem, as in Helvetica-style capitals. The outline walks the N
    clockwise: along the top of the left stem and diagonal, down the
    diagonal's right edge to the right stem, up and over that stem, then back
    along the baseline and up the diagonal's left edge to the left stem.

    Returns
    -------
    str
        SVG path markup.
    """
    top, base = NIH_TOP, NIH_BASELINE

    def height_where_edge_reaches(edge_x: tuple[float, float], x: float) -> float:
        """Height at which a diagonal edge (x at top, x at baseline) passes x."""
        fraction = (x - edge_x[0]) / (edge_x[1] - edge_x[0])
        return top + fraction * (base - top)

    meets_right_stem_y = height_where_edge_reaches(N_DIAGONAL_RIGHT_EDGE_X, N_RIGHT_STEM[0])
    meets_left_stem_y = height_where_edge_reaches(N_DIAGONAL_LEFT_EDGE_X, N_LEFT_STEM[1])
    n = (
        f"M{N_LEFT_STEM[0]:.2f} {top:.2f} H{N_DIAGONAL_RIGHT_EDGE_X[0]:.2f} "
        f"L{N_RIGHT_STEM[0]:.2f} {meets_right_stem_y:.2f} V{top:.2f} H{N_RIGHT_STEM[1]:.2f} "
        f"V{base:.2f} H{N_DIAGONAL_LEFT_EDGE_X[1]:.2f} "
        f"L{N_LEFT_STEM[1]:.2f} {meets_left_stem_y:.2f} V{base:.2f} H{N_LEFT_STEM[0]:.2f} Z"
    )
    i = f"M{I_STEM[0]:.2f} {top:.2f} H{I_STEM[1]:.2f} V{base:.2f} H{I_STEM[0]:.2f} Z"
    bar_top, bar_bottom = H_CROSSBAR
    h = (
        f"M{H_LEFT_STEM[0]:.2f} {top:.2f} H{H_LEFT_STEM[1]:.2f} V{bar_top:.2f} "
        f"H{H_RIGHT_STEM[0]:.2f} V{top:.2f} H{H_RIGHT_STEM[1]:.2f} V{base:.2f} "
        f"H{H_RIGHT_STEM[0]:.2f} V{bar_bottom:.2f} H{H_LEFT_STEM[1]:.2f} V{base:.2f} "
        f"H{H_LEFT_STEM[0]:.2f} Z"
    )
    return f'<path d="{n} {i} {h}" fill="{WHITE}"/>'


def text_line_path(font: TTFont, text: str, baseline_y: float) -> tuple[str, float]:
    """Trace one line of text as outlines, with the font's own kerning.

    The line starts at ``TEXT_ORIGIN_X`` and is set at ``TEXT_SIZE_PX``.

    Parameters
    ----------
    font : TTFont
        Helvetica Neue Medium.
    text : str
        The line's words.
    baseline_y : float
        Baseline height in px.

    Returns
    -------
    tuple[str, float]
        SVG path data for the line, and the x of its rightmost ink in px.
    """
    glyph_set = font.getGlyphSet()
    character_map = font.getBestCmap()
    kerning = font["kern"].kernTables[0].kernTable
    scale = TEXT_SIZE_PX / font["head"].unitsPerEm

    # Lay out the glyphs in font units: advance widths plus kerning pairs.
    placements: list[tuple[str, float]] = []
    pen_x, previous = 0.0, None
    for character in text:
        glyph_name = character_map[ord(character)]
        if previous is not None:
            pen_x += kerning.get((previous, glyph_name), 0)
        placements.append((glyph_name, pen_x))
        pen_x += font["hmtx"][glyph_name][0]
        previous = glyph_name

    origin_x = TEXT_ORIGIN_X
    svg_pen = SVGPathPen(glyph_set, ntos=lambda value: f"{value:.2f}")
    right_ink_x = origin_x
    for glyph_name, glyph_x in placements:
        # Font units have y pointing up; SVG has y pointing down.
        transform = (scale, 0, 0, -scale, origin_x + glyph_x * scale, baseline_y)
        glyph_set[glyph_name].draw(TransformPen(svg_pen, transform))
        bounds_pen = BoundsPen(glyph_set)
        glyph_set[glyph_name].draw(bounds_pen)
        if bounds_pen.bounds is not None:
            right_ink_x = max(right_ink_x, origin_x + (glyph_x + bounds_pen.bounds[2]) * scale)
    return svg_pen.getCommands(), right_ink_x


def main() -> None:
    """Write ``static/brand/nhgri-logo.svg``."""
    font = load_font()
    text_paths, right_edges = [], []
    for text, baseline_y in TEXT_LINES:
        path_data, right_ink_x = text_line_path(font, text, baseline_y)
        text_paths.append(path_data)
        right_edges.append(right_ink_x)

    # Crop to the artwork: the box's left edge to the longer line's last letter.
    left, top = BOX_LEFT, SHAPE_TOP
    width, height = max(right_edges) - left, SHAPE_BOTTOM - top
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{left:.2f} {top:.2f} {width:.2f} {height:.2f}" '
        f'width="{width:.2f}" height="{height:.2f}" role="img" aria-labelledby="title">'
        '<title id="title">National Institutes of Health: National Human Genome Research Institute</title>'
        f"{box_path()}{chevron_path()}{nih_letters_path()}"
        f'<path d="{" ".join(text_paths)}" fill="{BLACK}"/>'
        "</svg>\n"
    )
    OUTPUT_PATH.write_text(svg, encoding="utf-8")
    print(f"Wrote {OUTPUT_PATH.relative_to(PROJECT_DIR)} ({width:.1f} x {height:.1f} px artwork)")


if __name__ == "__main__":
    main()
