"""Apple Podcasts, Spotify and RSS feeds, using public pages and no API keys."""
import json
import re
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from .util import Fail, clean, http_get, http_text, parse_time, words

APPLE = "https://itunes.apple.com"


def local(tag):
    return tag.rsplit("}", 1)[-1].lower() if isinstance(tag, str) else ""


def similar(a, b):
    a, b = set(words(a)), set(words(b))
    return len(a & b) / len(a | b) if a and b else 0.0


def numbers_clash(a, b):
    """Episode 101 and Episode 102 look alike but are not the same."""
    a, b = ({w for w in words(t) if w.isdigit()} for t in (a, b))
    return not (a <= b or b <= a)


def iso_date(text):
    if not text:
        return None
    try:
        d = parsedate_to_datetime(text)
    except (TypeError, ValueError, OverflowError):
        try:
            d = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    try:
        return d.astimezone(timezone.utc).isoformat()
    except (OverflowError, ValueError):
        return None


def parse_feed(data):
    """RSS or Atom bytes to {title, items: [...]}, newest first."""
    if b"<!ENTITY" in data:
        raise Fail("That feed declares XML entities, which Worth It refuses to load.")
    try:
        root = ET.fromstring(data.lstrip())
    except ET.ParseError as e:
        raise Fail(f"That is not a readable podcast feed: {e}")
    if local(root.tag) not in ("rss", "feed", "rdf"):
        raise Fail("That link is not a podcast feed.")
    channel = next((c for c in root if local(c.tag) == "channel"), root)
    title = next((clean(c.text) for c in channel if local(c.tag) == "title"), "")
    items = []
    for node in channel.iter():
        if local(node.tag) not in ("item", "entry"):
            continue
        it = {"transcripts": [], "audio": None, "link": None, "chapters": None}
        for c in node:
            tag, text = local(c.tag), (c.text or "").strip()
            if tag == "title" and not it.get("title"):
                it["title"] = clean(text)
            elif tag in ("guid", "id"):
                it["guid"] = text
            elif tag == "videoid":
                if re.fullmatch(r"[\w-]{11}", text):
                    it["video_id"] = text
            elif tag in ("pubdate", "published"):
                it["published"] = iso_date(text)
            elif tag == "link":
                it["link"] = it["link"] or text or c.get("href")
            elif tag in ("description", "summary", "encoded"):
                if len(text) > len(it.get("description", "")):
                    it["description"] = clean(text)
            elif tag == "group":  # YouTube's feed nests its description
                for g in c:
                    if local(g.tag) == "description":
                        it["description"] = clean(g.text)
            elif tag == "duration" and text:
                try:
                    it["duration"] = parse_time(text)
                except ValueError:
                    pass
            elif tag == "enclosure" and c.get("url"):
                it["audio"] = c.get("url")
            elif tag == "transcript" and c.get("url"):
                it["transcripts"].append({"url": c.get("url"), "type": c.get("type", "")})
            elif tag == "chapters" and c.get("url"):
                it["chapters"] = c.get("url")
        it.setdefault("title", "Untitled")
        it["guid"] = it.get("guid") or it["audio"] or it["link"] or it["title"]
        items.append(it)
    items.sort(key=lambda i: i.get("published") or "", reverse=True)
    return {"title": title, "items": items}


def load_feed(url):
    return parse_feed(http_get(url))


def find_item(feed, guid=None, title=None):
    if guid:
        for it in feed["items"]:
            if it["guid"] == guid:
                return it
    if title:
        items = [i for i in feed["items"] if not numbers_clash(i["title"], title)]
        best = max(items, key=lambda i: similar(i["title"], title), default=None)
        if best and similar(best["title"], title) >= 0.6:
            return best
    return None


def apple_json(path, **params):
    return json.loads(http_text(f"{APPLE}/{path}?{urllib.parse.urlencode(params)}"))["results"]


def apple_ids(url):
    u = urllib.parse.urlparse(url)
    show = re.search(r"/id(\d+)", u.path)
    if not show:
        raise Fail("That Apple Podcasts link has no show number in it.")
    episode = urllib.parse.parse_qs(u.query).get("i", [None])[0]
    country = re.match(r"/([a-z]{2})/", u.path)
    return show.group(1), episode, country.group(1) if country else "us"


def apple_feed(url):
    show, _, country = apple_ids(url)
    found = apple_json("lookup", id=show, entity="podcast", country=country)
    feed = next((r["feedUrl"] for r in found if r.get("feedUrl")), None)
    if not feed:
        raise Fail("Apple lists no public feed for that show.",
                   "It may be subscriber-only. Paste the transcript instead.")
    return feed


def apple_episode(url):
    """(feed_url, feed, item) for an Apple Podcasts episode link."""
    show, episode, country = apple_ids(url)
    if not episode:
        raise Fail("That link is a whole show, not one episode.",
                   "Use 'list' to see its episodes, then fetch one.")
    feed_url = apple_feed(url)
    rows = apple_json("lookup", id=show, entity="podcastEpisode", limit=200, country=country)
    row = next((r for r in rows if str(r.get("trackId")) == episode), None)
    title = row["trackName"] if row else None
    if not title:  # older than Apple's latest 200
        title = page_meta(url).get("og:title")
    feed = load_feed(feed_url)
    item = find_item(feed, row.get("episodeGuid") if row else None, title)
    if not item:
        raise Fail("That episode is not in the show's public feed.",
                   "Paste the transcript, or look for the episode on YouTube.")
    return feed_url, feed, item


def page_meta(url):
    page = http_text(url)
    out = {}
    for tag in re.findall(r"<meta\b[^>]*>", page):
        key = re.search(r'(?:property|name)="([^"]+)"', tag)
        val = re.search(r'content="([^"]*)"', tag)
        if key and val:
            out[key.group(1)] = clean(val.group(1))
    return out


def spotify_show_feed(name):
    """Spotify has no public feed, so find the same show in Apple's directory."""
    rows = apple_json("search", term=name, entity="podcast", limit=10)
    rows = [r for r in rows if r.get("feedUrl")]
    rows.sort(key=lambda r: similar(r.get("collectionName", ""), name), reverse=True)
    good = [r["feedUrl"] for r in rows if similar(r.get("collectionName", ""), name) >= 0.5]
    if not good:
        raise Fail(f"\"{name}\" has no public feed outside Spotify.",
                   "Spotify exclusives can't be read. Paste the transcript instead.", 5)
    return good


def spotify_episode(url):
    meta = page_meta(url)
    title = meta.get("og:title", "")
    show = re.sub(r"\s*·\s*Episode\s*$", "", meta.get("og:description", ""))
    if not title or not show:
        raise Fail("Spotify did not say which episode that is.", "Paste the transcript instead.")
    for feed_url in spotify_show_feed(show)[:3]:
        try:
            feed = load_feed(feed_url)
        except Fail:
            continue
        item = find_item(feed, title=title)
        if item:
            return feed_url, feed, item
    raise Fail(f"\"{title}\" is not in the show's public feed.",
               "It may be a Spotify exclusive. Paste the transcript, or look for it on YouTube.", 5)


def spotify_feed(url):
    name = page_meta(url).get("og:title", "")
    if not name:
        raise Fail("Spotify did not say which show that is.")
    return spotify_show_feed(name)[0]
