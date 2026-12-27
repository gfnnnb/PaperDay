"""Paths for the self-contained editions. Never search the current directory."""
import os
from pathlib import Path
import sys

FROZEN = bool(getattr(sys, 'frozen', False))
if FROZEN and sys.platform == 'darwin':
    RESOURCES = Path(sys.executable).resolve().parent.parent / 'Resources'
elif FROZEN:
    RESOURCES = Path(sys.executable).resolve().parent
else:
    RESOURCES = Path(__file__).resolve().parent

TOOLS = RESOURCES / 'tools'
BUNDLED = FROZEN and (TOOLS / 'runtime.json').is_file()

PORTABLE_PDF = BUNDLED or (not FROZEN and os.environ.get('PAPERDAY_PORTABLE_PDF') == '1')
