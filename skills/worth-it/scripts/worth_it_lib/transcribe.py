"""Speech to text on this machine. Nothing is uploaded."""
import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path

from .util import Fail

WORKER = Path(__file__).with_name("transcribe_worker.py")


def engine():
    """mlx on Apple silicon with ffmpeg, faster-whisper everywhere else."""
    if sys.platform == "darwin" and platform.machine() == "arm64" and shutil.which("ffmpeg"):
        return "mlx-whisper", "turbo"
    return "faster-whisper", "small"


def transcribe(audio, model=None, lang=None):
    if not shutil.which("uv"):
        raise Fail("Transcribing audio on this machine needs uv.",
                   "Install it from https://docs.astral.sh/uv/ and retry, or paste the transcript.", 4)
    package, default = engine()
    out = Path(audio).with_suffix(".segments.json")
    cmd = ["uv", "run", "--quiet", "--no-project", "--python", "3.12", "--with", package,
           "python", str(WORKER), package, model or default, str(audio), str(out), lang or ""]
    print(f"Transcribing with {package} ({model or default}). Long episodes take a while.",
          file=sys.stderr)
    p = subprocess.run(cmd, stdout=sys.stderr)
    if p.returncode or not out.exists():
        raise Fail("Transcription failed.", "See the messages above, or try --model small.")
    result = json.loads(out.read_text(encoding="utf-8"))
    return result["segments"], result.get("language"), f"{package} {model or default}"
