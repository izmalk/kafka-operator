"""Locations used by all scripts in this folder (relative to the repository copy).

TUTORIAL_DOCS can point the command checks at another copy of docs/tutorial, for
example `TUTORIAL_DOCS=../../docs/tutorial` to check the current branch's pages.
"""

import os
from pathlib import Path

DEV = Path(__file__).resolve().parent
ROOT = DEV.parent  # tutorial-screencasts/
RAW1 = ROOT / "raw/1"  # 23-24 Nov 2026 recordings (tut-N.cast)
RAW2 = ROOT / "raw/2"  # 4 Dec 2026 (111-667.cast) and 24 Dec 2026 (777, 888) recordings
DEMO = ROOT / "demo"  # final demo casts
BUILT = DEV / "built"  # builder outputs, before retime.py
DOCS = Path(os.environ.get("TUTORIAL_DOCS", DEV / "docs-snapshot")).resolve()
