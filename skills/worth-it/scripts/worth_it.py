#!/usr/bin/env python3
"""Worth It: turn a video or podcast into what it changes for you.

Standard library only. yt-dlp is used for YouTube and other video sites;
uv is used only when audio has to be transcribed on this machine.
"""
import sys
from pathlib import Path

if sys.version_info < (3, 9):
    sys.exit("Worth It needs Python 3.9 or newer.")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from worth_it_lib.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
