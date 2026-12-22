"""The short file that says who the brief is for."""
import re
from pathlib import Path

from .util import Fail, home, read_text, squeeze, write_text

TEMPLATE = """# About me
(who you are and what you do, in a line or two)

## Working on now
- (a project, and where it stands)
- (a decision you have to make soon)

## Already know
- (topics you don't need explained)

## Current beliefs
- (something you're acting on that a good argument could change)

## Not interested in
- (topics to leave out)
"""


def path(override=None):
    if override:
        p = Path(override).expanduser()
        if not p.is_file():
            raise Fail(f"There is no profile at {p}.")
        return p
    here = Path.cwd() / ".worth-it.md"
    return here if here.is_file() else home() / "profile.md"


def read(override=None):
    p = path(override)
    return read_text(p) if p.is_file() else None


def save(text):
    if len(squeeze(text)) < 30:
        raise Fail("That profile is nearly empty.")
    if len(text) > 8000:
        raise Fail("Keep the profile under 8,000 characters, so it stays about what matters now.")
    p = home() / "profile.md"
    if p.is_file():
        write_text(p.with_suffix(".previous.md"), p.read_text(encoding="utf-8"))
    write_text(p, text.strip() + "\n")
    return p


def lines(text):
    """The profile's content lines, without headings, bullets or placeholders."""
    out = []
    for l in text.splitlines():
        l = re.sub(r"^\s*(?:[-*+]|\d+\.)\s+", "", l).strip()
        if l and not l.startswith("#") and not re.fullmatch(r"\(.*\)", l):
            out.append(l)
    return out


def sources():
    """Context files other assistants already keep, offered as raw material."""
    h, cwd = Path.home(), Path.cwd()
    slug = re.sub(r"[^A-Za-z0-9]", "-", str(cwd))
    spots = [cwd / "CLAUDE.md", cwd / "AGENTS.md", cwd / "GEMINI.md",
             h / ".claude/CLAUDE.md", h / f".claude/projects/{slug}/memory/MEMORY.md",
             h / ".codex/AGENTS.md", h / ".gemini/GEMINI.md"]
    seen, out = set(), []
    for p in spots:
        if p.is_file() and p.resolve() not in seen:
            seen.add(p.resolve())
            out.append((p, p.stat().st_size))
    return out
