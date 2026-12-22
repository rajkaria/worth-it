#!/usr/bin/env python3
"""Build dist/worth-it.zip, the upload for web apps that accept skills."""
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
out = root / "dist" / "worth-it.zip"
out.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted((root / "skills/worth-it").rglob("*")):
        if f.is_file() and "__pycache__" not in f.parts and f.name != ".DS_Store":
            z.write(f, f.relative_to(root / "skills").as_posix())
print(f"{out} ({out.stat().st_size // 1024} KB)")
