"""Check a brief against the transcript and the profile before it is saved.

The assistant writes the judgement. This file makes sure the parts that can
be checked are true: every quote was really said, at that time, and every
learning points at a real line of the person's profile.
"""
import bisect
import re
from datetime import datetime, timezone

from . import profile as profiles
from .util import fmt_time, home, parse_time, squeeze, words

VERDICTS = ("watch", "skim", "skip")
STATUS = ("new", "reinforces", "contradicts")
BASIS = ("data", "experience", "opinion", "promotion")
MAX_LEARNINGS = {"watch": 7, "skim": 5, "skip": 2}


FILLER = {"um", "umm", "uh", "uhh", "uhm", "er", "erm", "ah", "hmm", "mm", "like"}
FILLER_PAIRS = {("you", "know"), ("i", "mean")}
# Scripts written without spaces, where a quote may start or end inside a "word".
UNSPACED = re.compile("[\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff]")


class _Stream:
    """The transcript's letters in one string, knowing where words and segments start."""

    def __init__(self, tokens):
        self.starts, self.owners, buf, n = [], [], [], 0
        for token, owner in tokens:
            self.starts.append(n)
            self.owners.append(owner)
            buf.append(token)
            n += len(token)
        self.text = "".join(buf)
        self.edges = set(self.starts) | {n}

    def hits(self, q):
        """Segments where q starts. It has to begin and end where words do."""
        out, i = [], self.text.find(q)
        while i >= 0 and q:
            end = i + len(q)
            if (i in self.edges or UNSPACED.match(q[0])) and (end in self.edges or UNSPACED.match(q[-1])):
                out.append(self.owners[bisect.bisect_right(self.starts, i) - 1])
            i = self.text.find(q, i + 1)
        return out


def _without_filler(tokens):
    """Drop um, uh, "you know" and stuttered repeats, and nothing that carries meaning."""
    out, i = [], 0
    while i < len(tokens):
        t = tokens[i][0]
        if i + 1 < len(tokens) and (t, tokens[i + 1][0]) in FILLER_PAIRS:
            i += 2
            continue
        if t not in FILLER and not (out and out[-1][0] == t):
            out.append(tokens[i])
        i += 1
    return out


class Transcript:
    """Finds a quote, ignoring case, spacing, punctuation and filler words.

    Every other word has to match. "You should not hire" and "you should
    hire" are one word apart, so there is no "close enough".
    """

    def __init__(self, segments):
        self.segments = segments
        tokens = [(w, i) for i, s in enumerate(segments) for w in words(s["text"])]
        self.exact, self.plain = _Stream(tokens), _Stream(_without_filler(tokens))

    def find(self, quote, near=None):
        """(found, seconds). Picks the occurrence closest to `near`."""
        tokens = [(w, 0) for w in words(quote)]
        hits = (self.exact.hits("".join(t for t, _ in tokens)) or
                self.plain.hits("".join(t for t, _ in _without_filler(tokens))))
        if not hits:
            return False, None
        times = [self.segments[h]["t"] for h in hits]
        if near is None or times[0] is None:
            return True, times[0]
        return True, min(times, key=lambda t: abs(t - near))


def _text(errors, where, obj, key, low, high):
    v = obj.get(key)
    if not isinstance(v, str) or not v.strip():
        errors.append(f"{where}: '{key}' is missing.")
        return ""
    v = obj[key] = " ".join(v.split())
    n = len(v.split())
    if n > high:
        errors.append(f"{where}: '{key}' is {n} words; keep it to {high}.")
    elif n < low:
        errors.append(f"{where}: '{key}' is too short to be useful.")
    return v


def _rows(errors, brief, key, most):
    rows = brief.setdefault(key, [])
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        errors.append(f"'{key}' must be a list of objects.")
        brief[key] = []
    elif len(rows) > most:
        errors.append(f"'{key}' has {len(rows)} entries; keep the best {most}.")
    return brief[key]


def _time(errors, where, value, meta):
    try:
        t = parse_time(value)
    except (ValueError, AttributeError):
        errors.append(f"{where}: \"{value}\" is not a time like 12:40.")
        return None
    if meta.get("duration") and t > meta["duration"] + 5:
        errors.append(f"{where}: {fmt_time(t)} is after the end ({fmt_time(meta['duration'])}).")
        return None
    return t


def _quote(errors, notes, where, obj, meta, script):
    """The quote must be in the transcript; its real time replaces a wrong one."""
    timed = meta.get("timed")
    quote = _text(errors, where, obj, "quote", 1, 45)
    at = _time(errors, where, obj["at"], meta) if timed and obj.get("at") is not None else None
    if not quote:
        return
    if len(squeeze(quote)) < 12:
        errors.append(f"{where}: the quote is too short to check.")
        return
    found, t = script.find(quote, at)
    if not found:
        errors.append(f"{where}: this quote is not in the transcript: \"{quote}\". "
                      "Copy the words exactly as they appear.")
        return
    if t is not None and at is not None and abs(t - at) > 45:
        notes.append(f"{where}: moved from {fmt_time(at)} to {fmt_time(t)}, where it was said.")
    obj["at"] = fmt_time(t) if t is not None else None


def check(brief, meta, segments, profile):
    """Returns (errors, notes). Corrects times in place when a quote was said elsewhere."""
    errors, notes = [], []
    if not isinstance(brief, dict):
        return ["The brief must be a JSON object."], notes
    timed = meta.get("timed")
    script = Transcript(segments)
    verdict = brief.get("verdict")
    if verdict not in VERDICTS:
        errors.append(f"'verdict' must be one of {', '.join(VERDICTS)}.")
    _text(errors, "brief", brief, "reason", 4, 45)
    _text(errors, "brief", brief, "gist", 8, 80)

    known = [(l, squeeze(l)) for l in profiles.lines(profile)] if profile else []

    learnings = _rows(errors, brief, "learnings", MAX_LEARNINGS.get(verdict, 7))
    if verdict == "watch" and not learnings:
        errors.append("A 'watch' verdict needs at least one learning.")
    for i, l in enumerate(learnings, 1):
        w = f"learning {i}"
        _text(errors, w, l, "title", 2, 16)
        _text(errors, w, l, "detail", 8, 75)
        if l.get("status") not in STATUS:
            errors.append(f"{w}: 'status' must be one of {', '.join(STATUS)}.")
        if l.get("basis") not in BASIS:
            errors.append(f"{w}: 'basis' must be one of {', '.join(BASIS)}.")
        if profile:
            ref = squeeze(l["profile_line"]) if isinstance(l.get("profile_line"), str) else ""
            line = next((t for t, s in known if len(ref) >= 8 and ref in s), None)
            if line:
                l["profile_line"] = line
            else:
                errors.append(f"{w}: 'profile_line' is not in the profile. Copy the line this "
                              "learning is about word for word, or drop the learning.")
        else:
            l["profile_line"] = None
        _quote(errors, notes, w, l, meta, script)

    ranges = _rows(errors, brief, "watch_ranges", 4)
    if verdict == "skim" and timed and not ranges:
        errors.append("A 'skim' verdict needs 'watch_ranges': the parts worth playing.")
    for i, r in enumerate(ranges, 1):
        w = f"watch range {i}"
        _text(errors, w, r, "why", 2, 25)
        a, b = _time(errors, w, r.get("from"), meta), _time(errors, w, r.get("to"), meta)
        if a is not None and b is not None:
            if b <= a:
                errors.append(f"{w}: it ends before it starts.")
            r["from"], r["to"] = fmt_time(a), fmt_time(b)

    for i, c in enumerate(_rows(errors, brief, "cautions", 4), 1):
        w = f"caution {i}"
        _text(errors, w, c, "claim", 3, 35)
        _text(errors, w, c, "issue", 3, 45)
        _quote(errors, notes, w, c, meta, script)

    for i, a in enumerate(_rows(errors, brief, "actions", 3), 1):
        w = f"action {i}"
        _text(errors, w, a, "do", 3, 40)
        n = a.get("learning")
        if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= len(learnings):
            errors.append(f"{w}: 'learning' must be the number of the learning it comes from.")

    for i, c in enumerate(_rows(errors, brief, "connections", 3), 1):
        w = f"connection {i}"
        _text(errors, w, c, "note", 4, 45)
        sid = str(c.get("id", ""))
        if not re.match(r"^[a-z]+-[\w-]+$", sid) or sid == meta["id"] or \
                not (home() / "library" / sid / "brief.json").is_file():
            errors.append(f"{w}: '{sid}' is not another saved brief. Use an id from 'recall'.")

    for key, most in (("already_known", 5), ("tags", 6)):
        v = brief.setdefault(key, [])
        if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
            errors.append(f"'{key}' must be a list of short strings.")
            brief[key] = []
        elif len(v) > most:
            errors.append(f"'{key}' has {len(v)} entries; keep it to {most}.")
    brief["source"] = meta["id"]
    brief["saved"] = datetime.now(timezone.utc).isoformat()
    return errors, notes
