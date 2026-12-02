"""The whiteboard marker palette (ADR 0012, D1).

``WHITEBOARD_PALETTE`` is the ordered set of marker colours the user's
whiteboard export (``wb.pdf``) actually uses, extracted at the **vector**
level (PyMuPDF ``page.get_drawings()`` fill colours — the whiteboard exports
marker strokes as filled shapes) and filtered to chromatic colours
(chroma = ``max(channel) - min(channel)`` >= ``HEX_MIN_CHROMA`` = 24, so the
dark board surface and neutral grays are excluded).  Each entry is
``(hex_label, (r, g, b), german_name)`` where ``hex_label`` is the
upper-case six-digit hex (RGB), ``(r, g, b)`` are the exact integer channels
(0-255), and ``german_name`` is an approximate human-readable label that
helps the user recognise the colour (the swatch + hex are the authoritative
identifiers).

The GUI offers one checkbox per palette colour; a checked colour is fed to
the existing hex-keep mechanism (``keep_segments`` / ``hex_keep_mask``,
ADR 0004) as a single-colour point, so checking it keeps that marker colour
un-inverted.  ``DEFAULT_KEEP_HEXES`` are the colours checked on startup —
the user's red and green markers, which reproduce the historical
``keep_colors={red, green}`` default for this board.

The palette is a **static constant** (not loaded from a file): the user's
whiteboard colours are a fixed set for this deployment.  A colour that is
*not* in the palette (e.g. a 16th marker the user discovers) is added via
the "Zusätzliche Hex-Farben" field — the same mechanism, no code change.
"""

from __future__ import annotations

from typing import FrozenSet, Tuple

#: One palette colour: ``(hex_label, (r, g, b), german_name)``.  ``hex_label``
#: is the upper-case six-digit RGB hex; ``(r, g, b)`` are the exact integer
#: channels (0-255); ``german_name`` is an approximate label.
PaletteEntry = Tuple[str, Tuple[int, int, int], str]

#: The 15 chromatic marker colours of the user's whiteboard, in display
#: order (the GUI lays them out 2 per row).  Values are the exact vector
#: fills from ``wb.pdf`` (see ADR 0012, Kontext).
WHITEBOARD_PALETTE: Tuple[PaletteEntry, ...] = (
    ("F75858", (247, 88, 88), "Rot"),
    ("1985E8", (25, 133, 232), "Blau"),
    ("FEE742", (254, 231, 66), "Gelb"),
    ("FFD892", (255, 216, 146), "Pfirsich"),
    ("33A34D", (51, 163, 77), "Grün"),
    ("BB6338", (187, 99, 56), "Braun"),
    ("FE7400", (254, 116, 0), "Orange"),
    ("B23CC7", (178, 60, 199), "Violett"),
    ("01529D", (1, 82, 157), "Dunkelblau"),
    ("58E7D1", (88, 231, 209), "Türkis"),
    ("61B5F8", (97, 181, 248), "Hellblau"),
    ("84144B", (132, 20, 75), "Bordeaux"),
    ("C3FF00", (195, 255, 0), "Limette"),
    ("FDC3C2", (253, 195, 194), "Hellrosa"),
    ("FF449C", (255, 68, 156), "Pink"),
)

#: Palette colours checked by default on startup (the user's red + green
#: markers = the historical ``keep_colors={red, green}`` behaviour,
#: expressed as specific whiteboard colours).  A subset of the palette hex
#: labels.
DEFAULT_KEEP_HEXES: FrozenSet[str] = frozenset({"F75858", "33A34D"})
