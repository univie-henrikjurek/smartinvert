#!/usr/bin/env python3
"""Build per-OS "app" archives (runtime files only) for GitHub Releases.

Distribution option B: a non-technical user on a given OS should download a
small archive that contains ONLY what that OS needs to run the tool — not the
development scaffolding (tests/, docs/, ADRs, spec.md, the other OS's launcher,
CI workflows, .gitignore).

Each archive contains, per OS:

* the launcher **for that OS**   (``start.bat`` / ``start.sh``)
* the tool package               (``smartboard_invert/``, without ``__pycache__``)
* ``pyproject.toml`` + ``LICENSE`` (so the launcher's ``pip install .`` works)
* ``README.md``                  (user doc; also referenced by pyproject metadata)
* ``inputs/test.pdf``            (a sample to try immediately)
* ``START-HERE.txt``             (a short, self-contained getting-started note)

The version is read from the package (single source of truth), so the archive
names track the code: a ``0.11.0-dev`` checkout yields
``smartinvert-0.11.0-dev-windows.zip``; a released ``0.11.0`` checkout yields
``smartinvert-0.11.0-windows.zip`` (no manual rename needed).

Usage (anywhere; paths are resolved relative to this file):

    python scripts/make_release_assets.py

Writes ``smartinvert-<version>-<os>.zip`` into ``./release-assets/`` (which is
gitignored).  The zips are meant to be attached to a GitHub Release, e.g.::

    gh release upload v0.11.0 release-assets/smartinvert-0.11.0-*.zip
"""
from __future__ import annotations

import re
import shutil
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PACKAGE = "smartboard_invert"
OUT_DIR = REPO_ROOT / "release-assets"

#: Runtime files shared by both OS archives (relative to the repo root).
COMMON_FILES = ("pyproject.toml", "LICENSE", "README.md", "inputs/test.pdf")

#: The launcher specific to each OS.
LAUNCHER = {
    "windows": "start.bat",
    "macos-linux": "start.sh",
}

START_HERE = {
    "windows": (
        "Smartboard PDF Inverter — Windows\n"
        "\n"
        "Start the GUI (double-click, or run in a terminal):\n"
        "\n"
        "    start.bat\n"
        "\n"
        "The first run downloads Python + the dependencies (about 80 MB,\n"
        "one-time).  No separate Python installation is needed.\n"
        "\n"
        "Try it on the included sample:  inputs\\test.pdf\n"
    ),
    "macos-linux": (
        "Smartboard PDF Inverter — macOS / Linux\n"
        "\n"
        "Start the GUI in a terminal (from this folder):\n"
        "\n"
        "    ./start.sh\n"
        "\n"
        "The first run downloads Python + the dependencies (about 80 MB,\n"
        "one-time).  No separate Python installation is needed.\n"
        "\n"
        "Try it on the included sample:  inputs/test.pdf\n"
    ),
}


def read_version() -> str:
    """The version string from the package (single source of truth)."""
    init = (REPO_ROOT / PACKAGE / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'__version__\s*=\s*"([^"]+)"', init)
    if not match:
        raise SystemExit(
            "could not find __version__ in smartboard_invert/__init__.py"
        )
    return match.group(1)


def stage_runtime(os_name: str, stage_dir: Path) -> None:
    """Copy exactly the runtime files for *os_name* into *stage_dir*."""
    # 1. the launcher for this OS
    shutil.copy2(REPO_ROOT / LAUNCHER[os_name], stage_dir / LAUNCHER[os_name])

    # 2. the tool package (pure .py; never ship __pycache__ / stray files)
    pkg_src = REPO_ROOT / PACKAGE
    pkg_dst = stage_dir / PACKAGE
    pkg_dst.mkdir()
    for src in sorted(pkg_src.iterdir()):
        if src.is_file() and src.suffix == ".py":
            shutil.copy2(src, pkg_dst / src.name)

    # 3. shared runtime files (parents created as needed, e.g. inputs/)
    for rel in COMMON_FILES:
        src = REPO_ROOT / rel
        dst = stage_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)

    # 4. short getting-started note (not the full README)
    (stage_dir / "START-HERE.txt").write_text(START_HERE[os_name], encoding="utf-8")


def build(os_name: str, version: str) -> Path:
    """Stage + zip the *os_name* runtime archive; return the zip path."""
    stage_root = OUT_DIR / f"_stage-{os_name}"
    stage_dir = stage_root / f"smartinvert-{os_name}"
    if stage_root.exists():
        shutil.rmtree(stage_root)
    stage_dir.mkdir(parents=True)

    try:
        stage_runtime(os_name, stage_dir)
        OUT_DIR.mkdir(exist_ok=True)
        zip_path = OUT_DIR / f"smartinvert-{version}-{os_name}.zip"
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            # arcname keeps the top-level folder so unzipping lands in one dir
            for path in sorted(stage_dir.rglob("*")):
                if path.is_file():
                    zf.write(path, path.relative_to(stage_root).as_posix())
    finally:
        shutil.rmtree(stage_root, ignore_errors=True)
    return zip_path


def main() -> None:
    version = read_version()
    print(f"building per-OS app archives for version {version}\n")
    for os_name in LAUNCHER:
        zip_path = build(os_name, version)
        size_kb = zip_path.stat().st_size // 1024
        print(f"  {zip_path.relative_to(REPO_ROOT)}  ({size_kb} KB)")


if __name__ == "__main__":
    main()
