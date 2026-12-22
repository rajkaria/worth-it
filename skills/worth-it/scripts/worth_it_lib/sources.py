"""Take any link, file or pasted text and store a timed transcript in the library."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

from . import captions, podcasts, transcribe, ytdlp
from .util import (Fail, clean, fmt_time, home, http_get, http_text, one_line, read_json, read_text,
                   safe_url, short_hash, squeeze, write_json, write_text)

AUDIO = {".mp3", ".m4a", ".wav", ".aac", ".ogg", ".opus", ".flac",
         ".mp4", ".mov", ".mkv", ".webm", ".m4v"}
YT_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com",
            "youtu.be", "www.youtu.be", "youtube-nocookie.com", "www.youtube-nocookie.com"}
YT_ID = re.compile(r"^[\w-]{11}$")


def youtube_id(url):
    u = urllib.parse.urlparse(url)
    if u.netloc.lower() not in YT_HOSTS:
        return None
    if "youtu.be" in u.netloc.lower():
        vid = u.path.strip("/").split("/")[0]
    else:
        vid = urllib.parse.parse_qs(u.query).get("v", [""])[0]
        m = re.match(r"/(?:shorts|live|embed|v)/([\w-]{11})", u.path)
        vid = m.group(1) if m else vid
    return vid if YT_ID.match(vid) else None


def kind_of(ref):
    """What sort of thing the person gave us."""
    if ref == "-":
        return "text"
    if ref.startswith("rss:"):
        return "episode"
    if not re.match(r"https?://", ref, re.I):
        if Path(ref).expanduser().is_file():
            return "file"
        raise Fail(f"\"{ref[:80]}\" is not a link or a file on this machine.",
                   "Give a full https:// link, a file path, or '-' to read pasted text.")
    u = urllib.parse.urlparse(ref)
    host = u.netloc.lower()
    if host in YT_HOSTS:
        return "youtube" if youtube_id(ref) else "list"
    if host == "podcasts.apple.com":
        return "apple" if "i=" in u.query else "list"
    if host == "open.spotify.com":
        if "/episode/" in u.path:
            return "spotify"
        if "/show/" in u.path:
            return "list"
        raise Fail("That Spotify link is not a podcast episode or show.")
    if Path(u.path).suffix.lower() in AUDIO:
        return "audio-url"
    if re.search(r"(\.(rss|xml|atom)$|/(feed|rss)/?$|/rss\b)", u.path, re.I):
        return "list"
    return "web"


def folder(sid):
    if not re.match(r"^[a-z]+-[\w-]+$", sid or ""):
        raise Fail(f"\"{sid}\" is not a Worth It id.", "Run 'library' to see saved ids.")
    return home() / "library" / sid


def load(sid):
    meta = read_json(folder(sid) / "meta.json")
    if not meta:
        raise Fail(f"Nothing saved under \"{sid}\".", "Fetch it first.")
    return meta


def episode_ref(feed_url, guid):
    """A reference that is safe to paste into a shell, whatever the feed put in it."""
    return f"rss:{safe_url(feed_url)}#{urllib.parse.quote(guid, safe=':/')}"


def episode_id(feed_url, guid):
    return "ep-" + short_hash(f"{safe_url(feed_url)}#{guid}")


def saved(sid, opt):
    """What the library already has for this id, unless the person asked for something else."""
    if opt.refresh or opt.lang:
        return None
    meta = read_json(folder(sid) / "meta.json")
    if not meta and sid.startswith("ep-"):  # read earlier from its YouTube version
        for f in (home() / "library").glob("yt-*/meta.json"):
            other = read_json(f)
            if other and other.get("episode_id") == sid:
                meta = other
    if meta and opt.transcribe and "transcribed" not in meta.get("transcript_source", ""):
        return None
    return meta


def store(meta, segments):
    meta["title"], meta["by"] = one_line(meta["title"]) or "Untitled", one_line(meta["by"])
    if len(squeeze(" ".join(s["text"] for s in segments))) < 20:
        raise Fail("The transcript came back empty.",
                   "The video may have no speech. Try --transcribe, or paste a transcript.", 3)
    d = folder(meta["id"])
    d.mkdir(parents=True, exist_ok=True)
    for old in d.glob("transcript-*.md"):
        old.unlink()
    meta["fetched"] = datetime.now(timezone.utc).isoformat()
    meta["words"] = sum(len(s["text"].split()) for s in segments)
    meta["timed"] = segments[0]["t"] is not None
    if not meta.get("duration") and meta["timed"]:
        meta["duration"] = segments[-1]["t"]
    texts = captions.parts(captions.paragraphs(segments, meta.get("chapters") or []))
    meta["parts"] = []
    for i, text in enumerate(texts, 1):
        name = f"transcript-{i:02}.md"
        write_text(d / name, f"<!-- {i} of {len(texts)} -->\n\n{text}\n")
        meta["parts"].append(name)
    write_json(d / "segments.json", segments)
    write_json(d / "meta.json", meta)
    return meta


def trusted_api_fallback(video_id, lang):
    """A second route to the same YouTube captions, used when yt-dlp is limited."""
    if not shutil.which("uv"):
        return None
    code = ("import json,sys\n"
            "from youtube_transcript_api import YouTubeTranscriptApi as Y\n"
            "l=Y().list(sys.argv[1]); want=sys.argv[2]\n"
            "ts=list(l); t=next((x for x in ts if want and x.language_code.split('-')[0]==want),ts[0])\n"
            "f=t.fetch(); print(json.dumps({'lang':t.language_code,'auto':t.is_generated,"
            "'segments':[{'t':s.start,'text':' '.join(s.text.split())} for s in f if s.text.strip()]}))")
    p = subprocess.run(["uv", "run", "--quiet", "--no-project", "--with", "youtube-transcript-api",
                        "python", "-c", code, video_id, (lang or "").split("-")[0]],
                       capture_output=True, text=True, encoding="utf-8")
    try:
        return json.loads(p.stdout) if p.returncode == 0 else None
    except json.JSONDecodeError:
        return None


NEED_AUDIO = ("There is no written transcript for this one, so the audio has to be transcribed "
              "on this machine.")
NEED_AUDIO_HINT = ("Re-run with --transcribe. It downloads the audio, plus a speech model the "
                   "first time (0.5 to 1.6 GB), and deletes the audio afterwards.")


def fetch_video(url, opt, kind):
    data = ytdlp.info(url, opt.cookies)
    vid = data.get("id") or short_hash(url)
    page = data.get("webpage_url") or url
    meta = {
        "id": f"yt-{vid}" if kind == "youtube" else f"web-{short_hash(page)}",
        "kind": kind, "url": page, "title": data.get("title") or "Untitled",
        "by": data.get("channel") or data.get("uploader") or "",
        "published": (lambda d: f"{d[:4]}-{d[4:6]}-{d[6:]}" if d else None)(data.get("upload_date")),
        "duration": data.get("duration"), "language": data.get("language"),
        "description": (data.get("description") or "")[:3000],
        "chapters": [{"t": c.get("start_time", 0), "title": clean(c.get("title"))}
                     for c in data.get("chapters") or []],
    }
    with tempfile.TemporaryDirectory(prefix="worth-it-") as tmp:
        if not opt.transcribe:
            track = ytdlp.pick_track(data, opt.lang)
            got = ytdlp.captions(url, data, track, tmp, opt.cookies) if track else None
            if got:
                key, auto, translated = track
                meta["language"] = key.replace("-orig", "")
                meta["transcript_source"] = ("machine-translated captions" if translated else
                                             "automatic captions" if auto else "captions")
                return meta, captions.parse(*got)
            if kind == "youtube" and track:
                alt = trusted_api_fallback(vid, opt.lang or data.get("language"))
                if alt:
                    meta["language"] = alt["lang"]
                    meta["transcript_source"] = "automatic captions" if alt["auto"] else "captions"
                    return meta, alt["segments"]
                raise Fail("The captions exist, but YouTube is limiting this connection.",
                           "Wait a few minutes and retry, or re-run with --transcribe.", 5)
            raise Fail(NEED_AUDIO, NEED_AUDIO_HINT, 3)
        audio = ytdlp.audio(url, tmp, opt.cookies)
        return with_speech(meta, audio, opt)


def with_speech(meta, audio, opt):
    segments, lang, how = transcribe.transcribe(audio, opt.model, opt.lang)
    meta["language"] = lang
    meta["transcript_source"] = f"transcribed on this machine ({how})"
    return meta, segments


def youtube_twin(title, show, duration):
    """The same episode on YouTube, if it is clearly the same one."""
    try:
        found = ytdlp.flat(f"ytsearch5:{title} {show}", 5).get("entries") or []
    except Fail:
        return None
    for e in found:
        if not e or not e.get("duration") or not duration:
            continue
        if podcasts.numbers_clash(e.get("title") or "", title):
            continue
        gap = abs(e["duration"] - duration) / duration
        alike = podcasts.similar(e.get("title") or "", title)
        own = podcasts.similar(e.get("channel") or "", show) >= 0.4
        # Shows often retitle on YouTube, so the show's own channel plus a
        # near-identical length counts as a match for anything over ten minutes.
        same_cut = own and duration > 600 and gap <= 0.003
        if (alike >= 0.6 and gap <= (0.15 if own else 0.02)) or same_cut or \
                (own and alike >= 0.25 and gap <= 0.02):
            return f"https://www.youtube.com/watch?v={e['id']}"
    return None


def fetch_episode(feed_url, feed, item, opt, page=None):
    """(meta, segments). Segments are None when the library already has it."""
    sid = episode_id(feed_url, item["guid"])
    have = saved(sid, opt)
    if have:
        return have, None
    meta = {
        "id": sid, "kind": "podcast",
        "url": page or item["link"] or item["audio"], "title": item["title"], "by": feed["title"],
        "published": (item.get("published") or "")[:10] or None, "duration": item.get("duration"),
        "language": None, "description": item.get("description", "")[:3000], "chapters": [],
        "audio": item["audio"], "ref": episode_ref(feed_url, item["guid"]),
    }
    if not opt.transcribe:
        order = ["json", "vtt", "srt", "subrip", "html", "plain"]
        rank = lambda t: next((i for i, k in enumerate(order) if k in t["type"] or k in t["url"]), 9)
        for t in sorted(item["transcripts"], key=rank):
            try:
                segments = captions.parse(http_text(t["url"]), t["type"])
            except (Fail, ValueError) as e:
                print(f"note: the show's transcript could not be read: {e}", file=sys.stderr)
                continue
            if segments:
                meta["transcript_source"] = "the show's own transcript"
                if item["chapters"]:
                    try:
                        rows = json.loads(http_text(item["chapters"])).get("chapters", [])
                        meta["chapters"] = [{"t": float(c["startTime"]), "title": clean(c.get("title"))}
                                            for c in rows if "startTime" in c]
                    except (Fail, ValueError, TypeError):
                        pass
                return meta, segments
        twin = youtube_twin(item["title"], feed["title"], item.get("duration"))
        if twin:
            try:
                vmeta, segments = fetch_video(twin, opt, "youtube")
                vmeta["also"], vmeta["episode_id"] = meta["url"], meta["id"]
                vmeta["note"] = "Read from the YouTube version of this episode; times are for that version."
                return vmeta, segments
            except Fail as e:
                print(f"note: found the episode on YouTube but could not read it: {e}", file=sys.stderr)
        raise Fail(NEED_AUDIO, NEED_AUDIO_HINT, 3)
    if not item["audio"]:
        raise Fail("The feed has no audio for that episode.")
    with tempfile.TemporaryDirectory(prefix="worth-it-") as tmp:
        suffix = Path(urllib.parse.urlparse(item["audio"]).path).suffix or ".mp3"
        audio = Path(tmp) / f"audio{suffix}"
        audio.write_bytes(http_get(item["audio"], 1024 * 1024 * 1024))
        return with_speech(meta, audio, opt)


def fetch_file(path, opt):
    path = Path(path).expanduser().resolve()
    meta = {"id": f"file-{short_hash(str(path))}", "kind": "file", "url": None, "path": str(path),
            "title": opt.title or path.stem, "by": "", "published": None, "duration": None,
            "language": None, "description": "", "chapters": [],
            "stamp": [path.stat().st_size, int(path.stat().st_mtime)]}
    have = saved(meta["id"], opt)
    if have and have.get("stamp") == meta["stamp"]:
        return have, None
    if path.suffix.lower() in AUDIO:
        if not opt.transcribe:
            raise Fail(NEED_AUDIO, "Re-run with --transcribe. The file stays where it is; a speech "
                       "model is downloaded the first time (0.5 to 1.6 GB).", 3)
        with tempfile.TemporaryDirectory(prefix="worth-it-") as tmp:
            link = Path(tmp) / f"audio{path.suffix}"
            try:
                link.symlink_to(path)
            except OSError:
                shutil.copy(path, link)
            return with_speech(meta, link, opt)
    meta["transcript_source"] = "a transcript file"
    return meta, captions.parse(read_text(path))


def fetch(ref, opt):
    """Returns (meta, was_cached)."""
    kind = kind_of(ref)
    if kind == "list":
        raise Fail("That link is a channel, playlist or show, not one episode.",
                   "Use 'list' to see what is in it, then fetch the ones you want.")
    if kind == "youtube":
        have = saved(f"yt-{youtube_id(ref)}", opt)
        if have:
            return have, True
    if kind == "text":
        raw = sys.stdin.read()
        meta = {"id": f"text-{short_hash(raw)}", "kind": "text", "url": opt.url, "by": "",
                "title": opt.title or "Pasted transcript", "published": None, "duration": None,
                "language": None, "description": "", "chapters": [],
                "transcript_source": "pasted text"}
        if opt.url and youtube_id(opt.url):
            meta.update(id=f"yt-{youtube_id(opt.url)}", kind="youtube",
                        url=f"https://www.youtube.com/watch?v={youtube_id(opt.url)}")
        segments = captions.parse(raw)
    elif kind == "file":
        meta, segments = fetch_file(ref, opt)
    elif kind == "youtube":
        meta, segments = fetch_video(f"https://www.youtube.com/watch?v={youtube_id(ref)}", opt, kind)
    elif kind == "apple":
        meta, segments = fetch_episode(*podcasts.apple_episode(ref), opt, page=ref)
    elif kind == "spotify":
        meta, segments = fetch_episode(*podcasts.spotify_episode(ref), opt, page=ref)
    elif kind == "episode":
        feed_url, _, guid = ref[4:].partition("#")
        guid = urllib.parse.unquote(guid)
        have = saved(episode_id(feed_url, guid), opt)
        if have:
            return have, True
        feed = podcasts.load_feed(feed_url)
        item = podcasts.find_item(feed, guid=guid)
        if not item:
            raise Fail("That episode is no longer in the feed.")
        meta, segments = fetch_episode(feed_url, feed, item, opt)
    elif kind == "audio-url":
        name = urllib.parse.unquote(Path(urllib.parse.urlparse(ref).path).stem)
        item = {"title": opt.title or name, "guid": ref, "audio": ref, "link": ref,
                "transcripts": [], "chapters": None}
        meta, segments = fetch_episode(ref, {"title": ""}, item, opt)
    else:
        meta, segments = fetch_video(ref, opt, "web")
    if segments is None:
        return meta, True
    if not segments:
        raise Fail("The transcript came back empty.", "Try --transcribe, or paste a transcript.", 3)
    return store(meta, segments), False


def link_at(meta, seconds):
    """A link that opens at that moment, where the site supports it."""
    url = meta.get("url")
    if not url or not re.match(r"https?://", url):
        return None
    if seconds is None:
        return url
    s, host = int(seconds), urllib.parse.urlparse(url).netloc
    if meta["kind"] == "youtube":
        return f"https://www.youtube.com/watch?v={youtube_id(url)}&t={s}s"
    if host in ("open.spotify.com", "podcasts.apple.com", "vimeo.com"):
        if host == "vimeo.com":
            return f"{url.split('#')[0]}#t={s}s"
        return f"{url}{'&' if '?' in url else '?'}t={s}"
    return url


def feed_for(ref):
    """(feed_url, name) for anything that can be followed or listed by date."""
    u = urllib.parse.urlparse(ref)
    host = u.netloc.lower()
    if host in YT_HOSTS:
        plist = urllib.parse.parse_qs(u.query).get("list", [None])[0]
        if plist:
            url = f"https://www.youtube.com/feeds/videos.xml?playlist_id={plist}"
        else:
            m = re.match(r"/channel/(UC[\w-]{22})", u.path)
            cid = m.group(1) if m else ytdlp.flat(ref, 1).get("channel_id")
            if not cid:
                raise Fail("Could not work out which channel that is.")
            url = f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"
    elif host == "podcasts.apple.com":
        url = podcasts.apple_feed(ref)
    elif host == "open.spotify.com" and "/show/" in u.path:
        url = podcasts.spotify_feed(ref)
    elif re.match(r"https?://", ref, re.I):
        url = ref
    else:
        raise Fail("Give a channel, playlist, show or feed link.")
    return url, podcasts.load_feed(url)["title"]


def feed_entries(feed_url):
    """Feed items as {ref, id, title, published, duration, description}."""
    out = []
    for it in podcasts.load_feed(feed_url)["items"]:
        if "/shorts/" in (it["link"] or ""):
            continue
        if it.get("video_id"):
            ref, sid = f"https://www.youtube.com/watch?v={it['video_id']}", f"yt-{it['video_id']}"
        else:
            ref, sid = episode_ref(feed_url, it["guid"]), episode_id(feed_url, it["guid"])
        out.append({"ref": ref, "id": sid, "title": it["title"], "published": it.get("published"),
                    "duration": it.get("duration"), "description": it.get("description", "")[:300]})
    return out


def list_entries(ref, limit):
    """Everything in a playlist, channel, show or feed, newest or playlist order."""
    if ref.startswith("ytsearch"):
        raise Fail("Give a link, not a search.")
    host = urllib.parse.urlparse(ref).netloc.lower()
    if host in YT_HOSTS:
        u = urllib.parse.urlparse(ref)
        if re.match(r"^/(@[^/]+|channel/[^/]+|c/[^/]+|user/[^/]+)/?$", u.path):
            ref = f"https://www.youtube.com{u.path.rstrip('/')}/videos"
        data = ytdlp.flat(ref, limit)
        return one_line(data.get("title")), [
            {"ref": f"https://www.youtube.com/watch?v={e['id']}", "id": f"yt-{e['id']}",
             "title": one_line(e.get("title")), "published": None, "duration": e.get("duration"),
             "description": one_line(e.get("description"))[:300]}
            for e in data.get("entries") or [] if e and YT_ID.match(e.get("id") or "")]
    url, name = feed_for(ref)
    return name, feed_entries(url)[:limit]
