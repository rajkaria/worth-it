"""Turn every caption format into one shape.

[{"t": seconds or None, "text": str, "who": speaker (only when it changes)}]
"""
import html
import json
import re
import textwrap

from .util import Fail, clean, fmt_time, one_line, parse_time

STAMP = r"(?:\d{1,2}:)?\d{1,2}:\d{2}(?:[.,]\d{1,3})?"
CUE = re.compile(rf"^\s*({STAMP})\s*-->\s*({STAMP})")
LEADING = re.compile(rf"^\s*[\[(]?({STAMP})[\])]?\s*[-–—:|]?\s*(.*)$")
PART_WORDS = 4500  # about 25,000 characters, which assistants can read in one go
PARAGRAPH_SECONDS = 30
LONGEST = 1200


def from_json3(raw):
    out = []
    for e in json.loads(raw).get("events", []):
        text = re.sub(r"\s+", " ", "".join(s.get("utf8", "") for s in e.get("segs") or [])).strip()
        if text:
            out.append({"t": e.get("tStartMs", 0) / 1000, "text": text})
    return out


def from_cues(raw):
    """WebVTT and SRT, including YouTube's rolling captions that repeat lines."""
    out, last, speaker = [], [], None
    for block in re.split(r"\r?\n\s*\r?\n", raw.replace("\ufeff", "")):
        lines = block.splitlines()
        at = next((i for i, l in enumerate(lines) if CUE.match(l)), None)
        if at is None:
            continue
        start = parse_time(CUE.match(lines[at]).group(1))
        body, turn = [], None
        for line in lines[at + 1:]:
            who = re.match(r"\s*<v(?:\.[^ >]*)?\s+([^>]+)>", line)
            if who and who.group(1).strip() != speaker:
                speaker = turn = one_line(who.group(1))
            text = clean(line)
            if text:
                body.append(text)
        fresh = [l for l in body if l not in last]
        last = body or last
        if fresh:
            out.append({"t": start, "text": " ".join(fresh), **({"who": turn} if turn else {})})
    return out


def from_rows(rows):
    """Podcasting 2.0, Whisper and similar JSON: rows with a start time and some text."""
    out, speaker = [], None
    for s in rows:
        if not isinstance(s, dict):
            continue
        text = clean(str(s.get("body") or s.get("text") or ""))
        start = next((s[k] for k in ("startTime", "start", "offset", "t") if s.get(k) is not None), None)
        if not text:
            continue
        try:
            start = parse_time(start)
        except (ValueError, AttributeError):
            start = None
        who = one_line(str(s.get("speaker") or ""))
        out.append({"t": start, "text": text, **({"who": who} if who and who != speaker else {})})
        speaker = who or speaker
    if any(s["t"] is None for s in out):
        for s in out:
            s["t"] = None
    return out


def from_ttml(raw):
    out = []
    for attrs, body in re.findall(r"(?is)<p\b([^>]*)>(.*?)</p>", raw):
        begin = re.search(r'begin="([\d:.]+)s?"', attrs)
        text = clean(body)
        if begin and text:
            out.append({"t": parse_time(begin.group(1)), "text": text})
    return out


def drop_spoken_time(line, now):
    """YouTube's copied transcript repeats each time as "1 minute, 5 seconds"."""
    m = re.match(r"(?:(\d+) hours?,? ?)?(?:(\d+) minutes?,? ?)?(?:(\d+) seconds?)?", line)
    h, mins, s = (int(g or 0) for g in m.groups())
    return line[m.end():].strip() if m.group(0) and h * 3600 + mins * 60 + s == int(now) else line


def from_plain(raw):
    """Pasted text. Reads times at the start of a line, or on a line of their own."""
    lines = [html.unescape(l).strip() for l in raw.replace("\ufeff", "").splitlines()]
    lines = [l for l in lines if l]
    stamped = sum(1 for l in lines if LEADING.match(l))
    if stamped < 3 or stamped < len(lines) * 0.15:
        # No usable timing. Split long paragraphs so quotes can still be located.
        chunks = []
        for l in lines:
            for c in re.split(r"(?<=[.!?।])\s+|(?<=[。！？])", l):
                chunks += textwrap.wrap(c or "", LONGEST)
        return [{"t": None, "text": c} for c in chunks]
    out, now = [], 0.0
    for l in lines:
        m = LEADING.match(l)
        if m:
            now, l = parse_time(m.group(1)), m.group(2).strip()
        l = drop_spoken_time(l, now)
        if l:
            out.append({"t": now, "text": l})
    return out


def parse(raw, kind=""):
    """Parse by declared kind when known, otherwise by looking at the text."""
    head = raw.lstrip("\ufeff \r\n")[:4000]
    kind = kind.lower()
    if head[:1] in ("{", "["):
        try:
            data = json.loads(raw.lstrip("\ufeff"))
        except ValueError:
            data = None  # ordinary text such as "[0:00] Hello" or "{music} Hello"
        if isinstance(data, dict) and "events" in data:
            return from_json3(raw.lstrip("\ufeff"))
        rows = data.get("segments") if isinstance(data, dict) else data
        if isinstance(rows, list):
            rows = from_rows(rows)
        if data is not None:
            if not rows:
                raise Fail("That JSON file is not a transcript format Worth It knows.",
                           "Convert it to .vtt, .srt or plain text.")
            return rows
    if re.search(r"<tt[\s>]", head):
        return from_ttml(raw)
    if head.startswith("WEBVTT") or re.search(rf"^\s*{STAMP}\s*-->", head, re.M):
        return from_cues(raw)
    if "html" in kind or re.match(r"<(!doctype|html|p|div|cite|time)\b", head, re.I):
        raw = re.sub(r"(?is)<(script|style).*?</\1>", " ", raw)
        raw = re.sub(r"(?i)</(p|div|cite|time|li|h\d)>|<br\s*/?>", "\n", raw)
        raw = re.sub(r"<[^>]+>", " ", raw)
    return from_plain(raw)


def paragraphs(segments, chapters=()):
    """Join caption fragments into ~30 second paragraphs, broken at chapters."""
    marks = sorted((c for c in chapters if c.get("title")), key=lambda c: c["t"])
    out, buf, start, size = [], [], None, 0

    def flush():
        nonlocal buf, start, size
        if buf:
            stamp = f"[{fmt_time(start)}] " if start is not None else ""
            out.append(stamp + " ".join(buf))
        buf, start, size = [], None, 0

    for s in segments:
        t = s["t"]
        while marks and t is not None and t >= marks[0]["t"]:
            flush()
            c = marks.pop(0)
            out.append(f"## {c['title']} ({fmt_time(c['t'])})")
        if not buf:
            start = t
        buf.append(f"**{s['who']}:** {s['text']}" if s.get("who") else s["text"])
        size += len(s["text"])
        if (t is not None and t - start >= PARAGRAPH_SECONDS) or size > 1200:
            flush()
    flush()
    return out


def parts(paras, limit=PART_WORDS):
    """Split into files small enough for an assistant to read in one go."""
    out, cur, n = [], [], 0
    for p in paras:
        # Count characters too: some scripts have few spaces and cost an assistant more per letter.
        size = max(len(p.split()), len(p) // 7, sum(ord(c) > 127 for c in p) // 3)
        if cur and n + size > limit:
            out.append("\n\n".join(cur))
            cur, n = [], 0
        cur.append(p)
        n += size
    if cur:
        out.append("\n\n".join(cur))
    return out
