"""What has been read before: past learnings, and what the person said about them."""
import math
from collections import Counter
from datetime import datetime, timezone

from .util import Fail, home, read_json, words, write_text

STOP = set("a an and are as at be but by can do for from has have how i in into is it its more not of "
           "on or our so than that the their them then there they this to was we what when which who "
           "why will with you your".split())


def terms(text):
    return [w for w in words(text) if w not in STOP and len(w) > 1]


def briefs():
    """Every saved brief as (meta, brief), newest first."""
    out = []
    for f in (home() / "library").glob("*/brief.json"):
        brief, meta = read_json(f), read_json(f.parent / "meta.json")
        if brief and meta:
            out.append((meta, brief))
    return sorted(out, key=lambda x: x[1].get("saved", ""), reverse=True)


def recall(query, limit=8, exclude=None):
    """Past learnings closest to the query, by rarity-weighted shared words."""
    rows = []
    for meta, brief in briefs():
        if meta["id"] == exclude:
            continue
        for n, l in enumerate(brief.get("learnings", []), 1):
            text = f"{l['title']} {l['detail']}"
            rows.append((set(terms(text + " " + " ".join(brief.get("tags", [])))), meta, brief, n, l))
    if not rows:
        return []
    df = Counter(t for r in rows for t in r[0])
    want = set(terms(query))
    scored = []
    for have, meta, brief, n, l in rows:
        score = sum(math.log(1 + len(rows) / df[t]) for t in want & have)
        if score:
            scored.append((score / math.sqrt(len(have) or 1), meta, brief, n, l))
    scored.sort(key=lambda r: r[0], reverse=True)
    return scored[:limit]


def add_feedback(sid, number, kind, note):
    brief = read_json(home() / "library" / sid / "brief.json")
    if not brief:
        raise Fail(f"There is no saved brief for \"{sid}\".")
    if not 1 <= number <= len(brief["learnings"]):
        raise Fail(f"That brief has {len(brief['learnings'])} learnings; {number} is not one of them.")
    title = brief["learnings"][number - 1]["title"]
    day = datetime.now(timezone.utc).date().isoformat()
    p = home() / "feedback.md"
    old = p.read_text(encoding="utf-8") if p.is_file() else ""
    note = " ".join((note or "").split())
    write_text(p, old + f"- {day} {kind}: \"{title}\"" + (f" ({note})" if note else "") + "\n")
    return title


def feedback(limit=25):
    p = home() / "feedback.md"
    return p.read_text(encoding="utf-8").splitlines()[-limit:] if p.is_file() else []
