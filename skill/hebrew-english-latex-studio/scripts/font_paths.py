#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Original project code; scope and terms: ../LICENSING.md.
"""Resolve an external, hash-pinned font installation without network access."""
from __future__ import annotations
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
MANIFEST_DIR = ROOT / 'assets' / 'fonts'


def default_install_dir() -> Path:
    # XDG paths must be absolute. An empty or relative value is unset by the
    # specification; treating it as Path('') would silently select the cwd.
    data = os.environ.get('XDG_DATA_HOME')
    base = Path(data) if data and Path(data).is_absolute() else Path.home() / '.local/share'
    return base / 'fonts' / 'hebrew-lualatex-pdf'


def install_destination(destination: Path | None) -> Path:
    """Prefer the caller's destination, then the font override, then the user default."""
    if destination is None:
        destination = Path(os.environ.get('HEBREW_LATEX_FONT_DIR') or default_install_dir())
    return destination.expanduser().absolute()


def font_dir() -> Path:
    """Explicit override wins, including an invalid override (fail closed later)."""
    override = os.environ.get('HEBREW_LATEX_FONT_DIR')
    if override:
        return Path(override).expanduser().resolve()
    for candidate in (default_install_dir(), MANIFEST_DIR):
        if (candidate / 'FrankRuhlLibre-Regular.ttf').is_file():
            return candidate.resolve()
    return default_install_dir().resolve()


if __name__ == '__main__':
    print(font_dir())
