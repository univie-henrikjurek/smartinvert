"""Palette tests (ADR 0012, D1): the whiteboard marker palette constant is
well-formed, its colours are all excludable via ``hex_keep_mask`` (chroma
>= HEX_MIN_CHROMA), and its defaults are the historical red+green markers."""

from smartboard_invert.palette import DEFAULT_KEEP_HEXES, WHITEBOARD_PALETTE
from smartboard_invert.processing import HEX_MIN_CHROMA


def _chroma(rgb):
    r, g, b = rgb
    return max(r, g, b) - min(r, g, b)


def test_palette_has_15_entries():
    assert len(WHITEBOARD_PALETTE) == 15


def test_palette_hexes_are_unique():
    hexes = [hex_label for hex_label, _rgb, _name in WHITEBOARD_PALETTE]
    assert len(hexes) == len(set(hexes)), "duplicate hex labels in the palette"


def test_palette_entries_are_well_formed():
    for hex_label, rgb, name in WHITEBOARD_PALETTE:
        assert isinstance(hex_label, str) and len(hex_label) == 6, hex_label
        assert hex_label == hex_label.upper(), f"hex must be upper-case: {hex_label}"
        int(hex_label, 16)  # valid hex or raises ValueError
        assert isinstance(name, str) and name, f"missing name for {hex_label}"
        assert len(rgb) == 3, rgb
        for channel in rgb:
            assert isinstance(channel, int) and not isinstance(channel, bool), rgb
            assert 0 <= channel <= 255, rgb
        # hex_label and rgb must describe the same colour
        packed = int(hex_label, 16)
        expected = ((packed >> 16) & 0xFF, (packed >> 8) & 0xFF, packed & 0xFF)
        assert tuple(rgb) == expected, f"{hex_label} != {rgb}"


def test_all_palette_colours_are_chromatic():
    # Every palette colour must clear the hex_keep_mask chroma guard,
    # otherwise checking it would have no effect (ADR 0004, D2).
    for hex_label, rgb, _name in WHITEBOARD_PALETTE:
        assert _chroma(rgb) >= HEX_MIN_CHROMA, (
            f"{hex_label} chroma {_chroma(rgb)} < {HEX_MIN_CHROMA}: "
            "would be filtered out by hex_keep_mask"
        )


def test_defaults_are_subset_of_palette():
    palette_hexes = {hex_label for hex_label, _rgb, _name in WHITEBOARD_PALETTE}
    assert DEFAULT_KEEP_HEXES <= palette_hexes


def test_defaults_are_the_red_and_green_markers():
    by_hex = {hex_label: rgb for hex_label, rgb, _name in WHITEBOARD_PALETTE}
    assert DEFAULT_KEEP_HEXES == frozenset({"F75858", "33A34D"})
    # sanity: F75858 is a red-dominant colour, 33A34D a green-dominant one
    r, g, b = by_hex["F75858"]
    assert r > g and r > b, by_hex["F75858"]
    r, g, b = by_hex["33A34D"]
    assert g > r and g > b, by_hex["33A34D"]
