"""Channels, playlists and shows to keep an eye on."""
import sys
from datetime import datetime, timedelta, timezone

from . import library, sources
from .util import Fail, home, read_json, write_json


def file():
    return home() / "follows.json"


def all_follows():
    return read_json(file(), [])


def add(ref):
    feed, name = sources.feed_for(ref)
    rows = all_follows()
    if any(r["feed"] == feed for r in rows):
        return name, False
    rows.append({"name": name, "url": ref, "feed": feed})
    write_json(file(), rows)
    return name, True


def remove(which):
    rows = all_follows()
    hit = [r for r in rows if which in (r["url"], r["feed"]) or r["name"].lower() == which.lower()]
    if not hit:
        raise Fail(f"You are not following \"{which}\".", "Run 'follow' to see the list.")
    write_json(file(), [r for r in rows if r not in hit])
    return hit[0]["name"]


def new(days):
    """Episodes from followed feeds, published in the window and not yet briefed."""
    rows = all_follows()
    if not rows:
        raise Fail("You are not following anything yet.", "Add one with 'follow <link>'.")
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    done = {i for meta, _ in library.briefs() for i in (meta["id"], meta.get("episode_id"))}
    out, failed = [], []
    for r in rows:
        try:
            entries = sources.feed_entries(r["feed"])
        except Fail as e:
            failed.append(r["name"])
            print(f"note: could not check {r['name']}: {e}", file=sys.stderr)
            continue
        for e in entries:
            if (e["published"] or "") >= since and e["id"] not in done:
                out.append(dict(e, show=r["name"]))
    if len(failed) == len(rows):
        raise Fail("None of the followed feeds could be reached.")
    out.sort(key=lambda e: e["published"], reverse=True)
    return out
