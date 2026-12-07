"""
Builds the InsightMiner brand files in this folder: the mark, the app icon and the logo lockups.

The wordmark is drawn as outlines from Barlow Condensed 600 (the app's display face, from
web/node_modules/@fontsource), so the SVGs look the same where the font is not installed, such as
GitHub's README. Run from the repo root after `npm install` in web/:

    python docs/brand/build.py
"""
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

HERE = Path(__file__).parent
ROOT = HERE.parent.parent
FONT = ROOT / "web/node_modules/@fontsource/barlow-condensed/files/barlow-condensed-latin-600-normal.woff"

INK, PANEL, STEEL, YELLOW = "#0B0D10", "#E6E8EB", "#6B7178", "#FFD400"
FACET_LIGHT, FACET_DARK, TILE_RULE = "#FFE46B", "#E3B500", "#343B44"

# The gem on a 32-unit grid: a crown in three yellow facets (finding no. 1), two ranked rows cut by
# the pavilion facets, a steel tip, and a four-point glint.
CROWN = [("10,5 13,5 11,10.5 4.5,10.5", FACET_LIGHT), ("13,5 19,5 21,10.5 11,10.5", YELLOW),
         ("19,5 22,5 27.5,10.5 21,10.5", FACET_DARK)]
ROWS = ["4.9,12.5 11.04,12.5 12.3,17 7.9,17", "12.08,12.5 19.92,12.5 18.66,17 13.34,17",
        "20.96,12.5 27.1,12.5 24.1,17 19.7,17",
        "9.4,19 12.86,19 13.84,22.5 11.6,22.5", "13.9,19 18.1,19 17.12,22.5 14.88,22.5",
        "19.14,19 22.6,19 20.4,22.5 18.16,22.5"]
TIP = "13.1,24.5 18.9,24.5 16,28.5"
GLINT = "M27.5 0.6L28.35 2.65L30.4 3.5L28.35 4.35L27.5 6.4L26.65 4.35L24.6 3.5L26.65 2.65Z"


def gem(rows: str, glint: str) -> str:
    parts = [f'<polygon points="{p}" fill="{c}"/>' for p, c in CROWN]
    parts += [f'<polygon points="{p}" fill="{rows}"/>' for p in ROWS]
    parts += [f'<polygon points="{TIP}" fill="{STEEL}"/>', f'<path d="{GLINT}" fill="{glint}"/>']
    return "".join(parts)


def mark(on_dark: bool) -> str:
    return gem(PANEL, YELLOW) if on_dark else gem(INK, INK)


def icon() -> str:
    return (f'<rect x=".5" y=".5" width="31" height="31" rx="6.5" fill="{INK}" stroke="{TILE_RULE}"/>'
            f'<g transform="translate(3.2 3.6) scale(.8)">{mark(True)}</g>')


def wordmark(text: str, size: float, tracking: float) -> tuple[str, float, float]:
    """The text as one SVG path at `size` px with the baseline at y=0; returns (path, width, cap height)."""
    font = TTFont(FONT)
    glyphs, cmap, upm = font.getGlyphSet(), font.getBestCmap(), font["head"].unitsPerEm
    scale, x, paths = size / upm, 0.0, []
    for n, char in enumerate(text):
        name = cmap[ord(char)]
        pen = SVGPathPen(glyphs)
        glyphs[name].draw(TransformPen(pen, (scale, 0, 0, -scale, x, 0)))
        paths.append(pen.getCommands())
        x += glyphs[name].width * scale + (tracking * size if n < len(text) - 1 else 0)
    cap = font["OS/2"].sCapHeight * scale
    return " ".join(paths), x, cap


def svg(width: float, height: float, body: str, title: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:g} {height:g}" '
            f'width="{width:g}" height="{height:g}" role="img" aria-label="{title}">'
            f"<title>{title}</title>{body}</svg>\n")


def lockup(on_dark: bool) -> str:
    """Mark and wordmark side by side; the gem body spans the wordmark's cap height."""
    path, width, cap = wordmark("INSIGHTMINER", 56, 0.14)
    s = cap / 23.5               # gem body runs from y=5 to y=28.5 on its grid
    pad = 4
    top = pad + 0.6 * s          # room for the glint above the crown
    baseline = top - 0.6 * s + 28.5 * s
    mark_w = 30.4 * s
    gap = 18
    text_x = pad + (mark_w - 4.5 * s) + gap
    body = (f'<g transform="translate({pad - 4.5 * s:.2f} {top - 0.6 * s:.2f}) scale({s:.4f})">{mark(on_dark)}</g>'
            f'<path transform="translate({text_x:.2f} {baseline:.2f})" d="{path}" fill="{PANEL if on_dark else INK}"/>')
    return svg(round(text_x + width + pad), round(baseline + pad), body, "InsightMiner")


def main() -> None:
    files = {
        "mark.svg": svg(32, 32, mark(False), "InsightMiner"),
        "mark-dark.svg": svg(32, 32, mark(True), "InsightMiner"),
        "icon.svg": svg(32, 32, icon(), "InsightMiner"),
        "logo.svg": lockup(False),
        "logo-dark.svg": lockup(True),
    }
    for name, content in files.items():
        (HERE / name).write_text(content, encoding="utf-8")
    (ROOT / "web/public/favicon.svg").write_text(files["icon.svg"], encoding="utf-8")
    print("wrote", ", ".join(files), "and web/public/favicon.svg")


if __name__ == "__main__":
    main()
