"""GUI tests: the "Auf Board zuschneiden (Rand entfernen)" checkbox
(ADR 0003, D4) and the "Zusätzliche Hex-Farben" entry (ADR 0004, D1/D4) –
the controls exist, have the documented defaults, and are passed through to
``process_pdf(crop=...)`` / ``process_pdf(keep_segments=...)``.

Tkinter needs a display.  The whole module is skipped when tkinter is not
installed (headless venvs) or no display can be opened – consistent with the
coverage gate, which excludes gui.py for exactly this reason (pyproject.toml).
"""

from __future__ import annotations

import threading
from pathlib import Path

import pytest

pytest.importorskip("tkinter")

from smartboard_invert import gui  # noqa: E402
from smartboard_invert.pdfpipeline import PageResult, ProcessResult  # noqa: E402
from smartboard_invert.processing import KEEPABLE_COLORS  # noqa: E402


@pytest.fixture
def tk_root():
    from tkinter import TclError, Tk

    try:
        root = Tk()
    except TclError as e:
        pytest.skip(f"no X display available: {e}")
    yield root
    root.destroy()
    # Deterministically finalize the (now unreachable) app objects of this
    # test HERE, in the main thread.  The app and its event queue form a
    # reference cycle, so without this the cyclic GC would collect them at
    # an arbitrary later allocation point — possibly in a WORKER thread of
    # a later test.  There, the tkinter Variable.__del__ finalizers would
    # call into the dead Tcl interpreter from the wrong thread (RuntimeError
    # / Tcl lock contention with a concurrent main-thread GC = the test
    # suite's mysterious "processing worker did not finish" hangs).
    import gc

    gc.collect()


def _dummy_pdf(tmp_path: Path) -> Path:
    """A REAL minimal 1-page PDF (fitz-generated).

    The ADR 0011, D2 pre-check runs the real ``diagnose_pdf`` on the input
    in ``start_processing`` — a fake ``%PDF-1.4 dummy`` header would fail
    the pre-check ("not a valid PDF") and abort every worker test.  The
    stubbed ``process_pdf`` never reads the bytes, but the input must be a
    valid PDF and must exist (job planning requirement).
    """
    p = tmp_path / "in.pdf"
    if not p.exists():
        # project compat shim (PyMuPDF 2.x deprecates `import fitz`)
        from smartboard_invert.processing import fitz

        doc = fitz.open()
        doc.new_page()
        doc.save(str(p))
        doc.close()
    return p


def _run_start(app) -> None:
    """Call start_processing and wait for the worker thread to finish."""
    before = {t for t in threading.enumerate()}
    app.start_processing()
    for t in threading.enumerate():
        if t not in before:
            t.join(timeout=15)
            assert not t.is_alive(), "processing worker did not finish"


class TestCropCheckbox:
    def test_crop_var_exists_and_defaults_on(self, tk_root):
        app = gui.SmartboardGUI(tk_root)
        assert hasattr(app, "crop_var")
        assert app.crop_var.get() == 1  # ADR 0006: crop is the default

    def _start_with_crop(self, app, monkeypatch, crop_value, tmp_path):
        """Start a run with a stubbed process_pdf; return (args, kwargs) of
        the recorded call."""
        calls = []

        def fake_process_pdf(*args, **kwargs):
            calls.append((args, kwargs))
            from smartboard_invert.pdfpipeline import ProcessResult

            return ProcessResult(input_path=args[0], output_path=args[1])

        monkeypatch.setattr(gui, "process_pdf", fake_process_pdf)
        app.input_path.delete(0, "end")
        app.input_path.insert(0, str(_dummy_pdf(tmp_path)))
        app.output_path.delete(0, "end")
        app.output_path.insert(0, str(tmp_path / "out.pdf"))
        app.crop_var.set(crop_value)
        _run_start(app)
        assert calls, "process_pdf was not called"
        return calls[0]

    def test_crop_checked_reaches_process_pdf(self, tk_root, monkeypatch, tmp_path):
        app = gui.SmartboardGUI(tk_root)
        _args, kwargs = self._start_with_crop(app, monkeypatch, 1, tmp_path)
        assert kwargs["crop"] is True

    def test_crop_default_reaches_process_pdf_as_true(self, tk_root, monkeypatch, tmp_path):
        """ADR 0006: the (on-by-default) checkbox must reach process_pdf as
        crop=True."""
        app = gui.SmartboardGUI(tk_root)
        _args, kwargs = self._start_with_crop(app, monkeypatch, app.crop_var.get(), tmp_path)
        assert kwargs["crop"] is True


class TestSimplifiedOptions:
    """ADR 0005, D1/D2: the legacy CLAHE / noise-cleaning checkboxes are gone
    from the GUI.  The marker-colour controls are now the whiteboard palette
    (ADR 0012), which feeds ``keep_segments``; since ADR 0014 the GUI passes
    ``keep_colors=KEEPABLE_COLORS`` by default (the four base marker colours
    are kept un-inverted; the "Stiftfarben auch invertieren" checkbox removes
    them from the keep set)."""

    def test_removed_controls_do_not_exist(self, tk_root):
        app = gui.SmartboardGUI(tk_root)
        # ADR 0005: the legacy CLAHE / noise-cleaning checkboxes are gone.
        # The former keep_red_var/keep_green_var named-colour variables are
        # gone too — ADR 0012 D2 replaced them with the whiteboard palette.
        for attr in ("clahe_var", "clean_var"):
            assert not hasattr(app, attr), f"{attr} must be removed (ADR 0005)"
        # ADR 0009: the DPI slider (and its variable / readout label) is
        # gone from the GUI (ADR 0011 D1 keeps it out of the advanced
        # section as well)
        for attr in ("dpi_var", "dpi_slider", "dpi_value"):
            assert not hasattr(app, attr), f"{attr} must be removed (ADR 0009)"

    def test_remaining_controls_exist(self, tk_root):
        app = gui.SmartboardGUI(tk_root)
        for attr in (
            "invert_var",
            "crop_var",
            "bg_var",
            "keep_hex_entry",
            # ADR 0011 D1: advanced section
            "advanced_btn",
            "advanced_frame",
            # ADR 0012 D2: the whiteboard palette replaces the four
            # keep_red_var/keep_green_var/keep_blue_var/keep_yellow_var vars
            "_palette_vars",
        ):
            assert hasattr(app, attr), f"{attr} must still exist"

    def test_old_named_colour_vars_are_gone(self, tk_root):
        """ADR 0012, D2: the four generic Rot/Grün/Blau/Gelb variables are
        removed from the GUI (the palette replaces them)."""
        app = gui.SmartboardGUI(tk_root)
        for attr in (
            "keep_red_var",
            "keep_green_var",
            "keep_blue_var",
            "keep_yellow_var",
        ):
            assert not hasattr(app, attr), f"{attr} must be removed (ADR 0012)"

    def test_no_dpi_reaches_process_pdf(self, tk_root, monkeypatch, tmp_path):
        """ADR 0009: the GUI must not pass a dpi at all — the pipeline
        default (150) applies."""
        calls = []

        def fake_process_pdf(*args, **kwargs):
            calls.append((args, kwargs))
            from smartboard_invert.pdfpipeline import ProcessResult

            return ProcessResult(input_path=args[0], output_path=args[1])

        monkeypatch.setattr(gui, "process_pdf", fake_process_pdf)
        app = gui.SmartboardGUI(tk_root)
        app.input_path.delete(0, "end")
        app.input_path.insert(0, str(_dummy_pdf(tmp_path)))
        app.output_path.delete(0, "end")
        app.output_path.insert(0, str(tmp_path / "out.pdf"))
        _run_start(app)
        assert calls, "process_pdf was not called"
        assert "dpi" not in calls[0][1], "GUI must not pass a DPI (ADR 0009)"

    def test_default_run_reaches_process_pdf(self, tk_root, monkeypatch, tmp_path):
        """ADR 0012 / P11-D-1 + ADR 0014 / P13-D-1: the untouched default run
        keeps the board's red + green markers via ``keep_segments`` AND keeps
        the four base marker colours via ``keep_colors`` (the default-unchecked
        "Stiftfarben auch invertieren" → ``KEEPABLE_COLORS``)."""
        from smartboard_invert.palette import DEFAULT_KEEP_HEXES, WHITEBOARD_PALETTE

        calls = []

        def fake_process_pdf(*args, **kwargs):
            calls.append((args, kwargs))
            from smartboard_invert.pdfpipeline import ProcessResult

            return ProcessResult(input_path=args[0], output_path=args[1])

        monkeypatch.setattr(gui, "process_pdf", fake_process_pdf)
        app = gui.SmartboardGUI(tk_root)
        app.input_path.delete(0, "end")
        app.input_path.insert(0, str(_dummy_pdf(tmp_path)))
        app.output_path.delete(0, "end")
        app.output_path.insert(0, str(tmp_path / "out.pdf"))
        _run_start(app)
        assert calls, "process_pdf was not called"
        kwargs = calls[0][1]
        # P13-D-1 (ADR 0014): the default run keeps the four base marker
        # colours (keep_colors = KEEPABLE_COLORS), independent of the palette
        assert kwargs["keep_colors"] == KEEPABLE_COLORS
        # P11-FR-3: the default-checked palette colours become keep-segments
        expected_segments = tuple(
            ((r, g, b), (r, g, b))
            for _hex, (r, g, b), _n in WHITEBOARD_PALETTE
            if _hex in DEFAULT_KEEP_HEXES
        )
        assert kwargs["keep_segments"] == expected_segments
        # P10-FR-2 (unchanged parts of the historical default run)
        assert kwargs["invert"] is True
        assert kwargs["bg_target"] is None


class TestAdvancedOptionsSection:
    """ADR 0011, D1 / ADR 0012: the advanced options (invert + marker-colour
    palette + hex entry) live in a section that is collapsed by default; the
    15 palette checkboxes (one per whiteboard colour) replace the former four
    Rot/Grün/Blau/Gelb named-colour checkboxes."""

    def test_advanced_section_hidden_by_default(self, tk_root):
        app = gui.SmartboardGUI(tk_root)
        assert app.advanced_frame.winfo_manager() == "", (
            "the advanced section must be collapsed by default"
        )
        assert "▸" in app.advanced_btn.cget("text")

    def test_toggle_shows_and_hides_advanced_section(self, tk_root):
        app = gui.SmartboardGUI(tk_root)
        app._toggle_advanced()
        assert app.advanced_frame.winfo_manager() == "pack"
        assert "▾" in app.advanced_btn.cget("text")
        app._toggle_advanced()
        assert app.advanced_frame.winfo_manager() == ""
        assert "▸" in app.advanced_btn.cget("text")

    def test_palette_has_15_checkboxes_and_swatches(self, tk_root):
        from smartboard_invert.palette import WHITEBOARD_PALETTE
        from tkinter import Checkbutton, Label

        app = gui.SmartboardGUI(tk_root)
        assert len(app._palette_vars) == 15
        assert set(app._palette_vars) == {
            hex_label for hex_label, _rgb, _name in WHITEBOARD_PALETTE
        }
        # ADR 0012, D2/D4: the widget loop built a swatch Label + a
        # Checkbutton per palette colour (not just the backing IntVars).
        def walk(widget):
            for child in widget.winfo_children():
                yield child
                yield from walk(child)

        children = list(walk(app.advanced_frame))
        checkbuttons = [w for w in children if isinstance(w, Checkbutton)]
        # Swatches are the only Labels with empty text AND a solid border
        # (content labels carry text; Tk gives every Label a default #hex bg,
        # so the bg alone is not a discriminator).
        swatches = [
            w
            for w in children
            if isinstance(w, Label)
            and not str(w.cget("text")).strip()
            and str(w.cget("relief")) == "solid"
        ]
        # 15 palette checkboxes + "Invert colours" + "Stiftfarben auch
        # invertieren" (ADR 0014)
        assert len(checkbuttons) == 17, len(checkbuttons)
        # one colour swatch per palette colour
        assert len(swatches) == 15, len(swatches)

    def test_palette_defaults_are_the_red_and_green_markers(self, tk_root):
        from smartboard_invert.palette import DEFAULT_KEEP_HEXES, WHITEBOARD_PALETTE

        app = gui.SmartboardGUI(tk_root)
        # exactly the default-checked colours are on; all others are off
        for hex_label, _rgb, _name in WHITEBOARD_PALETTE:
            expected = 1 if hex_label in DEFAULT_KEEP_HEXES else 0
            assert app._palette_vars[hex_label].get() == expected, hex_label
        # P13-D-1 (ADR 0014): the default keeps the four base marker colours
        assert app._transform_options()["keep_colors"] == KEEPABLE_COLORS

    def test_palette_checked_reaches_process_pdf_as_keep_segments(
        self, tk_root, monkeypatch, tmp_path
    ):
        """ADR 0012, D3 + ADR 0014: toggling palette checkboxes changes the
        keep-segments passed to process_pdf; the named keep_colors stays at
        its ADR-0014 default (KEEPABLE_COLORS) — the palette is independent."""
        from smartboard_invert.palette import WHITEBOARD_PALETTE

        by_hex = {h: rgb for h, rgb, _n in WHITEBOARD_PALETTE}
        calls = []

        def fake_process_pdf(*args, **kwargs):
            calls.append((args, kwargs))
            from smartboard_invert.pdfpipeline import ProcessResult

            return ProcessResult(input_path=args[0], output_path=args[1])

        monkeypatch.setattr(gui, "process_pdf", fake_process_pdf)
        app = gui.SmartboardGUI(tk_root)
        app._toggle_advanced()
        # uncheck the default red (F75858), check blue (1985E8); green
        # (33A34D) stays checked -> keep = {33A34D, 1985E8}
        app._palette_vars["F75858"].set(0)
        app._palette_vars["1985E8"].set(1)
        app.input_path.delete(0, "end")
        app.input_path.insert(0, str(_dummy_pdf(tmp_path)))
        app.output_path.delete(0, "end")
        app.output_path.insert(0, str(tmp_path / "out.pdf"))
        _run_start(app)
        assert calls, "process_pdf was not called"
        kwargs = calls[0][1]
        assert kwargs["keep_colors"] == KEEPABLE_COLORS  # ADR 0014 default
        segs = kwargs["keep_segments"]
        assert (by_hex["33A34D"], by_hex["33A34D"]) in segs
        assert (by_hex["1985E8"], by_hex["1985E8"]) in segs
        assert (by_hex["F75858"], by_hex["F75858"]) not in segs

    def test_palette_and_hex_field_merge_into_keep_segments(
        self, tk_root, monkeypatch, tmp_path
    ):
        """ADR 0012, D3: a checked palette colour and a hex-field colour both
        reach process_pdf as keep-segments (union)."""
        calls = []

        def fake_process_pdf(*args, **kwargs):
            calls.append((args, kwargs))
            from smartboard_invert.pdfpipeline import ProcessResult

            return ProcessResult(input_path=args[0], output_path=args[1])

        monkeypatch.setattr(gui, "process_pdf", fake_process_pdf)
        app = gui.SmartboardGUI(tk_root)
        app._toggle_advanced()
        # defaults: F75858 + 33A34D checked; add one colour to the hex field
        app.keep_hex_entry.insert(0, "1985E8")
        app.input_path.delete(0, "end")
        app.input_path.insert(0, str(_dummy_pdf(tmp_path)))
        app.output_path.delete(0, "end")
        app.output_path.insert(0, str(tmp_path / "out.pdf"))
        _run_start(app)
        assert calls, "process_pdf was not called"
        segs = calls[0][1]["keep_segments"]
        assert ((247, 88, 88), (247, 88, 88)) in segs      # F75858 (palette)
        assert ((51, 163, 77), (51, 163, 77)) in segs      # 33A34D (palette)
        assert ((25, 133, 232), (25, 133, 232)) in segs    # 1985E8 (hex field)
        assert len(segs) == 3

    def test_duplicate_palette_and_hex_colour_is_harmless(
        self, tk_root, monkeypatch, tmp_path
    ):
        """ADR 0012 limitation 4: a colour that is both a checked palette
        entry AND typed in the hex field appears twice in keep_segments —
        harmless (the same mask is OR'd) and the run still succeeds."""
        calls = []

        def fake_process_pdf(*args, **kwargs):
            calls.append((args, kwargs))
            from smartboard_invert.pdfpipeline import ProcessResult

            return ProcessResult(input_path=args[0], output_path=args[1])

        monkeypatch.setattr(gui, "process_pdf", fake_process_pdf)
        app = gui.SmartboardGUI(tk_root)
        app._toggle_advanced()
        # F75858 is default-checked; type it into the hex field too
        app.keep_hex_entry.insert(0, "F75858")
        app.input_path.delete(0, "end")
        app.input_path.insert(0, str(_dummy_pdf(tmp_path)))
        app.output_path.delete(0, "end")
        app.output_path.insert(0, str(tmp_path / "out.pdf"))
        _run_start(app)
        assert calls, "process_pdf was not called"
        segs = calls[0][1]["keep_segments"]
        # the F75858 point-segment appears twice (once per source)
        assert segs.count(((247, 88, 88), (247, 88, 88))) == 2

    def test_all_palette_off_and_hex_empty_means_no_segments(self, tk_root):
        from smartboard_invert.palette import WHITEBOARD_PALETTE

        app = gui.SmartboardGUI(tk_root)
        app._toggle_advanced()
        for hex_label, _rgb, _name in WHITEBOARD_PALETTE:
            app._palette_vars[hex_label].set(0)
        # no checked palette colour + empty hex field -> no keep-segments
        assert app._palette_keep_segments() == ()
        # ADR 0014: with the "Stiftfarben auch invertieren" box unchecked the
        # base marker colours are still kept — the palette controls
        # keep_segments, independently of keep_colors
        assert app._transform_options()["keep_colors"] == KEEPABLE_COLORS


class TestKeepHexEntry:
    """ADR 0004, D1/D4: the "Zusätzliche Hex-Farben" entry – exists, defaults
    to empty, is validated in the main thread *before* the worker starts (on
    error: dialog, controls stay enabled, no worker), and is passed through
    to ``process_pdf(keep_segments=...)``."""

    def test_entry_exists_and_defaults_empty(self, tk_root):
        app = gui.SmartboardGUI(tk_root)
        assert hasattr(app, "keep_hex_entry")
        assert app.keep_hex_entry.get() == ""

    def test_parse_keep_hex_valid(self, tk_root):
        app = gui.SmartboardGUI(tk_root)
        app.keep_hex_entry.insert(0, "FF0000, 00FF00, 000001-0000FF")
        assert app._parse_keep_hex() == (
            ((255, 0, 0), (255, 0, 0)),
            ((0, 255, 0), (0, 255, 0)),
            ((0, 0, 1), (0, 0, 255)),
        )

    def test_parse_keep_hex_empty_is_empty_tuple(self, tk_root):
        app = gui.SmartboardGUI(tk_root)
        assert app._parse_keep_hex() == ()

    def test_parse_keep_hex_invalid_shows_dialog_and_returns_none(
        self, tk_root, monkeypatch
    ):
        app = gui.SmartboardGUI(tk_root)
        app.keep_hex_entry.insert(0, "zzz")
        errors = []
        monkeypatch.setattr(
            gui.messagebox, "showerror", lambda t, m: errors.append((t, m))
        )
        assert app._parse_keep_hex() is None
        assert errors, "an error dialog must be shown"
        assert "keep-hex" in errors[0][1]

    def test_invalid_hex_aborts_before_worker(self, tk_root, monkeypatch):
        """An invalid entry must stop the run before the controls are
        disabled and before any worker thread is started."""
        app = gui.SmartboardGUI(tk_root)
        calls = []
        monkeypatch.setattr(gui, "process_pdf", lambda *a, **k: calls.append(1))
        monkeypatch.setattr(gui.messagebox, "showerror", lambda t, m: None)
        app.keep_hex_entry.insert(0, "zzz")
        app.input_path.delete(0, "end")
        app.input_path.insert(0, "/nonexistent/in.pdf")
        app.output_path.delete(0, "end")
        app.output_path.insert(0, "/nonexistent/out.pdf")
        before = {t for t in threading.enumerate()}
        app.start_processing()
        assert not calls, "process_pdf must not be called on invalid input"
        assert {t for t in threading.enumerate()} == before, (
            "no worker thread may start when the hex entry is invalid"
        )

    def test_keep_hex_reaches_process_pdf(self, tk_root, monkeypatch, tmp_path):
        calls = []

        def fake_process_pdf(*args, **kwargs):
            calls.append((args, kwargs))
            from smartboard_invert.pdfpipeline import ProcessResult

            return ProcessResult(input_path=args[0], output_path=args[1])

        monkeypatch.setattr(gui, "process_pdf", fake_process_pdf)
        app = gui.SmartboardGUI(tk_root)
        # Isolate the hex-field contribution: turn off the (default-checked)
        # palette colours so keep_segments reflects only the hex entry.
        from smartboard_invert.palette import WHITEBOARD_PALETTE

        for hex_label, _rgb, _name in WHITEBOARD_PALETTE:
            app._palette_vars[hex_label].set(0)
        app.input_path.delete(0, "end")
        app.input_path.insert(0, str(_dummy_pdf(tmp_path)))
        app.output_path.delete(0, "end")
        app.output_path.insert(0, str(tmp_path / "out.pdf"))
        app.keep_hex_entry.insert(0, "000001-0000FF")
        _run_start(app)
        assert calls, "process_pdf was not called"
        assert calls[0][1]["keep_segments"] == (((0, 0, 1), (0, 0, 255)),)

    def test_empty_entry_reaches_process_pdf_as_empty_tuple(
        self, tk_root, monkeypatch, tmp_path
    ):
        calls = []

        def fake_process_pdf(*args, **kwargs):
            calls.append((args, kwargs))
            from smartboard_invert.pdfpipeline import ProcessResult

            return ProcessResult(input_path=args[0], output_path=args[1])

        monkeypatch.setattr(gui, "process_pdf", fake_process_pdf)
        app = gui.SmartboardGUI(tk_root)
        # Isolate the hex-field contribution: turn off the (default-checked)
        # palette colours so keep_segments reflects only the (empty) entry.
        from smartboard_invert.palette import WHITEBOARD_PALETTE

        for hex_label, _rgb, _name in WHITEBOARD_PALETTE:
            app._palette_vars[hex_label].set(0)
        app.input_path.delete(0, "end")
        app.input_path.insert(0, str(_dummy_pdf(tmp_path)))
        app.output_path.delete(0, "end")
        app.output_path.insert(0, str(tmp_path / "out.pdf"))
        _run_start(app)
        assert calls, "process_pdf was not called"
        assert calls[0][1]["keep_segments"] == ()


class TestFolderBatch:
    """ADR 0007, D2/D3: folder input is batch-processed with the CLI's
    ``_plan_jobs`` semantics, and the worker's error dialogs are robust
    (no NameError from a late-bound ``except ... as e`` variable — PEP 3110)."""

    def _make_folder(self, tmp_path: Path, names=("a.pdf", "b.pdf")) -> Path:
        ind = tmp_path / "inputs"
        ind.mkdir()
        for n in names:
            (ind / n).write_bytes(b"%PDF-1.4 dummy")
        return ind

    def _fill(self, app, in_text: str, out_text: str = "") -> None:
        app.input_path.delete(0, "end")
        app.input_path.insert(0, in_text)
        app.output_path.delete(0, "end")
        app.output_path.insert(0, out_text)

    def test_folder_batch_processes_each_pdf_into_output_folder(
        self, tk_root, monkeypatch, tmp_path
    ):
        calls = []

        def fake_process_pdf(*args, **kwargs):
            calls.append((args[0], args[1]))
            from smartboard_invert.pdfpipeline import ProcessResult

            return ProcessResult(input_path=args[0], output_path=args[1])

        monkeypatch.setattr(gui, "process_pdf", fake_process_pdf)
        app = gui.SmartboardGUI(tk_root)
        ind = self._make_folder(tmp_path)
        outd = tmp_path / "outputs"
        self._fill(app, str(ind), str(outd))
        _run_start(app)
        assert calls == [
            (ind / "a.pdf", outd / "a.pdf"),
            (ind / "b.pdf", outd / "b.pdf"),
        ]

    def test_folder_without_output_folder_warns_without_worker(
        self, tk_root, monkeypatch, tmp_path
    ):
        shown = []
        monkeypatch.setattr(
            gui.messagebox, "showwarning", lambda t, m: shown.append((t, m))
        )
        calls = []
        monkeypatch.setattr(
            gui, "process_pdf", lambda *a, **k: calls.append(a)
        )
        app = gui.SmartboardGUI(tk_root)
        self._fill(app, str(self._make_folder(tmp_path)))
        _run_start(app)
        assert shown, "a warning dialog must be shown"
        assert not calls, "no worker may start without an output folder"

    def test_worker_error_dialog_is_shown_without_nameerror(
        self, tk_root, monkeypatch, tmp_path
    ):
        """The user's v0.7.1 crash: the error dialog itself raised NameError
        (the lambda ran after the except block unbound `e`)."""
        shown = []
        monkeypatch.setattr(
            gui.messagebox, "showerror", lambda t, m: shown.append((t, m))
        )

        def boom(*a, **k):
            raise gui.SmartboardError("boom-input")

        monkeypatch.setattr(gui, "process_pdf", boom)
        app = gui.SmartboardGUI(tk_root)
        self._fill(app, str(_dummy_pdf(tmp_path)), str(tmp_path / "out.pdf"))
        _run_start(app)
        app._poll_events()  # pump the queued dialog lambda (main thread)
        assert shown, "an error dialog must be shown"
        assert "boom-input" in shown[-1][1]


class TestPrecheck:
    """ADR 0011, D2: a file-level problem of a single-file input
    (password-protected / damaged / empty / missing) is caught in the main
    thread BEFORE the controls are disabled and BEFORE any worker starts
    (fail-fast with a clear dialog)."""

    def test_corrupt_input_shows_clear_dialog_and_aborts(
        self, tk_root, monkeypatch, tmp_path
    ):
        shown = []
        monkeypatch.setattr(
            gui.messagebox, "showerror", lambda t, m: shown.append((t, m))
        )
        calls = []
        monkeypatch.setattr(gui, "process_pdf", lambda *a, **k: calls.append(1))
        app = gui.SmartboardGUI(tk_root)
        bad = tmp_path / "bad.pdf"
        bad.write_bytes(b"this is not a pdf")
        app.input_path.delete(0, "end")
        app.input_path.insert(0, str(bad))
        app.output_path.delete(0, "end")
        app.output_path.insert(0, str(tmp_path / "out.pdf"))
        before = {t for t in threading.enumerate()}
        app.start_processing()
        assert not calls, "process_pdf must not be called on a damaged input"
        assert {t for t in threading.enumerate()} == before, (
            "no worker thread may start when the pre-check fails"
        )
        assert shown, "an error dialog must be shown"
        assert "not a valid pdf" in shown[0][1].lower()
        # the run was aborted BEFORE disabling the controls
        assert str(app.advanced_btn.cget("state")) in ("normal", "")

    def test_encrypted_input_shows_password_dialog_and_aborts(
        self, tk_root, monkeypatch, tmp_path
    ):
        import synth

        shown = []
        monkeypatch.setattr(
            gui.messagebox, "showerror", lambda t, m: shown.append((t, m))
        )
        calls = []
        monkeypatch.setattr(gui, "process_pdf", lambda *a, **k: calls.append(1))
        app = gui.SmartboardGUI(tk_root)
        secret = synth.make_encrypted_pdf(tmp_path / "secret.pdf")
        app.input_path.delete(0, "end")
        app.input_path.insert(0, str(secret))
        app.output_path.delete(0, "end")
        app.output_path.insert(0, str(tmp_path / "out.pdf"))
        app.start_processing()
        assert not calls
        assert shown and "password-protected" in shown[0][1].lower()

    def test_missing_input_shows_not_found_dialog_and_aborts(
        self, tk_root, monkeypatch, tmp_path
    ):
        shown = []
        monkeypatch.setattr(
            gui.messagebox, "showerror", lambda t, m: shown.append((t, m))
        )
        calls = []
        monkeypatch.setattr(gui, "process_pdf", lambda *a, **k: calls.append(1))
        app = gui.SmartboardGUI(tk_root)
        app.input_path.delete(0, "end")
        app.input_path.insert(0, str(tmp_path / "nope.pdf"))
        app.output_path.delete(0, "end")
        app.output_path.insert(0, str(tmp_path / "out.pdf"))
        app.start_processing()
        assert not calls
        assert shown and "not found" in shown[0][1].lower()

    def test_valid_input_passes_precheck_and_starts_worker(
        self, tk_root, monkeypatch, tmp_path
    ):
        """A valid PDF must NOT be stopped by the pre-check (no dialog)."""
        shown = []
        monkeypatch.setattr(
            gui.messagebox, "showerror", lambda t, m: shown.append((t, m))
        )
        calls = []

        def fake_process_pdf(*args, **kwargs):
            calls.append(1)
            return ProcessResult(input_path=args[0], output_path=args[1])

        monkeypatch.setattr(gui, "process_pdf", fake_process_pdf)
        app = gui.SmartboardGUI(tk_root)
        app.input_path.delete(0, "end")
        app.input_path.insert(0, str(_dummy_pdf(tmp_path)))
        app.output_path.delete(0, "end")
        app.output_path.insert(0, str(tmp_path / "out.pdf"))
        _run_start(app)
        assert calls, "process_pdf must be called for a valid input"
        assert not shown, "no error dialog may be shown for a valid input"


class TestWorkerFailureDiagnosis:
    """ADR 0011, D2: in the worker loop (folder input), a failed file gets
    the clear diagnosis message in the failure list."""

    def test_corrupt_file_failure_uses_diagnosis_message(
        self, tk_root, monkeypatch, tmp_path
    ):
        """process_pdf raises a raw pipeline error for a damaged file; the
        'Some files failed' dialog must carry the user-facing diagnosis
        instead."""
        shown = []
        monkeypatch.setattr(
            gui.messagebox, "showerror", lambda t, m: shown.append((t, m))
        )
        ind = tmp_path / "inputs"
        ind.mkdir()
        (ind / "broken.pdf").write_bytes(b"this is not a pdf")
        (ind / "good.pdf").write_bytes(b"%PDF-1.4 dummy")  # never read (stub)

        def fake(src, dst, **kw):
            if Path(src).name == "broken.pdf":
                raise gui.SmartboardError("raw pipeline error")
            return ProcessResult(input_path=src, output_path=dst)

        monkeypatch.setattr(gui, "process_pdf", fake)
        app = gui.SmartboardGUI(tk_root)
        app.input_path.delete(0, "end")
        app.input_path.insert(0, str(ind))
        app.output_path.delete(0, "end")
        app.output_path.insert(0, str(tmp_path / "outputs"))
        _run_start(app)
        app._poll_events()
        assert shown, "the failure dialog must be shown"
        message = shown[-1][1]
        assert "not a valid pdf" in message.lower(), (
            "the clear diagnosis must replace the raw error"
        )
        assert "raw pipeline error" not in message

    def test_undetermined_failure_keeps_generic_message(
        self, tk_root, monkeypatch, tmp_path
    ):
        """If diagnose_pdf finds no file-level problem (valid input), the
        failure line falls back to the generic 'unexpected error (see log)'
        wording for non-SmartboardError exceptions."""
        shown = []
        monkeypatch.setattr(
            gui.messagebox, "showerror", lambda t, m: shown.append((t, m))
        )
        ind = tmp_path / "inputs"
        ind.mkdir()
        from smartboard_invert.processing import fitz  # compat shim

        good = ind / "good.pdf"  # a VALID pdf -> diagnose_pdf finds nothing
        doc = fitz.open()
        doc.new_page()
        doc.save(str(good))
        doc.close()

        def fake(src, dst, **kw):
            raise RuntimeError("boom")

        monkeypatch.setattr(gui, "process_pdf", fake)
        app = gui.SmartboardGUI(tk_root)
        app.input_path.delete(0, "end")
        app.input_path.insert(0, str(ind))
        app.output_path.delete(0, "end")
        app.output_path.insert(0, str(tmp_path / "outputs"))
        _run_start(app)
        app._poll_events()
        assert shown
        assert "unexpected error (see log)" in shown[-1][1]


class TestDoneDialog:
    """ADR 0011, D3 / P10-FR-6: the success dialog is an own Toplevel (a
    plain messagebox cannot carry extra buttons) with the German
    "Speicherordner öffnen" button; when no board was detected on any
    page, the message carries the extra 'unchanged copy' line."""

    def _run_with_pages(self, app, monkeypatch, tmp_path, pages):
        """Run a single-file job with a stubbed process_pdf returning
        *pages*; pump the event queue so the Done Toplevel is created.
        Returns the Done Toplevel."""
        def fake(src, dst, **kw):
            res = ProcessResult(input_path=src, output_path=dst)
            res.pages = pages
            return res

        monkeypatch.setattr(gui, "process_pdf", fake)
        app.input_path.delete(0, "end")
        app.input_path.insert(0, str(_dummy_pdf(tmp_path)))
        app.output_path.delete(0, "end")
        app.output_path.insert(0, str(tmp_path / "out.pdf"))
        _run_start(app)
        app._poll_events()
        return self._done_window(app)

    @staticmethod
    def _done_window(app):
        from tkinter import Toplevel

        for w in app.master.winfo_children():
            if isinstance(w, Toplevel):
                return w
        pytest.fail("no Done Toplevel was created")

    @staticmethod
    def _buttons(widget):
        from tkinter import Button

        found = []
        for child in widget.winfo_children():
            if isinstance(child, Button):
                found.append(child)
            found.extend(TestDoneDialog._buttons(child))
        return found

    @staticmethod
    def _label_text(widget):
        from tkinter import Label

        for child in widget.winfo_children():
            if isinstance(child, Label):
                return child.cget("text")
            # the buttons frame has no label of interest
        pytest.fail("no message Label in the Done dialog")

    def test_done_dialog_has_message_and_buttons(
        self, tk_root, monkeypatch, tmp_path
    ):
        app = gui.SmartboardGUI(tk_root)
        win = self._run_with_pages(
            app,
            monkeypatch,
            tmp_path,
            [PageResult(page_index=0, detected=True, method="image-replace")],
        )
        assert "Saved to" in self._label_text(win)
        texts = [b.cget("text") for b in self._buttons(win)]
        assert "Speicherordner öffnen" in texts
        assert "OK" in texts
        win.destroy()

    def test_reveal_button_opens_file_manager_at_output_file(
        self, tk_root, monkeypatch, tmp_path
    ):
        """Single-file success: the button must open the file manager at
        the output FILE (Windows/macOS mark it, Linux opens the folder)."""
        revealed = []
        monkeypatch.setattr(
            gui, "reveal_output", lambda t: revealed.append(t) or True
        )
        app = gui.SmartboardGUI(tk_root)
        win = self._run_with_pages(
            app,
            monkeypatch,
            tmp_path,
            [PageResult(page_index=0, detected=True, method="image-replace")],
        )
        buttons = {b.cget("text"): b for b in self._buttons(win)}
        buttons["Speicherordner öffnen"].invoke()
        assert revealed, "reveal_output must be called"
        assert Path(revealed[0]).resolve() == (tmp_path / "out.pdf").resolve()
        # the dialog stays open after revealing (user comes back to it)
        assert win.winfo_exists()
        win.destroy()

    def test_batch_reveal_opens_output_folder(self, tk_root, monkeypatch, tmp_path):
        """Batch success: the button must open the output FOLDER."""
        revealed = []
        monkeypatch.setattr(
            gui, "reveal_output", lambda t: revealed.append(t) or True
        )

        def fake(src, dst, **kw):
            return ProcessResult(input_path=src, output_path=dst)

        monkeypatch.setattr(gui, "process_pdf", fake)
        ind = tmp_path / "inputs"
        ind.mkdir()
        (ind / "a.pdf").write_bytes(b"%PDF-1.4 dummy")  # never read (stub)
        (ind / "b.pdf").write_bytes(b"%PDF-1.4 dummy")
        app = gui.SmartboardGUI(tk_root)
        app.input_path.delete(0, "end")
        app.input_path.insert(0, str(ind))
        app.output_path.delete(0, "end")
        app.output_path.insert(0, str(tmp_path / "outputs"))
        _run_start(app)
        app._poll_events()
        win = self._done_window(app)
        assert f"Saved {2} file(s)" in self._label_text(win)
        buttons = {b.cget("text"): b for b in self._buttons(win)}
        buttons["Speicherordner öffnen"].invoke()
        assert revealed, "reveal_output must be called"
        assert Path(revealed[0]).resolve() == (tmp_path / "outputs").resolve()
        win.destroy()

    def test_no_board_line_in_done_message(self, tk_root, monkeypatch, tmp_path):
        app = gui.SmartboardGUI(tk_root)
        win = self._run_with_pages(
            app,
            monkeypatch,
            tmp_path,
            [PageResult(page_index=0, detected=False, method="copy")],
        )
        assert "unchanged copy of the input" in self._label_text(win)
        win.destroy()

    def test_board_found_no_extra_line(self, tk_root, monkeypatch, tmp_path):
        app = gui.SmartboardGUI(tk_root)
        win = self._run_with_pages(
            app,
            monkeypatch,
            tmp_path,
            [PageResult(page_index=0, detected=True, method="image-replace")],
        )
        assert "unchanged copy of the input" not in self._label_text(win)
        win.destroy()


class TestSelectAllButton:
    """ADR 0013, D1 / P12-FR-1: the "Alle auswählen/abwählen" button — one
    button, two states; the label always names the NEXT action.  Scope: the
    15 palette checkboxes only, the hex entry is never touched (P12-D-2)."""

    def _palette_checkbox(self, app, hex_label):
        """The palette Checkbutton for ``hex_label``.

        Matched by its unique displayed text ``"<HEX> <german_name>"`` (from
        ``WHITEBOARD_PALETTE``) — stable across Python versions, unlike
        ``cget("variable")`` whose return type varies by interpreter.
        """
        from tkinter import Checkbutton
        from smartboard_invert.palette import WHITEBOARD_PALETTE

        expected_text = next(
            f"{hexl} {name}"
            for hexl, _rgb, name in WHITEBOARD_PALETTE
            if hexl == hex_label
        )

        def walk(widget):
            for child in widget.winfo_children():
                if isinstance(child, Checkbutton) and str(child.cget("text")) == expected_text:
                    return child
                found = walk(child)
                if found is not None:
                    return found
            return None

        found = walk(app.colour_frame)
        assert found is not None, f"no palette Checkbutton for {hex_label}"
        return found

    def test_button_initial_label_names_next_action(self, tk_root):
        """The button starts as "Alle auswählen": the default (red + green
        checked) is NOT the all-checked state, so the next action is
        selecting everything (ADR 0013, D1 initialization)."""
        app = gui.SmartboardGUI(tk_root)
        assert not app._all_palette_checked()
        assert app.palette_select_all_btn.cget("text") == "Alle auswählen"

    def test_select_all_from_partial_state_checks_everything(self, tk_root):
        """P12-FR-1: not all checked -> a real click (invoke) on the button
        sets all 15 palette checkboxes to 1 and the label switches to
        "Alle abwählen"."""
        app = gui.SmartboardGUI(tk_root)
        # default state = only F75858 (Rot) + 33A34D (Grün) checked
        assert not app._all_palette_checked()
        app.palette_select_all_btn.invoke()
        for hex_label, var in app._palette_vars.items():
            assert var.get() == 1, f"{hex_label} must be checked after select-all"
        assert app.palette_select_all_btn.cget("text") == "Alle abwählen"

    def test_select_all_from_full_state_unchecks_everything(self, tk_root):
        """P12-FR-1: all checked -> a real click (invoke) on the button sets
        all 15 palette checkboxes to 0 and the label switches back to
        "Alle auswählen". Uses invoke() like the select-direction test so the
        button's command wiring is verified symmetrically."""
        app = gui.SmartboardGUI(tk_root)
        for var in app._palette_vars.values():
            var.set(1)
        app.palette_select_all_btn.invoke()
        for hex_label, var in app._palette_vars.items():
            assert var.get() == 0, f"{hex_label} must be unchecked after unselect-all"
        assert app.palette_select_all_btn.cget("text") == "Alle auswählen"

    def test_select_all_does_not_touch_the_hex_entry(self, tk_root):
        """P12-D-2: the select-all button is a checkbox mask only — the hex
        field keeps its content in BOTH directions."""
        app = gui.SmartboardGUI(tk_root)
        app.keep_hex_entry.delete(0, "end")
        app.keep_hex_entry.insert(0, "FF0000")
        app._toggle_select_all_palette()  # default (not all) -> select all
        assert app.keep_hex_entry.get() == "FF0000", (
            "select-all must not clear the hex field (P12-D-2)"
        )
        app._toggle_select_all_palette()  # now all -> unselect all
        assert app.keep_hex_entry.get() == "FF0000", (
            "unselect-all must not clear the hex field (P12-D-2)"
        )

    def test_label_syncs_via_checkbox_command_reaching_all(self, tk_root):
        """P12-FR-1 Label-Sync via the REAL Checkbutton command callback:
        14 of 15 are checked programmatically (var.set() fires no command),
        then the 15th checkbox is clicked (invoke) -> its
        command=self._sync_select_all_label fires -> all 15 checked -> the
        button label switches to "Alle abwählen"."""
        app = gui.SmartboardGUI(tk_root)
        for hex_label, var in app._palette_vars.items():
            if hex_label != "1985E8":
                var.set(1)
        assert app.palette_select_all_btn.cget("text") == "Alle auswählen", (
            "the programmatic var.set() must NOT have synced the label"
        )
        self._palette_checkbox(app, "1985E8").invoke()
        assert app._all_palette_checked()
        assert app.palette_select_all_btn.cget("text") == "Alle abwählen"

    def test_label_syncs_via_checkbox_command_back_to_not_all(self, tk_root):
        """Inverse direction of the callback sync: all 15 on, then one
        checkbox is clicked (invoke) -> 14 checked -> command fires -> the
        label switches back to "Alle auswählen"."""
        app = gui.SmartboardGUI(tk_root)
        app._select_all_palette(select=True)
        assert app.palette_select_all_btn.cget("text") == "Alle abwählen"
        self._palette_checkbox(app, "F75858").invoke()
        assert app._palette_vars["F75858"].get() == 0
        assert not app._all_palette_checked()
        assert app.palette_select_all_btn.cget("text") == "Alle auswählen"


class TestInvertGatedColourSection:
    """ADR 0013, D2/D3 / P12-FR-2, P12-FR-3, P12-D-1: the colour selection
    lives in its own collapsible sub-section (``colour_frame``, child of
    ``advanced_frame``) gated on "Invert colours" — OFF hides the inner
    toggle and force-collapses the section, ON restores the toggle (section
    stays collapsed).  The selection state (checkboxes + hex) survives all
    of it: only map/unmap, never destroy."""

    def _invert_checkbox(self, app):
        """The "Invert colours" Checkbutton (a direct child of
        advanced_frame)."""
        from tkinter import Checkbutton

        for child in app.advanced_frame.winfo_children():
            if isinstance(child, Checkbutton) and str(child.cget("text")) == "Invert colours":
                return child
        pytest.fail('no "Invert colours" Checkbutton found in advanced_frame')

    def test_start_state_toggle_visible_section_collapsed(self, tk_root):
        """P12-FR-3 start state: invert default ON -> the inner toggle is
        gridded (visible, row 1 below the checkbox) while the section
        itself is collapsed (colour_frame not gridded)."""
        app = gui.SmartboardGUI(tk_root)
        assert app.invert_var.get() == 1
        assert app.colour_toggle_btn.winfo_manager() == "grid"
        assert app.colour_frame.winfo_manager() == ""

    def test_invert_off_hides_toggle_and_force_collapses_open_section(self, tk_root):
        """P12-FR-3 / P12-D-1: invert OFF -> the inner toggle is hidden
        (not just disabled) AND an OPEN section is force-collapsed."""
        app = gui.SmartboardGUI(tk_root)
        app._toggle_colour_section()  # open the section first
        assert app.colour_frame.winfo_manager() == "grid"
        app.invert_var.set(0)
        app._on_invert_changed()
        assert app.colour_toggle_btn.winfo_manager() == "", (
            "the inner toggle must be hidden while invert is off (P12-D-1)"
        )
        assert app.colour_frame.winfo_manager() == "", (
            "an open section must be force-collapsed while invert is off"
        )

    def test_invert_on_restores_toggle_without_reopening_section(self, tk_root):
        """P12-FR-3 / ADR limitation 3: invert OFF->ON makes the toggle
        visible again, but the section is NOT auto-expanded (the previous
        open state is deliberately not restored)."""
        app = gui.SmartboardGUI(tk_root)
        app._toggle_colour_section()  # open
        assert app.colour_frame.winfo_manager() == "grid"
        app.invert_var.set(0)
        app._on_invert_changed()      # hide + force-collapse
        app.invert_var.set(1)
        app._on_invert_changed()      # restore visibility
        assert app.colour_toggle_btn.winfo_manager() == "grid"
        assert app.colour_frame.winfo_manager() == "", (
            "the section must stay collapsed after an off->on cycle"
        )
        assert str(app.colour_toggle_btn.cget("text")) == "▸ Markerfarben & Hex-Farben", (
            "the toggle prefix must read '▸' (closed) even though the section "
            "was OPEN before invert switched off — ADR 0013, D3 prefix reset"
        )

    def test_invert_checkbox_command_triggers_gating(self, tk_root):
        """P12-FR-3: the "Invert colours" Checkbutton carries
        command=_on_invert_changed — clicking the REAL widget (invoke) both
        flips the variable and gates the colour selection; clicking it
        again restores the toggle."""
        app = gui.SmartboardGUI(tk_root)
        self._invert_checkbox(app).invoke()
        assert app.invert_var.get() == 0
        assert app.colour_toggle_btn.winfo_manager() == ""
        assert app.colour_frame.winfo_manager() == ""
        self._invert_checkbox(app).invoke()
        assert app.invert_var.get() == 1
        assert app.colour_toggle_btn.winfo_manager() == "grid"
        assert app.colour_frame.winfo_manager() == ""

    def test_section_toggle_is_noop_while_invert_off(self, tk_root):
        """Edge: with invert OFF the section is irrelevant, so
        _toggle_colour_section() is a no-op (the hidden button cannot be
        clicked anyway) — the section stays collapsed."""
        app = gui.SmartboardGUI(tk_root)
        app.invert_var.set(0)
        app._on_invert_changed()
        app._toggle_colour_section()
        assert app.colour_frame.winfo_manager() == ""
        assert "▸" in str(app.colour_toggle_btn.cget("text"))

    def test_palette_and_hex_state_survive_invert_cycle(self, tk_root):
        """P12-D-1 / ADR D3: the selection (checkbox states + hex text) is
        only mapped/unmapped, never destroyed — it survives
        invert OFF -> ON unchanged."""
        app = gui.SmartboardGUI(tk_root)
        app._palette_vars["F75858"].set(0)   # uncheck the default red
        app._palette_vars["1985E8"].set(1)   # check blue
        app.keep_hex_entry.delete(0, "end")
        app.keep_hex_entry.insert(0, "000001-0000FF")
        app.invert_var.set(0)
        app._on_invert_changed()
        app.invert_var.set(1)
        app._on_invert_changed()
        assert app._palette_vars["F75858"].get() == 0, "red must stay unchecked"
        assert app._palette_vars["1985E8"].get() == 1, "blue must stay checked"
        assert app._palette_vars["33A34D"].get() == 1, (
            "the untouched default green stays checked"
        )
        assert app.keep_hex_entry.get() == "000001-0000FF", "the hex text must survive"

    def test_section_expand_collapse_preserves_state_and_switches_manager(self, tk_root):
        """P12-FR-2: the inner toggle maps/unmaps colour_frame
        (winfo_manager "grid" <-> "") and switches the "▸"/"▾" prefix; the
        selection state survives the cycle."""
        app = gui.SmartboardGUI(tk_root)
        app._palette_vars["F75858"].set(0)
        app._palette_vars["FF449C"].set(1)
        app.keep_hex_entry.insert(0, "123456")
        assert "▸" in str(app.colour_toggle_btn.cget("text"))
        app._toggle_colour_section()  # expand
        assert app.colour_frame.winfo_manager() == "grid"
        assert "▾" in str(app.colour_toggle_btn.cget("text"))
        app._toggle_colour_section()  # collapse
        assert app.colour_frame.winfo_manager() == ""
        assert "▸" in str(app.colour_toggle_btn.cget("text"))
        assert app._palette_vars["F75858"].get() == 0
        assert app._palette_vars["FF449C"].get() == 1
        assert app.keep_hex_entry.get() == "123456"

    def test_colour_widgets_live_in_colour_frame_not_advanced_frame(self, tk_root):
        """P12-FR-2 / ADR D4 structure: the 15 palette checkboxes, the hex
        entry and the select-all button are (recursive) descendants of
        colour_frame — NOT direct children of advanced_frame, whose direct
        children are exactly the Invert checkbox, colour_frame itself and
        the inner toggle button."""
        from tkinter import Checkbutton

        app = gui.SmartboardGUI(tk_root)

        def walk(widget):
            for child in widget.winfo_children():
                yield child
                yield from walk(child)

        descendants = list(walk(app.colour_frame))
        ids = {id(w) for w in descendants}
        assert id(app.keep_hex_entry) in ids, "the hex entry must live in colour_frame"
        assert id(app.palette_select_all_btn) in ids, (
            "the select-all button must live in colour_frame"
        )
        # all 15 palette checkboxes (matched via their bound IntVar's Tcl name)
        palette_checkbuttons = [
            w
            for w in descendants
            if isinstance(w, Checkbutton)
            and any(
                str(w.cget("variable")) == var._name
                for var in app._palette_vars.values()
            )
        ]
        assert len(palette_checkbuttons) == 15, (
            f"expected 15 palette checkboxes inside colour_frame, "
            f"found {len(palette_checkbuttons)}"
        )
        # ... and none of them is a DIRECT child of advanced_frame
        direct_children = app.advanced_frame.winfo_children()
        direct_ids = {id(c) for c in direct_children}
        assert id(app.keep_hex_entry) not in direct_ids
        assert id(app.palette_select_all_btn) not in direct_ids
        for w in palette_checkbuttons:
            assert id(w) not in direct_ids, (
                "palette checkboxes must not be direct children of advanced_frame"
            )
        assert id(app.colour_frame) in direct_ids
        assert id(app.colour_toggle_btn) in direct_ids
        assert len(direct_children) == 4, (
            "advanced_frame must contain exactly: Invert checkbox, "
            "Stiftfarben-auch-invertieren checkbox (ADR 0014), colour_frame, "
            "inner toggle button"
        )

    def test_controls_state_walk_disables_new_buttons_even_when_section_unmapped(
        self, tk_root
    ):
        """ADR 0013 (Konsequenzen): the recursive ``_set_controls_state()``
        walk covers the NEW controls (select-all button + inner toggle) even
        while ``colour_frame`` is unmapped (collapsed) — a widget removed from
        its geometry manager stays in ``winfo_children()``.  Pins the ADR claim
        that the existing disable/re-enable walk needs no change for Phase 12."""
        app = gui.SmartboardGUI(tk_root)
        assert app.colour_frame.winfo_manager() == ""  # collapsed at start
        app._set_controls_state("disabled")
        assert str(app.palette_select_all_btn.cget("state")) == "disabled"
        assert str(app.colour_toggle_btn.cget("state")) == "disabled"
        app._reset_ui()
        assert str(app.palette_select_all_btn.cget("state")) == "normal"
        assert str(app.colour_toggle_btn.cget("state")) == "normal"


class TestStiftfarbenInvertCheckbox:
    """ADR 0014 / P13-FR-1, P13-FR-2: the "Stiftfarben auch invertieren"
    checkbox controls whether the four base marker colours (``KEEPABLE_COLORS``,
    channel-dominance heuristic) are kept or inverted.  Default (unchecked) =
    kept — the sensible whiteboard default (P13-D-1 behaviour change).  It
    drives ``keep_colors`` only; the palette ``keep_segments`` is independent."""

    def _stiftfarben_checkbox(self, app):
        """The "Stiftfarben auch invertieren" Checkbutton (a direct child of
        advanced_frame)."""
        from tkinter import Checkbutton

        for child in app.advanced_frame.winfo_children():
            if (
                isinstance(child, Checkbutton)
                and str(child.cget("text")) == "Stiftfarben auch invertieren"
            ):
                return child
        pytest.fail('no "Stiftfarben auch invertieren" Checkbutton found')

    def test_checkbox_exists_and_default_unchecked(self, tk_root):
        """P13-FR-1: the checkbox exists in advanced_frame and defaults to
        unchecked (0) = the base colours are kept (not inverted)."""
        app = gui.SmartboardGUI(tk_root)
        assert self._stiftfarben_checkbox(app) is not None
        assert app.invert_marker_colours_var.get() == 0

    def test_default_unchecked_keeps_all_base_colours(self, tk_root):
        """P13-FR-2 / P13-D-1: unchecked (default) -> keep_colors =
        KEEPABLE_COLORS (all four base colours kept, not inverted)."""
        from smartboard_invert.processing import KEEPABLE_COLORS

        app = gui.SmartboardGUI(tk_root)
        assert app.invert_marker_colours_var.get() == 0
        assert app._transform_options()["keep_colors"] == KEEPABLE_COLORS

    def test_checked_inverts_base_colours(self, tk_root):
        """P13-FR-2: checking the box -> keep_colors = frozenset() (the base
        colours leave the keep set and are therefore inverted)."""
        app = gui.SmartboardGUI(tk_root)
        app.invert_marker_colours_var.set(1)
        assert app._transform_options()["keep_colors"] == frozenset()

    def test_real_click_via_widget_toggles_keep_colors(self, tk_root):
        """P13-FR-2 via the REAL Checkbutton (invoke): clicking flips the var
        and therefore the keep_colors the GUI hands to the pipeline, both
        ways."""
        from smartboard_invert.processing import KEEPABLE_COLORS

        app = gui.SmartboardGUI(tk_root)
        cb = self._stiftfarben_checkbox(app)
        assert app._transform_options()["keep_colors"] == KEEPABLE_COLORS
        cb.invoke()  # check -> invert base colours
        assert app.invert_marker_colours_var.get() == 1
        assert app._transform_options()["keep_colors"] == frozenset()
        cb.invoke()  # uncheck -> keep base colours again
        assert app.invert_marker_colours_var.get() == 0
        assert app._transform_options()["keep_colors"] == KEEPABLE_COLORS

    def test_keep_segments_independent_of_checkbox(self, tk_root):
        """ADR 0014, D2: the checkbox drives keep_colors only; the palette
        keep_segments (the concrete colours) are unaffected by it."""
        app = gui.SmartboardGUI(tk_root)
        app._palette_vars["1985E8"].set(1)  # check blue
        segs_default = app._palette_keep_segments()  # unchecked (default)
        app.invert_marker_colours_var.set(1)         # now checked
        segs_checked = app._palette_keep_segments()
        assert segs_default == segs_checked, (
            "keep_segments (palette) must not depend on the Stiftfarben "
            "checkbox (ADR 0014, D2)"
        )

    def test_checked_run_reaches_process_pdf(self, tk_root, monkeypatch, tmp_path):
        """P13-FR-2 e2e: checking "Stiftfarben auch invertieren" makes the
        RUN (not just ``_transform_options``) hand ``keep_colors=frozenset()``
        to ``process_pdf`` — the base colours leave the keep set and are
        inverted.  The palette ``keep_segments`` is unaffected."""
        from smartboard_invert.palette import DEFAULT_KEEP_HEXES, WHITEBOARD_PALETTE

        calls = []

        def fake_process_pdf(*args, **kwargs):
            calls.append((args, kwargs))
            from smartboard_invert.pdfpipeline import ProcessResult

            return ProcessResult(input_path=args[0], output_path=args[1])

        monkeypatch.setattr(gui, "process_pdf", fake_process_pdf)
        app = gui.SmartboardGUI(tk_root)
        app.invert_marker_colours_var.set(1)  # check "Stiftfarben auch invertieren"
        app.input_path.delete(0, "end")
        app.input_path.insert(0, str(_dummy_pdf(tmp_path)))
        app.output_path.delete(0, "end")
        app.output_path.insert(0, str(tmp_path / "out.pdf"))
        _run_start(app)
        assert calls, "process_pdf was not called"
        kwargs = calls[0][1]
        assert kwargs["keep_colors"] == frozenset()
        # the default-checked palette colours still reach process_pdf as
        # keep-segments (independent of the checkbox)
        expected_segments = tuple(
            ((r, g, b), (r, g, b))
            for _hex, (r, g, b), _n in WHITEBOARD_PALETTE
            if _hex in DEFAULT_KEEP_HEXES
        )
        assert kwargs["keep_segments"] == expected_segments
