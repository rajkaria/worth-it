"""Command line. Every command prints plain text an assistant can act on."""
import argparse
import json
import os
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import (__version__, brief as briefs, follow, library, profile, render, sources, transcribe,
               ytdlp)
from .util import Fail, fmt_time, home, read_json, read_text, write_json, write_text


def cmd_fetch(a):
    meta, cached = sources.fetch(a.source, a)
    d = sources.folder(meta["id"])
    print(f"id: {meta['id']}{' (transcript already saved)' if cached else ''}")
    print(f"title: {meta['title']}")
    for k in ("by", "published", "language", "note", "also"):
        if meta.get(k):
            print(f"{k}: {meta[k]}")
    if meta.get("duration"):
        print(f"length: {fmt_time(meta['duration'])}")
    print(f"transcript: {meta.get('transcript_source')}, {meta['words']} words"
          + ("" if meta["timed"] else ", no times"))
    if meta["chapters"]:
        print("chapters:")
        for c in meta["chapters"]:
            print(f"  {fmt_time(c['t'])} {c['title']}")
    print("read every part:")
    for p in meta["parts"]:
        print(f"  {d / p}")
    if (d / "brief.json").is_file():
        print(f"existing brief: {d / 'brief.md'}")
    print(f"write the brief to: {d / 'draft.json'}")


def cmd_save(a):
    meta = sources.load(a.id)
    d = sources.folder(a.id)
    raw = sys.stdin.read().lstrip("\ufeff") if a.draft == "-" else None
    draft = Path(a.draft).expanduser() if a.draft and a.draft != "-" else d / "draft.json"
    if raw is not None:
        try:
            b = json.loads(raw)
        except json.JSONDecodeError as e:
            raise Fail(f"The brief is not valid JSON: {e}")
    else:
        b = read_json(draft)
        if b is None:
            raise Fail(f"There is no draft at {draft}.")
    who = None if a.no_profile else profile.read(a.profile)
    if who is None and not a.no_profile:
        raise Fail("There is no profile yet, so nothing can be tied to the person.",
                   "Set one up with 'profile --set', or pass --no-profile for a general brief.")
    errors, notes = briefs.check(b, meta, read_json(d / "segments.json"), who)
    if errors:
        print(f"Not saved. Fix {len(errors)} thing(s) and save again:")
        for e in errors:
            print(f"- {e}")
        return 2
    write_json(d / "brief.json", b)
    text = render.markdown(meta, b)
    write_text(d / "brief.md", text)
    write_text(d / "brief.html", render.html_page(meta, b))
    write_text(home() / "index.html", render.index_page(library.briefs()))
    if raw is None and draft == d / "draft.json":
        draft.unlink()
    out = a.out or os.environ.get("WORTH_IT_NOTES")
    print(f"Saved. {len(b['learnings']) + len(b['cautions'])} quotes found in the transcript.")
    for n in notes:
        print(f"- {n}")
    print(f"page: {d / 'brief.html'}")
    if out:
        name = "".join(c if c.isalnum() or c in " -_" else " " for c in meta["title"])
        note = Path(out).expanduser() / f"{' '.join(name.split())[:80].strip()} ({meta['id'][-6:]}).md"
        write_text(note, text)
        print(f"note: {note}")
    print("\n--- show this to the person ---\n")
    print(render.markdown(meta, b, front=False))


def cmd_show(a):
    meta = sources.load(a.id)
    b = read_json(sources.folder(a.id) / "brief.json")
    if not b:
        raise Fail(f"\"{a.id}\" has a transcript but no brief yet.")
    print(render.markdown(meta, b, front=False))


def cmd_recall(a):
    hits = library.recall(" ".join(a.query), a.limit, a.exclude)
    if not hits:
        print("Nothing saved on that yet.")
    for _, meta, b, n, l in hits:
        print(f"- [{meta['id']}] {meta['title']} (briefed {b['saved'][:10]}), learning {n}\n"
              f"  {l['title']}: {l['detail']}")


def cmd_library(a):
    rows = library.briefs()
    if not rows:
        print("The library is empty.")
        return
    for meta, b in rows[:a.limit]:
        print(f"- [{meta['id']}] {b['verdict']}: {meta['title']} ({b['saved'][:10]})")
    print(f"page: {home() / 'index.html'}")


def cmd_profile(a):
    if a.set:
        text = sys.stdin.read().lstrip("\ufeff") if a.set == "-" else read_text(Path(a.set).expanduser())
        print(f"Saved {profile.save(text)}")
        return
    if a.sources:
        found = profile.sources()
        print("Files that already describe this person or project:" if found else "None found.")
        for p, size in found:
            print(f"  {p} ({size} bytes)")
        return
    if a.template:
        print(profile.TEMPLATE)
        return
    text = profile.read(a.profile)
    if not text:
        raise Fail("There is no profile yet.", "See references/profile.md for how to set one up.", 6)
    print(f"profile: {profile.path(a.profile)}\n\n{text}")
    fb = library.feedback()
    if fb:
        print("What they said about earlier learnings:\n" + "\n".join(fb))


def cmd_feedback(a):
    title = library.add_feedback(a.id, a.number, a.kind, a.note)
    print(f"Noted \"{title}\" as {a.kind}.")


def show_entries(rows):
    for e in rows:
        facts = [e.get("show"), (e["published"] or "")[:10],
                 fmt_time(e["duration"]) if e.get("duration") else None]
        saved = " (already briefed)" if (home() / "library" / e["id"] / "brief.json").is_file() else ""
        print(f"- {e['title']}{saved}\n  {' · '.join(f for f in facts if f)}\n  {e['ref']}")
        if e.get("description"):
            print(f"  {e['description'][:200]}")


def cmd_list(a):
    name, rows = sources.list_entries(a.source, a.limit)
    print(name)
    show_entries(rows)


def cmd_follow(a):
    if a.remove:
        print(f"Stopped following {follow.remove(a.remove)}.")
    elif a.source:
        name, added = follow.add(a.source)
        print(f"Following {name}." if added else f"Already following {name}.")
    else:
        rows = follow.all_follows()
        print("\n".join(f"- {r['name']} ({r['url']})" for r in rows) or "Not following anything yet.")


def cmd_new(a):
    rows = follow.new(a.days)
    if not rows:
        print(f"Nothing new in the last {a.days} days.")
    show_entries(rows)


def cmd_digest(a):
    since = (datetime.now(timezone.utc) - timedelta(days=a.days)).isoformat()
    rows = [r for r in library.briefs() if r[1]["saved"] >= since]
    if not rows:
        print(f"No briefs saved in the last {a.days} days.")
        return
    text = render.digest(rows, a.days)
    p = home() / "digests" / f"{datetime.now().date().isoformat()}.md"
    write_text(p, text)
    print(f"saved: {p}\n\n{text}")


def cmd_doctor(a):
    try:
        yt = " ".join(ytdlp.command())
    except Fail:
        yt = None
    package, model = transcribe.engine()
    print(f"Worth It {__version__}, Python {sys.version.split()[0]}")
    print(f"library: {home()}")
    print(f"profile: {'ready' if profile.read() else 'not set up'}")
    print(f"video links: {'ready (' + yt + ')' if yt else 'needs yt-dlp'}")
    print("podcast links: ready")
    print("transcribing audio: " + (f"ready ({package}, {model})" if shutil.which("uv") else "needs uv"))


def parser():
    p = argparse.ArgumentParser(prog="worth-it", description="Turn a video or podcast into what it changes for you.")
    p.add_argument("--version", action="version", version=__version__)
    s = p.add_subparsers(dest="cmd", required=True)

    def add(name, fn, help):
        c = s.add_parser(name, help=help)
        c.set_defaults(fn=fn)
        return c

    c = add("fetch", cmd_fetch, "get the transcript for a link, a file, or '-' for pasted text")
    c.add_argument("source")
    c.add_argument("--transcribe", action="store_true", help="turn the audio into text on this machine")
    c.add_argument("--model", help="speech model: tiny, base, small, medium, large-v3 or turbo")
    c.add_argument("--lang", help="caption or speech language, such as hi or en")
    c.add_argument("--title", help="title for pasted text or a file")
    c.add_argument("--url", help="where pasted text came from")
    c.add_argument("--refresh", action="store_true", help="fetch again even if saved")
    c.add_argument("--cookies-from-browser", dest="cookies", metavar="BROWSER",
                   help="use your browser's YouTube sign-in; only when you choose to")
    c = add("save", cmd_save, "check a brief against the transcript and save it")
    c.add_argument("id")
    c.add_argument("draft", nargs="?", help="JSON file, or '-' for standard input")
    c.add_argument("--profile")
    c.add_argument("--no-profile", action="store_true")
    c.add_argument("--out", help="also write the note into this folder")
    c = add("show", cmd_show, "print a saved brief")
    c.add_argument("id")
    c = add("recall", cmd_recall, "search past learnings")
    c.add_argument("query", nargs="+")
    c.add_argument("--limit", type=int, default=8)
    c.add_argument("--exclude", help="leave out this id")
    c = add("library", cmd_library, "list saved briefs")
    c.add_argument("--limit", type=int, default=50)
    c = add("profile", cmd_profile, "show or set the profile")
    c.add_argument("--profile")
    c.add_argument("--set", metavar="FILE", help="save this file ('-' for standard input) as the profile")
    c.add_argument("--sources", action="store_true", help="list files that could seed a profile")
    c.add_argument("--template", action="store_true")
    c = add("feedback", cmd_feedback, "record what the person thought of a learning")
    c.add_argument("id")
    c.add_argument("number", type=int)
    c.add_argument("kind", choices=["useful", "known", "irrelevant", "wrong"])
    c.add_argument("note", nargs="?")
    c = add("list", cmd_list, "list a playlist, channel, show or feed")
    c.add_argument("source")
    c.add_argument("--limit", type=int, default=20)
    c = add("follow", cmd_follow, "follow a channel or show, or list what is followed")
    c.add_argument("source", nargs="?")
    c.add_argument("--remove", metavar="NAME_OR_LINK")
    c = add("new", cmd_new, "new episodes from what is followed")
    c.add_argument("--days", type=int, default=7)
    c = add("digest", cmd_digest, "one page from recent briefs")
    c.add_argument("--days", type=int, default=7)
    add("doctor", cmd_doctor, "check what works on this machine")
    return p


def main(argv=None):
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    a = parser().parse_args(argv)
    try:
        return a.fn(a) or 0
    except Fail as e:
        print(f"error: {e}", file=sys.stderr)
        if e.hint:
            print(f"next: {e.hint}", file=sys.stderr)
        return e.code
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
