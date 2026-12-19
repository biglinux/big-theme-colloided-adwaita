#!/usr/bin/env python3
"""Write the SVGs of the Big-Colloided Plasma style.

Everything is a flat shape colored by the system color scheme. Shadows are
libadwaita's box-shadows, rasterized here. Files the style does not ship fall
back to Breeze.
"""

import base64
import functools
import gzip
import math
import struct
import zlib
from pathlib import Path

STYLE_DIR = Path(__file__).resolve().parent.parent / "usr/share/plasma/desktoptheme/big-colloided"

# Defaults for other renderers; Plasma replaces them with the scheme's colors.
SCHEME = {
    "Text": "#232629",
    "Background": "#eff0f1",
    "ViewBackground": "#ffffff",
    "Highlight": "#3584e4",
    "HighlightedText": "#ffffff",
    "NeutralText": "#f67400",
    "PositiveText": "#27ae60",
}
# Radii, control sizes and fill opacities follow libadwaita.
CONTROL_RADIUS = 9
CARD_RADIUS = 12
# Panel ends: round at the default 40px thickness, stretched with any other.
PANEL_RADIUS = 20
# Depth of the panel's border pieces: the outline in the outer unit and fill in the
# rest, so where KSvg rounds a piece edge at a fractional scale it rounds fill.
PANEL_BORDER = 2
WINDOW_RADIUS = 15
# The raised button frame also draws the 16px check box: 6 is libadwaita's check
# radius, and corners wider than 8 overlap at that size.
CHECK_RADIUS = 6
# libadwaita mixes the text color into the background at these opacities.
FILL = 0.1
TROUGH = 0.15
LINE = 0.15
# White over the window background: libadwaita's lighter cards and popovers in
# dark schemes, with no visible change in light ones.
RAISE = 0.08
# Panel task indicators carry state on their own: 3:1 (WCAG 1.4.11) on an
# opaque panel.
EDGE = 0.58
# libadwaita's box-shadow layers: y offset, blur, spread, opacity of black.
POPOVER_SHADOW = ((0, 0, 1, 0.05), (1, 5, 1, 0.09), (2, 14, 3, 0.05))
CARD_SHADOW = ((0, 0, 1, 0.03), (1, 3, 1, 0.07), (2, 6, 2, 0.03))
# Shadow bitmap pixels per SVG unit.
PIXELS = 2
SIDES = ("top", "right", "bottom", "left")
PIECES = ("topleft", "top", "topright", "left", "center", "right", "bottomleft", "bottom", "bottomright")


def num(value):
    return f"{value:g}"


def paint(color, d, alpha=1):
    opacity = "" if alpha == 1 else f' fill-opacity="{num(alpha)}"'
    if color in ("black", "white"):
        fill = "#000" if color == "black" else "#fff"
        return f'<path fill="{fill}"{opacity} d="{d}"/>'
    return f'<path class="ColorScheme-{color}" fill="currentColor"{opacity} d="{d}"/>'


def rect(x, y, w, h):
    return f"M{num(x)} {num(y)}h{num(w)}v{num(h)}h{num(-w)}z"


def circle(center, r):
    return f"M{num(center - r)} {num(center)}a{num(r)} {num(r)} 0 1 0 {num(2 * r)} 0a{num(r)} {num(r)} 0 1 0 {num(-2 * r)} 0z"


def disc(color, size, r, alpha=1):
    return paint(color, circle(size / 2, r), alpha)


def ring(color, size, r, width, alpha=1):
    # The inner circle winds the other way, which leaves the middle empty.
    c, i = size / 2, r - width
    inner = f"M{num(c - i)} {num(c)}a{num(i)} {num(i)} 0 1 1 {num(2 * i)} 0a{num(i)} {num(i)} 0 1 1 {num(-2 * i)} 0z"
    return paint(color, circle(c, r) + inner, alpha)


class Svg:
    def __init__(self):
        self.elements = []
        self.gradients = {}
        self.y = 0

    def add(self, name, w, h, body=""):
        """An element whose bounds are exactly w by h, which is what KSvg measures."""
        self.elements.append(
            f'<g id="{name}" transform="translate(0 {num(self.y)})">'
            f'<path fill="none" d="{rect(0, 0, w, h)}"/>{body}</g>'
        )
        self.y += h + 2

    def frame(self, prefix, corner, middle, *layers):
        for index, piece in enumerate(PIECES):
            row, col = divmod(index, 3)
            w = middle if col == 1 else corner
            h = middle if row == 1 else corner
            body = "".join(layer(self, col, row, w, h) for layer in layers)
            self.add(f"{prefix}-{piece}" if prefix else piece, w, h, body)

    def margins(self, prefix, top, right, bottom, left, kind="margin"):
        for side, value in zip(SIDES, (top, right, bottom, left)):
            name = f"{prefix}-hint-{side}-{kind}" if prefix else f"hint-{side}-{kind}"
            value = value or 0.001
            self.add(name, *((4, value) if side in ("top", "bottom") else (value, 4)))

    def text(self):
        # Stretched borders paint once; without the hint KSvg tiles them.
        self.add("hint-stretch-borders", 4, 4)
        style = "".join(f".ColorScheme-{name}{{color:{value}}}" for name, value in SCHEME.items())
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'width="64" height="{num(self.y)}">'
            f'<defs><style type="text/css" id="current-color-scheme">{style}</style>'
            f"{''.join(self.gradients.values())}</defs>{''.join(self.elements)}</svg>\n"
        )


def box(color, radius, alpha=1, inset=0, width=None):
    """A rounded rectangle, filled, or only its outline when width is given."""

    def layer(_svg, col, row, w, h):
        def point(x, y):
            return f"{num(w - x if col == 2 else x)} {num(h - y if row == 2 else y)}"

        i = inset
        depth = None if width is None else i + width
        if col == 1 and row == 1:
            return paint(color, rect(0, 0, w, h), alpha) if width is None else ""
        if col == 1:
            end = h if depth is None else depth
            return paint(color, f"M{point(0, i)}L{point(w, i)}L{point(w, end)}L{point(0, end)}z", alpha)
        if row == 1:
            end = w if depth is None else depth
            return paint(color, f"M{point(i, 0)}L{point(end, 0)}L{point(end, h)}L{point(i, h)}z", alpha)
        sweep = 0 if (col == 2) != (row == 2) else 1
        r = radius
        d = f"M{point(i, h)}L{point(i, i + r)}A{num(r)} {num(r)} 0 0 {sweep} {point(i + r, i)}L{point(w, i)}"
        if width is None:
            d += f"L{point(w, h)}z"
        else:
            inner = max(r - width, 0)
            d += (
                f"L{point(w, depth)}L{point(depth + inner, depth)}"
                f"A{num(inner)} {num(inner)} 0 0 {1 - sweep} {point(depth, depth + inner)}L{point(depth, h)}z"
            )
        return paint(color, d, alpha)

    return layer


def capsule_path(along, across, length, vertical, line):
    """One piece of capsule(), filled or only its line.

    Along the bar it is the start, middle or end; across it, the border piece on
    one side, the inside, or the border piece on the other side, drawn as a mirror
    of the first.
    """
    r, b = PANEL_RADIUS, PANEL_BORDER

    def point(u, v):
        u = length - u if along == 2 else u
        if across == 1:
            v -= b
        elif across == 2:
            v = b - v
        return f"{num(v)} {num(u)}" if vertical else f"{num(u)} {num(v)}"

    def arc(radius, sweep, u, v):
        return f"A{num(radius)} {num(radius)} 0 0 {sweep} {point(u, v)}"

    if along == 1:
        if across == 1:
            if line:
                return ""
            start, end = b, 2 * r - b
        else:
            start, end = 0, 1 if line else b
        return f"M{point(0, start)}L{point(length, start)}L{point(length, end)}L{point(0, end)}z"
    sweep = int(vertical ^ (along == 2) ^ (across == 2))
    # Where the outer curve and the line's inner curve cross into the inside piece.
    outer_u = r - math.sqrt(r**2 - (r - b) ** 2)
    inner_u = r - math.sqrt((r - 1) ** 2 - (r - b) ** 2)
    if across != 1:
        d = f"M{point(r, 0)}{arc(r, sweep, outer_u, b)}"
        if line:
            return f"{d}L{point(inner_u, b)}{arc(r - 1, 1 - sweep, r, 1)}z"
        return f"{d}L{point(r, b)}z"
    outer = f"{arc(r, sweep, 0, r)}{arc(r, sweep, outer_u, 2 * r - b)}"
    if line:
        inner = f"{arc(r - 1, 1 - sweep, 1, r)}{arc(r - 1, 1 - sweep, inner_u, b)}"
        return f"M{point(outer_u, b)}{outer}L{point(inner_u, 2 * r - b)}{inner}z"
    return f"M{point(r, b)}L{point(outer_u, b)}{outer}L{point(r, 2 * r - b)}z"


def capsule(svg, prefix, vertical, *layers):
    """A bar with round ends that KSvg stretches across the thickness.

    The outline along the bar lies in border pieces, so Plasma drops it at the
    screen edge of a panel that does not float. Each end is one piece between
    them, so the curve follows the panel at any thickness.
    """
    r, b = PANEL_RADIUS, PANEL_BORDER
    for along in range(3):
        length = 12 if along == 1 else r
        for across in range(3):
            depth = 2 * r - 2 * b if across == 1 else b
            body = "".join(
                paint(color, d, alpha)
                for color, alpha, line in layers
                if (d := capsule_path(along, across, length, vertical, line))
            )
            piece = PIECES[along * 3 + across] if vertical else PIECES[across * 3 + along]
            size = (depth, length) if vertical else (length, depth)
            svg.add(f"{prefix}-{piece}" if prefix else piece, *size, body)


def bar(color, side, size, alpha=1, ends=True):
    """A line along one side of the frame; without ends it stops short of the corners."""

    def layer(_svg, col, row, w, h):
        along = col if side in ("top", "bottom") else row
        if not ends and along != 1:
            return ""
        if (side == "top" and row == 0) or (side == "bottom" and row == 2):
            return paint(color, rect(0, 0 if row == 0 else h - size, w, size), alpha)
        if (side == "left" and col == 0) or (side == "right" and col == 2):
            return paint(color, rect(0 if col == 0 else w - size, 0, size, h), alpha)
        return ""

    return layer


def strip(color, side, alpha=1, size=None):
    """The square frame, or a line along one side of it, 1px short of both ends."""

    def layer(_svg, col, row, w, h):
        horizontal = side in ("top", "bottom")
        along, across = (col, row) if horizontal else (row, col)
        length, depth = (w, h) if horizontal else (h, w)
        start = 1 if along == 0 else 0
        length -= start + (1 if along == 2 else 0)
        offset = 0
        if size is not None:
            if across != (0 if side in ("top", "left") else 2):
                return ""
            offset, depth = (0 if across == 0 else depth - size), size
        area = (start, offset, length, depth) if horizontal else (offset, start, depth, length)
        return paint(color, rect(*area), alpha)

    return layer


def span(t, box_, radius):
    """Left and right edge of a rounded rectangle at height t."""
    left, top, right, bottom = box_
    depth = min(t - top, bottom - t)
    cut = radius - math.sqrt(radius**2 - (radius - depth) ** 2) if depth < radius else 0
    return left + cut, right - cut


def coverage(x, y, box_, radius):
    """How much of the pixel at x, y the rounded rectangle covers (4x4 samples)."""
    offsets = [(i - 1.5) / (4 * PIXELS) for i in range(4)]
    inside = 0
    for dy in offsets:
        if box_[1] < y + dy < box_[3]:
            left, right = span(y + dy, box_, radius)
            inside += sum(left < x + dx < right for dx in offsets)
    return inside / 16


def blurred(x, y, box_, radius, sigma):
    """The Gaussian-blurred rounded rectangle at x, y: exact across, summed down."""
    start, stop = max(box_[1], y - 3 * sigma), min(box_[3], y + 3 * sigma)
    if stop <= start:
        return 0
    steps = math.ceil((stop - start) / min(0.5, sigma / 4))
    step, k = (stop - start) / steps, sigma * math.sqrt(2)
    total = 0
    for i in range(steps):
        t = start + (i + 0.5) * step
        left, right = span(t, box_, radius)
        total += math.exp(-(((y - t) / k) ** 2)) * (math.erf((x - left) / k) - math.erf((x - right) / k))
    return total * step / (2 * k * math.sqrt(math.pi))


def png(width, height, alphas):
    """A black image with the given alpha per pixel."""

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    rows = b"".join(
        b"\0" + bytes(value for alpha in alphas[y * width : (y + 1) * width] for value in (0, alpha))
        for y in range(height)
    )
    header = struct.pack(">IIBBBBB", width, height, 8, 4, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b"")


@functools.cache
def shadow_image(x0, y0, columns, rows, window, radius, layers):
    """CSS outer box-shadows of a square window, sampled from x0, y0."""
    frame_box = (0, 0, window, window)
    alphas = []
    for row in range(rows):
        y = y0 + (row + 0.5) / PIXELS
        for column in range(columns):
            x = x0 + (column + 0.5) / PIXELS
            clear = 1
            for offset, blur, spread, opacity in layers:
                cast = (-spread, offset - spread, window + spread, window + offset + spread)
                shape = blurred if blur else coverage
                extra = (blur / 2,) if blur else ()
                clear *= 1 - opacity * shape(x, y, cast, radius + spread, *extra)
            # CSS clips an outer shadow to the outside of its own box.
            alphas.append(round(255 * (1 - clear) * (1 - coverage(x, y, frame_box, radius))))
    return base64.b64encode(png(columns, rows, alphas)).decode()


def shadow(layers, radius, pad):
    """A frame layer whose outer edge lies pad units outside the window."""

    def layer(_svg, col, row, w, h):
        if col == 1 and row == 1:
            return ""
        # Large enough that the middle of a side is clear of both corners.
        window = 200
        x0 = (-pad, window / 2, window + pad - w)[col]
        y0 = (-pad, window / 2, window + pad - h)[row]
        # The sides are uniform along their length: one unit, stretched.
        columns, rows = (PIXELS if col == 1 else w * PIXELS), (PIXELS if row == 1 else h * PIXELS)
        data = shadow_image(x0, y0, columns, rows, window, radius, layers)
        return (
            f'<image width="{num(w)}" height="{num(h)}" preserveAspectRatio="none" '
            f'xlink:href="data:image/png;base64,{data}"/>'
        )

    return layer


def knob(svg, size, r):
    """libadwaita's handle: 80% white in both color schemes, over a soft shadow."""
    c = size / 2
    name = f"k{size}"
    svg.gradients[name] = (
        f'<radialGradient id="{name}" gradientUnits="userSpaceOnUse" cx="{num(c)}" cy="{num(c + 1)}" '
        f'r="{num(r + 1)}"><stop offset="{num(round((r - 2) / (r + 1), 3))}" stop-opacity="0.3"/>'
        '<stop offset="1" stop-opacity="0"/></radialGradient>'
    )
    return (
        f'<path fill="url(#{name})" d="{rect(0, 0, size, size)}"/>'
        + disc("ViewBackground", size, r)
        + disc("white", size, r, 0.8)
    )


def under_raise(alpha):
    """The background opacity that adds up to alpha under the RAISE layer."""
    return 1 - (1 - alpha) / (1 - RAISE)


def popup(radius, alpha, layers=None):
    """Menus, dialogs and tooltips. libadwaita gives tooltips a border and no shadow."""
    svg = Svg()
    edge = () if layers else (box("Text", radius, LINE, width=1),)
    svg.frame("", radius, 24, box("Background", radius, under_raise(alpha)), box("white", radius, RAISE), *edge)
    svg.frame("mask", radius, 24, box("black", radius))
    svg.margins("", 8, 8, 8, 8)
    svg.margins("", 0, 0, 0, 0, "inset")
    if layers:
        # 19 units hold the widest layer; 14 more keep the sides free of the corner.
        svg.frame("shadow", 19 + radius + 14, 24, shadow(layers, radius, 19))
        svg.margins("shadow", 19, 19, 19, 19)
        svg.margins("shadow", 19, 19, 19, 19, "inset")
    else:
        # Plasma's ToolTip draws this prefix around the frame and, when it is
        # missing, paints the whole frame again, bigger.
        svg.frame("shadow", radius, 24)
        svg.margins("shadow", 0, 0, 0, 0)
    return svg


def panel(alpha):
    svg = Svg()
    # Plasma picks the prefix by screen edge: top and bottom use the unprefixed
    # frame. No margin at the round ends, so the gap around the launcher there
    # equals the one along the sides.
    for prefix, vertical, margins in (
        ("", False, (4, 0, 4, 0)),
        ("west", True, (0, 4, 0, 4)),
        ("east", True, (0, 4, 0, 4)),
    ):
        mask = f"mask-{prefix}" if prefix else "mask"
        capsule(svg, prefix, vertical, ("Background", alpha, False), ("Text", LINE, True))
        capsule(svg, mask, vertical, ("black", 1, False))
        svg.margins(prefix, *margins)
        svg.margins(prefix, 1, 1, 1, 1, "inset")
    # No shadow: its corner tiles cannot stretch with the ends, so they would show
    # as a second, squarer outline around them.
    svg.add("thick-center", 32, 32)
    svg.margins("thick", 8, 8, 8, 8)
    return svg


def widget(alpha, blurred_prefix=False):
    """Desktop widget cards: 12px of shadow around the visible surface."""
    svg = Svg()
    r = CARD_RADIUS
    corner = 12 + r + 6
    cast = shadow(CARD_SHADOW, r, 12)
    surface = (cast, box("Background", r, under_raise(alpha), inset=12), box("white", r, RAISE, inset=12))
    for prefix in ("", "blurred") if blurred_prefix else ("",):
        svg.frame(prefix, corner, 20, *surface)
        svg.margins(prefix, 24, 24, 24, 24)
        svg.margins(prefix, 12, 12, 12, 12, "inset")
    svg.frame("shadow", corner, 20, cast)
    svg.margins("shadow", 24, 24, 24, 24)
    svg.margins("shadow", 12, 12, 12, 12, "inset")
    if blurred_prefix:
        svg.frame("blurred-mask", corner, 20, box("black", r, inset=12))
    return svg


def button():
    svg = Svg()
    r, flat = CHECK_RADIUS, CONTROL_RADIUS
    # Plasma draws "shadow" under a button but over a check box or combo box. It
    # carries the unchecked ring, and the opaque "normal" hides it on buttons.
    ring_layers = (box("Background", r), box("white", r, RAISE), box("Text", r, TROUGH, width=2))
    svg.frame("shadow", r, 24, *ring_layers)
    svg.margins("shadow", 0, 0, 0, 0)
    # ViewBackground because "Background" is the Button color set on a button.
    # hover and pressed are drawn over normal, so their opacities add to FILL.
    svg.frame("normal", r, 24, box("ViewBackground", r), box("white", r, RAISE), box("Text", r, FILL))
    # The margins make a text button 34px tall.
    svg.margins("normal", 8, 10, 8, 10)
    svg.frame("hover", r, 24, box("Text", r, 0.06))
    svg.margins("hover", 0, 0, 0, 0)
    svg.frame("pressed", r, 24, box("Text", r, 0.22))
    svg.margins("pressed", 8, 10, 8, 10)
    # Focus rings are opaque: libadwaita's half opacity falls below 3:1. This one is
    # outside the button, so it also shows around a checked (accent) check box.
    svg.frame("focus", r + 2, 24, box("Highlight", r + 2, width=2))
    svg.margins("focus", 2, 2, 2, 2)
    for prefix, alpha in (("toolbutton-hover", 0.07), ("toolbutton-pressed", 0.16)):
        svg.frame(prefix, flat, 24, box("Text", flat, alpha))
        svg.margins(prefix, 6, 8, 6, 8)
    svg.frame("toolbutton-focus", flat + 2, 24, box("Highlight", flat + 2, width=2))
    svg.margins("toolbutton-focus", 2, 2, 2, 2)
    return svg


def lineedit():
    svg = Svg()
    r = CONTROL_RADIUS
    svg.frame("base", r, 24, box("Text", r, FILL))
    svg.margins("base", 8, 9, 8, 9)
    svg.frame("hover", r, 24)
    svg.margins("hover", 0, 0, 0, 0)
    svg.frame("focus", r, 24, box("Highlight", r, width=2))
    svg.margins("focus", 0, 0, 0, 0)
    svg.add("hint-tile-center", 2, 2)
    svg.add("hint-focus-over-base", 2, 2)
    return svg


def viewitem():
    svg = Svg()
    r = CONTROL_RADIUS
    svg.frame("normal", r, 32)
    for prefix, alpha in (("hover", 0.07), ("selected", FILL), ("selected+hover", 0.13)):
        svg.frame(prefix, r, 32, box("Text", r, alpha))
    svg.add("hint-tile-center", 2, 2)
    return svg


def listitem():
    svg = Svg()
    r = CONTROL_RADIUS
    states = {
        "normal": (),
        "hover": (box("Text", r, 0.1),),
        "pressed": (box("Highlight", r, 0.3), box("Highlight", r, width=1)),
        "section": (box("Text", r, 0.06),),
    }
    for prefix, layers in states.items():
        svg.frame(prefix, r, 12, *layers)
        svg.margins(prefix, 6, 6, 6, 6)
    svg.add("separator", 40, 1, paint("Text", rect(0, 0, 40, 1), LINE))
    svg.add("hint-tile-center", 2, 2)
    return svg


def tabbar():
    svg = Svg()
    # The selected tab is marked by a 3px accent line.
    # "side" is the edge that faces the page.
    for position, side, margins in (
        ("north", "bottom", (10, 6, 10, 6)),
        ("south", "top", (10, 6, 10, 6)),
        ("west", "right", (6, 8, 6, 4)),
        ("east", "left", (6, 4, 6, 8)),
    ):
        svg.frame(f"{position}-active-tab", 3, 24, bar("Highlight", side, 3, ends=False))
        svg.margins(f"{position}-active-tab", *margins)
    svg.add("hint-tile-center", 2, 2)
    return svg


def tasks():
    svg = Svg()
    # Square items with a line from end to end; the 1px gap keeps neighbors apart.
    # The top and bottom panels use the unprefixed frames.
    for position, side in (("", "bottom"), ("west", "left"), ("east", "right")):
        # The line's thickness tells running from minimized without relying on color.
        def line(color, size, alpha=1, side=side):
            return strip(color, side, alpha, size)

        def fill(color, alpha, side=side):
            return strip(color, side, alpha)

        states = {
            "normal": (line("Text", 3, EDGE),),
            "minimized": (line("Text", 1, EDGE),),
            "hover": (fill("Text", 0.1), line("Highlight", 3, 0.7)),
            "focus": (fill("Text", 0.16), line("Highlight", 3)),
            "attention": (fill("NeutralText", 0.3), line("NeutralText", 3)),
            "progress": (fill("PositiveText", 0.3),),
        }
        for state, layers in states.items():
            prefix = f"{position}-{state}" if position else state
            svg.frame(prefix, 3, 24, *layers)
            vertical = position in ("west", "east")
            svg.margins(prefix, *((4, 3, 4, 3) if vertical else (3, 4, 3, 4)))
    plus = paint("Text", rect(4.5, 1, 2, 9) + rect(1, 4.5, 3.5, 2) + rect(6.5, 4.5, 3.5, 2))
    for side in SIDES:
        svg.add(f"group-expander-{side}", 11, 11, plus)
    return svg


def slider():
    svg = Svg()
    # libadwaita's scale: 4px trough, solid accent, 20px light handle.
    svg.frame("groove", 2, 3, box("Text", 2, TROUGH))
    svg.frame("groove-highlight", 2, 3, box("Highlight", 2))
    for axis in ("horizontal", "vertical"):
        handle = knob(svg, 24, 10) + ring("Text", 24, 10, 1, FILL)
        svg.add(f"{axis}-slider-handle", 24, 24, handle)
        hover = disc("white", 24, 10) + ring("Text", 24, 10, 1, FILL)
        svg.add(f"{axis}-slider-hover", 24, 24, hover)
        svg.add(f"{axis}-slider-focus", 24, 24, ring("Highlight", 24, 12, 2))
    svg.add("hint-handle-size", 20, 20)
    return svg


def progressbar():
    svg = Svg()
    svg.frame("bar-inactive", 4, 8, box("Text", 4, TROUGH))
    svg.frame("bar-active", 4, 8, box("Highlight", 4))
    svg.add("hint-bar-size", 8, 8)
    return svg


def scrollbar():
    svg = Svg()
    svg.frame("background-vertical", 7, 2)
    svg.frame("background-horizontal", 7, 2)
    for prefix, alpha in (("slider", 0.2), ("mouseover-slider", 0.4)):
        svg.frame(prefix, 7, 2, box("Text", 4, alpha, inset=3))
    svg.add("hint-scrollbar-size", 14, 14)
    svg.add("hint-tile-center", 2, 2)
    return svg


def switch():
    svg = Svg()
    # libadwaita's 46x26 track with a 20px knob 3px inside it.
    left = "M13 0V26A13 13 0 0 1 13 0z"
    right = "M0 0A13 13 0 0 1 0 26z"
    for prefix, color, alpha in (("inactive", "Text", TROUGH), ("active", "Highlight", 1)):
        svg.add(f"{prefix}-left", 13, 26, paint(color, left, alpha))
        svg.add(f"{prefix}-center", 20, 26, paint(color, rect(0, 0, 20, 26), alpha))
        svg.add(f"{prefix}-right", 13, 26, paint(color, right, alpha))
    # Plasma insets the track by 1px at each end: the handle is 1px wider on each
    # side of the knob, and the bar 2px wider, to keep libadwaita's sizes.
    knob_layers = knob(svg, 26, 10)
    for name, shade in (("handle", ""), ("handle-hover", disc("Text", 26, 10, 0.05)),
                        ("handle-pressed", disc("Text", 26, 10, 0.12))):
        svg.add(name, 28, 26, f'<g transform="translate(1 0)">{knob_layers}{shade}</g>')
    svg.add("handle-focus", 32, 32, ring("Highlight", 32, 16, 2))
    svg.add("hint-bar-size", 48, 26)
    return svg


def radiobutton():
    svg = Svg()
    svg.add("normal", 16, 16, ring("Text", 16, 8, 2, TROUGH))
    svg.add("checked", 16, 16, disc("Highlight", 16, 8))
    svg.add("symbol", 8, 8, disc("HighlightedText", 8, 4))
    svg.add("hover", 16, 16, ring("Text", 16, 8, 2, 0.06))
    svg.add("focus", 20, 20, ring("Highlight", 20, 10, 2))
    svg.add("hint-size", 16, 16)
    return svg


def checkmarks():
    svg = Svg()
    square = "M12 0H20A12 12 0 0 1 32 12V20A12 12 0 0 1 20 32H12A12 12 0 0 1 0 20V12A12 12 0 0 1 12 0z"
    tick = "M7 16.5l3-3 4 4 8-8 3 3-11 11z"
    svg.add("checkbox", 32, 32, paint("Highlight", square) + paint("HighlightedText", tick))
    svg.add("radiobutton", 32, 32, disc("Highlight", 32, 16) + disc("HighlightedText", 32, 6))
    return svg


def frame():
    svg = Svg()
    r = CARD_RADIUS
    for prefix, alpha in (("plain", 0), ("raised", 0.04), ("sunken", 0.06)):
        fill = (box("Text", r, alpha),) if alpha else ()
        svg.frame(prefix, r, 24, *fill, box("Text", r, LINE, width=1))
        svg.margins(prefix, 6, 6, 6, 6)
    return svg


def menubaritem():
    svg = Svg()
    r = CONTROL_RADIUS
    for prefix, layers in (("normal", ()), ("hover", (box("Text", r, 0.1),)), ("pressed", (box("Text", r, 0.16),))):
        svg.frame(prefix, r, 12, *layers)
        svg.margins(prefix, 6, 6, 6, 6)
    return svg


def plasmoidheading():
    svg = Svg()
    for prefix, side in (("header", "bottom"), ("footer", "top")):
        svg.frame(prefix, 6, 32, bar("Text", side, 1, LINE))
    svg.margins("", 6, 6, 6, 6)
    return svg


# Plasma reads translucent/ when the compositor offers blur, the plain files when
# it does not, and solid/ by name (opaque panel; menus, combo popups and tooltips
# inside applets). The last group is why the solid tooltip is slightly translucent.
FILES = {}
for folder, popups, tooltips, panels, cards in (
    ("translucent/", 0.86, 0.82, 0.7, 0.8),
    ("", 0.96, 0.95, 0.91, 0.94),
    ("solid/", 1, 0.9, 1, 1),
):
    FILES |= {
        f"{folder}dialogs/background": functools.partial(popup, WINDOW_RADIUS, popups, POPOVER_SHADOW),
        f"{folder}widgets/tooltip": functools.partial(popup, CONTROL_RADIUS, tooltips),
        f"{folder}widgets/panel-background": functools.partial(panel, panels),
        f"{folder}widgets/background": functools.partial(widget, cards, blurred_prefix=folder == "translucent/"),
    }
FILES |= {
    "widgets/translucentbackground": lambda: widget(0.8),
    "widgets/button": button,
    "widgets/lineedit": lineedit,
    "widgets/viewitem": viewitem,
    "widgets/listitem": listitem,
    "widgets/tabbar": tabbar,
    "widgets/tasks": tasks,
    "widgets/slider": slider,
    "widgets/bar_meter_horizontal": progressbar,
    "widgets/scrollbar": scrollbar,
    "widgets/switch": switch,
    "widgets/radiobutton": radiobutton,
    "widgets/checkmarks": checkmarks,
    "widgets/frame": frame,
    "widgets/menubaritem": menubaritem,
    "widgets/plasmoidheading": plasmoidheading,
}


def main():
    for name, build in FILES.items():
        path = STYLE_DIR / f"{name}.svgz"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.unlink(missing_ok=True)
        # mtime=0 keeps the output identical from run to run.
        path.write_bytes(gzip.compress(build().text().encode(), 9, mtime=0))


if __name__ == "__main__":
    main()
