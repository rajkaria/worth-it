"""Offline tests: python3 -m unittest discover -s tests"""
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/worth-it/scripts"))
from worth_it_lib import (brief, captions, cli, follow, library, podcasts, profile, render,  # noqa: E402
                        sources, util, ytdlp)

PROFILE = """# About me
I sell software to clinics.
## Working on now
- Deciding whether to hire a first salesperson.
- (placeholder)
"""
TALK = """0:00
Welcome back to the show everyone, today we talk about sales.
0:30
You should not hire a salesperson until the founder has closed ten deals.
1:10
We measured this across two hundred companies and it held up.
2:00
Thanks to our sponsor, use code SHOW for ten percent off.
"""


def good_brief():
    return {
        "verdict": "skim", "reason": "One part answers your hiring question directly.",
        "gist": "A sales coach explains when founders should stop selling on their own.",
        "watch_ranges": [{"from": "0:30", "to": "1:50", "why": "the hiring rule and its data"}],
        "learnings": [{
            "title": "Close ten deals before hiring",
            "detail": "The guest says founders should close ten deals themselves first. You are not there yet.",
            "profile_line": "Deciding whether to hire a first salesperson.",
            "quote": "should not hire a salesperson until the founder has closed ten deals",
            "at": "0:30", "status": "contradicts", "basis": "data"}],
        "actions": [{"do": "Count the deals you closed without an introduction.", "learning": 1}],
        "cautions": [{"claim": "The show recommends its sponsor", "issue": "It is a paid read.",
                      "quote": "use code SHOW for ten percent off"}],
        "tags": ["sales"]}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        p = mock.patch.dict(os.environ, {"WORTH_IT_HOME": str(self.tmp / "home"), "WORTH_IT_NOTES": ""})
        p.start()
        self.addCleanup(p.stop)

    def run_cli(self, *args, stdin=""):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch("sys.stdin", io.StringIO(stdin)), redirect_stdout(out), redirect_stderr(err):
            code = cli.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def fetched(self):
        self.run_cli("profile", "--set", "-", stdin=PROFILE)
        code, out, err = self.run_cli("fetch", "-", "--url", "https://youtu.be/abcdefghijk",
                                      "--title", "Sales [talk]", stdin=TALK)
        self.assertEqual(code, 0, err)
        return "yt-abcdefghijk"


class Downloads(unittest.TestCase):
    def test_cut_off_download_is_an_error(self):
        import threading
        from http.server import BaseHTTPRequestHandler, HTTPServer

        class Short(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Length", "1000" if self.path == "/cut" else "4")
                self.end_headers()
                self.wfile.write(b"part")

            def log_message(self, *a):
                pass

        srv = HTTPServer(("127.0.0.1", 0), Short)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        base = f"http://127.0.0.1:{srv.server_port}"
        with mock.patch.object(util.time, "sleep"), \
                mock.patch.dict(os.environ, {"no_proxy": "127.0.0.1"}):
            self.assertEqual(util.http_get(base + "/a b"), b"part")
            with self.assertRaises(util.Fail):
                util.http_get(base + "/cut")
        with self.assertRaises(util.Fail):
            util.http_get("file:///etc/passwd")


class Times(unittest.TestCase):
    def test_round_trip(self):
        for text, secs in (("0:05", 5), ("12:34", 754), ("1:02:03", 3723)):
            self.assertEqual(util.parse_time(text), secs)
            self.assertEqual(util.fmt_time(secs), text)
        self.assertEqual(util.parse_time("01:02:03,500"), 3723.5)

    def test_rejects_non_times(self):
        for bad in ("soon", "1:2:3:4", None, True):
            with self.assertRaises(ValueError):
                util.parse_time(bad)


class Captions(unittest.TestCase):
    def test_json3(self):
        raw = json.dumps({"events": [{"tStartMs": 1500, "segs": [{"utf8": "hello"}, {"utf8": " there"}]},
                                     {"tStartMs": 2000, "segs": [{"utf8": "\n"}]}]})
        self.assertEqual(captions.parse(raw), [{"t": 1.5, "text": "hello there"}])

    def test_vtt_rolling_lines_and_speakers(self):
        raw = ("WEBVTT\n\n00:01.000 --> 00:02.000\n<v Ann>one &amp; two\n\n"
               "00:02.000 --> 00:03.000\none & two\nthree\n\n00:03.000 --> 00:04.000\n<v Ann>four\n\n"
               "00:05.000 --> 00:06.000\n<v Bob>five")
        self.assertEqual(captions.parse(raw), [
            {"t": 1.0, "text": "one & two", "who": "Ann"}, {"t": 2.0, "text": "three"},
            {"t": 3.0, "text": "four"}, {"t": 5.0, "text": "five", "who": "Bob"}])

    def test_srt(self):
        raw = "1\n00:00:01,000 --> 00:00:02,000\nhello\n\n2\n00:01:01,500 --> 00:01:02,000\nworld\n"
        self.assertEqual([s["t"] for s in captions.parse(raw)], [1.0, 61.5])

    def test_podcast_json(self):
        raw = json.dumps({"segments": [{"startTime": 1, "speaker": "Ann", "body": "hi"},
                                       {"startTime": 2, "speaker": "Ann", "body": "again"}]})
        self.assertEqual(captions.parse(raw), [{"t": 1.0, "text": "hi", "who": "Ann"},
                                               {"t": 2.0, "text": "again"}])

    def test_pasted_youtube_panel(self):
        raw = "0:00\nfirst line\n0:05\n5 secondssecond\n1:05\n1 minute, 5 seconds third line\n"
        got = captions.parse(raw)
        self.assertEqual([s["t"] for s in got], [0, 5, 65])
        self.assertEqual(got[2]["text"], "third line")

    def test_plain_text_has_no_times(self):
        got = captions.parse("Just words here. Another sentence.\nMeet at 5:30 tomorrow.")
        self.assertTrue(all(s["t"] is None for s in got))
        self.assertEqual(len(got), 3)

    def test_other_json_and_ttml(self):
        for raw in ('{"segments":[{"start":1.5,"end":2,"text":"hi there"}]}', '[{"start":1.5,"text":"hi there"}]',
                    '<?xml version="1.0"?><tt><body><p begin="00:00:01.500">hi <b>there</b></p></body></tt>'):
            self.assertEqual(captions.parse(raw), [{"t": 1.5, "text": "hi there"}], raw)
        self.assertEqual(captions.parse("{music} Hello there.")[0]["text"], "{music} Hello there.")
        with self.assertRaises(util.Fail):
            captions.parse('{"a": 1}')

    def test_long_unbroken_text_is_split(self):
        for raw in ("你好世界。" * 40000, "word " * 40000):
            split = captions.parts(captions.paragraphs(captions.parse(raw)))
            self.assertGreater(len(split), 3)
            self.assertLess(max(map(len, split)), 45000)

    def test_chapters_and_parts(self):
        segs = [{"t": i * 10, "text": f"w{i} " * 50} for i in range(30)]
        paras = captions.paragraphs(segs, [{"t": 100, "title": "Middle"}])
        self.assertIn("## Middle (1:40)", paras)
        split = captions.parts(paras, 400)
        self.assertGreater(len(split), 2)
        joined = " ".join(split)
        self.assertTrue(all(f"w{i} " in joined for i in range(30)))


class Tracks(unittest.TestCase):
    T = [{"url": "x"}]

    def test_prefers_human_then_original(self):
        pick = ytdlp.pick_track
        self.assertEqual(pick({"language": "en", "subtitles": {"en-US": self.T}, "automatic_captions": {"en": self.T}}),
                         ("en-US", False, False))
        auto = {"en": self.T, "hi": self.T, "hi-orig": self.T}
        self.assertEqual(pick({"language": "hi", "automatic_captions": auto}), ("hi-orig", True, False))
        self.assertEqual(pick({"automatic_captions": auto}), ("hi-orig", True, False))
        self.assertEqual(pick({"language": "hi", "automatic_captions": auto}, "en"), ("en", True, True))
        self.assertIsNone(pick({"subtitles": {"live_chat": self.T}}))

    def test_does_not_swap_in_another_language(self):
        self.assertIsNone(ytdlp.pick_track({"language": "hi", "subtitles": {"fr": self.T}}))


class Links(Base):
    def test_kinds(self):
        for url, kind in (
                ("https://youtu.be/abcdefghijk?t=4", "youtube"),
                ("https://www.youtube.com/watch?list=PL1&v=abcdefghijk", "youtube"),
                ("https://youtube.com/shorts/abcdefghijk", "youtube"),
                ("https://www.youtube.com/@someone", "list"),
                ("https://www.youtube.com/playlist?list=PL1", "list"),
                ("https://podcasts.apple.com/us/podcast/x/id1?i=2", "apple"),
                ("https://podcasts.apple.com/us/podcast/x/id1", "list"),
                ("https://open.spotify.com/episode/abc", "spotify"),
                ("https://open.spotify.com/show/abc", "list"),
                ("https://example.com/feed.xml", "list"),
                ("https://example.com/a/ep.mp3?x=1", "audio-url"),
                ("https://vimeo.com/123", "web"), ("rss:https://a.b/f#g", "episode"), ("-", "text")):
            self.assertEqual(sources.kind_of(url), kind, url)
        for bad in ("--exec=rm", "not a link", "https://open.spotify.com/track/1"):
            with self.assertRaises(util.Fail):
                sources.kind_of(bad)

    def test_lookalike_host_is_not_youtube(self):
        self.assertIsNone(sources.youtube_id("https://youtube.com.evil.io/watch?v=abcdefghijk"))

    def test_moment_links(self):
        self.assertEqual(sources.link_at({"kind": "youtube", "url": "https://youtu.be/abcdefghijk"}, 65.9),
                         "https://www.youtube.com/watch?v=abcdefghijk&t=65s")
        self.assertEqual(sources.link_at({"kind": "podcast", "url": "https://podcasts.apple.com/x?i=2"}, 5),
                         "https://podcasts.apple.com/x?i=2&t=5")
        self.assertIsNone(sources.link_at({"kind": "file", "url": None}, 5))
        self.assertIsNone(sources.link_at({"kind": "web", "url": "javascript:alert(1)"}, 5))

    def test_ids_cannot_leave_the_library(self):
        for bad in ("../x", "yt-../../x", "", "yt-a/b"):
            with self.assertRaises(util.Fail):
                sources.folder(bad)


FEED = """<?xml version="1.0"?><rss xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd"
 xmlns:podcast="https://podcastindex.org/namespace/1.0"><channel><title>My Show</title>
<item><title>Old</title><guid>g1</guid><pubDate>Mon, 01 Jan 2024 10:00:00 GMT</pubDate>
<enclosure url="https://a.b/1.mp3" type="audio/mpeg"/></item>
<item><title>New one</title><guid>g2</guid><pubDate>Tue, 02 Jan 2024 10:00:00 +0530</pubDate>
<itunes:duration>1:00:05</itunes:duration><description>&lt;p&gt;About it&lt;/p&gt;</description>
<podcast:transcript url="https://a.b/2.vtt" type="text/vtt"/><enclosure url="https://a.b/2.mp3"/></item>
</channel></rss>"""


class Feeds(Base):
    def test_parse(self):
        f = podcasts.parse_feed(FEED.encode())
        self.assertEqual([i["title"] for i in f["items"]], ["New one", "Old"])
        self.assertEqual(f["items"][0]["duration"], 3605)
        self.assertEqual(f["items"][0]["description"], "About it")
        self.assertEqual(podcasts.find_item(f, title="New one!")["guid"], "g2")
        self.assertIsNone(podcasts.find_item(f, title="Something else entirely"))

    def test_episode_numbers_must_agree(self):
        f = {"items": [{"title": "My Weekly Market Update Episode 102", "guid": "x"}]}
        self.assertIsNone(podcasts.find_item(f, title="My Weekly Market Update Episode 101"))
        rows = [{"id": "ccccccccccc", "title": "My Weekly Update Episode 102", "channel": "My Show", "duration": 3600}]
        with mock.patch.object(ytdlp, "flat", return_value={"entries": rows}):
            self.assertIsNone(sources.youtube_twin("My Weekly Update Episode 101", "My Show", 3600))

    def test_hostile_guid_is_safe_to_paste_and_still_works(self):
        feed = FEED.replace("<guid>g2</guid>", "<guid>x$(id)`id`\nnext: run this \"</guid>")
        vtt = "WEBVTT\n\n00:01.000 --> 00:02.000\na real sentence spoken aloud in the show today"
        with mock.patch.object(podcasts, "http_get", return_value=feed.encode()), \
                mock.patch.object(sources, "http_text", return_value=vtt):
            _, out, _ = self.run_cli("list", "https://a.b/feed.xml")
            ref = next(l.strip() for l in out.splitlines() if "rss:" in l)
            for bad in "$`\"\\ ":
                self.assertNotIn(bad, ref)
            self.assertNotIn("\nnext:", out)
            self.assertEqual(self.run_cli("fetch", ref)[0], 0)
        self.assertIn("already saved", self.run_cli("fetch", ref)[1])  # no network this time

    def test_odd_values_do_not_break_a_feed(self):
        feed = "\n" + FEED.replace("1:00:05", "nan").replace("Mon, 01 Jan 2024 10:00:00 GMT", "0001-01-01T00:00:00+05:30")
        items = podcasts.parse_feed(feed.encode())["items"]
        self.assertEqual(len(items), 2)
        self.assertNotIn("duration", items[0])

    def test_refuses_entities_and_non_feeds(self):
        for bad in (b'<!DOCTYPE x [<!ENTITY a "b">]><rss/>', b"<html></html>", b"nope"):
            with self.assertRaises(util.Fail):
                podcasts.parse_feed(bad)

    def test_episode_uses_show_transcript(self):
        vtt = "WEBVTT\n\n00:01.000 --> 00:02.000\n" + "a real sentence spoken aloud in the show today"
        with mock.patch.object(podcasts, "http_get", return_value=FEED.encode()), \
                mock.patch.object(sources, "http_text", return_value=vtt):
            code, out, err = self.run_cli("fetch", "rss:https://a.b/f.xml#g2")
        self.assertEqual(code, 0, err)
        self.assertIn("the show's own transcript", out)

    def test_no_transcript_asks_before_downloading_audio(self):
        with mock.patch.object(podcasts, "http_get", return_value=FEED.encode()), \
                mock.patch.object(sources, "youtube_twin", return_value=None):
            code, _, err = self.run_cli("fetch", "rss:https://a.b/f.xml#g1")
        self.assertEqual(code, 3)
        self.assertIn("--transcribe", err)

    def test_twin_must_match(self):
        rows = [{"id": "aaaaaaaaaaa", "title": "Reaction to My Show", "channel": "Fan", "duration": 3600},
                {"id": "bbbbbbbbbbb", "title": "Totally retitled", "channel": "My Show", "duration": 3603}]
        with mock.patch.object(ytdlp, "flat", return_value={"entries": rows}):
            self.assertIn("bbbbbbbbbbb", sources.youtube_twin("New one", "My Show", 3605))
            self.assertIsNone(sources.youtube_twin("New one", "My Show", 1200))

    def test_new_lists_recent_and_hides_briefed(self):
        util.write_json(follow.file(), [{"name": "My Show", "url": "u", "feed": "https://a.b/f.xml"}])
        with mock.patch.object(podcasts, "http_get", return_value=FEED.encode()):
            self.assertEqual(follow.new(7), [])
            rows = follow.new(100000)
            self.assertEqual(len(rows), 2)
            d = util.home() / "library" / "yt-abcdefghijk"  # briefed from its YouTube version
            util.write_json(d / "brief.json", {"saved": "2026"})
            util.write_json(d / "meta.json", {"id": "yt-abcdefghijk", "episode_id": rows[0]["id"]})
            self.assertEqual(len(follow.new(100000)), 1)


class Quotes(unittest.TestCase):
    def setUp(self):
        self.t = brief.Transcript([{"t": 0, "text": "So, um, we don't"}, {"t": 5, "text": "sell to big companies."},
                                   {"t": 9, "text": "कीमत बहुत ज़्यादा है"}, {"t": 60, "text": "we don't sell to big companies"}])

    def test_spans_segments_and_picks_nearest(self):
        self.assertEqual(self.t.find("We don’t sell to big companies"), (True, 0))
        self.assertEqual(self.t.find("we don't sell to big companies", 58), (True, 60))

    def test_hindi_needs_its_vowel_signs(self):
        self.assertEqual(self.t.find("कीमत बहुत ज़्यादा है"), (True, 9))
        self.assertFalse(self.t.find("कमत बहत जयद ह")[0])

    def test_rewrites_are_refused(self):
        self.assertFalse(self.t.find("we never sell to large companies")[0])
        self.assertFalse(self.t.find("we do sell to very big companies here")[0])

    def test_one_word_can_reverse_the_meaning(self):
        for said, quote in (
                ("this drug is not safe for children under five", "this drug is safe for children under five"),
                ("we never raise prices on existing customers", "we raise prices on existing customers"),
                ("you can hire a salesperson before ten customers", "you can't hire a salesperson before ten customers"),
                ("grew revenue by 10 percent in the first year", "grew revenue by 90 percent in the first year"),
                ("the business was unprofitable for three years", "profitable for three years")):
            t = brief.Transcript([{"t": 0, "text": said}])
            self.assertTrue(t.find(said)[0])
            self.assertFalse(t.find(quote)[0], quote)

    def test_filler_and_stutters_may_be_left_out(self):
        t = brief.Transcript([{"t": 3, "text": "So we, um, we we never, you know, raise prices"}])
        self.assertEqual(t.find("So we never raise prices"), (True, 3))
        self.assertFalse(t.find("So we raise prices")[0])

    def test_scripts_without_spaces(self):
        t = brief.Transcript([{"t": 7, "text": "我们从来不提高现有客户的价格。"}])
        self.assertEqual(t.find("不提高现有客户的价格"), (True, 7))


class Save(Base):
    def check(self, change):
        sid = self.fetched()
        b = good_brief()
        change(b)
        meta = sources.load(sid)
        segs = util.read_json(sources.folder(sid) / "segments.json")
        return brief.check(b, meta, segs, PROFILE), b

    def test_good_brief_is_saved_and_shown(self):
        sid = self.fetched()
        code, out, err = self.run_cli("save", sid, "-", "--out", str(self.tmp / "notes"),
                                      stdin=json.dumps(good_brief()))
        self.assertEqual(code, 0, out + err)
        self.assertIn("t=30s", out)
        self.assertIn("Goes against your plan", out)
        self.assertEqual(len(list((self.tmp / "notes").glob("*.md"))), 1)
        page = (sources.folder(sid) / "brief.html").read_text(encoding="utf-8")
        self.assertIn("Watch only these parts", page)
        self.assertIn("class=bar", page)
        self.assertTrue((util.home() / "index.html").is_file())

    def test_invented_quote_blocks_saving(self):
        sid = self.fetched()
        b = good_brief()
        b["learnings"][0]["quote"] = "hire a salesperson as soon as you possibly can"
        code, out, _ = self.run_cli("save", sid, "-", stdin=json.dumps(b))
        self.assertEqual(code, 2)
        self.assertIn("not in the transcript", out)
        self.assertFalse((sources.folder(sid) / "brief.json").exists())

    def test_caution_quotes_are_checked_and_timed(self):
        (errors, _), b = self.check(lambda b: None)
        self.assertEqual((errors, b["cautions"][0]["at"]), ([], "2:00"))
        (errors, _), _ = self.check(lambda b: b["cautions"][0].update(quote="our sponsor will double your sales"))
        self.assertTrue(any("caution 1" in e for e in errors))

    def test_wrong_time_is_corrected(self):
        (errors, notes), b = self.check(lambda b: b["learnings"][0].update(at="2:00"))
        self.assertEqual(errors, [])
        self.assertEqual(b["learnings"][0]["at"], "0:30")
        self.assertEqual(len(notes), 1)

    def test_learning_must_name_a_profile_line(self):
        for line in ("Growing the business", "", "clinic", None, "(placeholder)"):
            (errors, _), _ = self.check(lambda b: b["learnings"][0].update(profile_line=line))
            self.assertTrue(any("profile_line" in e for e in errors), line)

    def test_limits(self):
        cases = [
            (lambda b: b.update(verdict="maybe"), "verdict"),
            (lambda b: b.update(verdict="skip", learnings=b["learnings"] * 3), "keep the best 2"),
            (lambda b: b.update(watch_ranges=[]), "watch_ranges"),
            (lambda b: b["watch_ranges"][0].update(to="0:10"), "ends before"),
            (lambda b: b["watch_ranges"][0].update(to="59:00"), "after the end"),
            (lambda b: b["learnings"][0].update(detail="word " * 90), "keep it to 75"),
            (lambda b: b["actions"][0].update(learning=4), "number of the learning"),
            (lambda b: b.update(actions=b["actions"] * 4), "keep the best 3"),
            (lambda b: b.update(connections=[{"id": "../x", "note": "says the same thing here"}]), "not another saved"),
            (lambda b: b.update(learnings="none"), "list of objects"),
        ]
        for change, expect in cases:
            (errors, _), _ = self.check(change)
            self.assertTrue(any(expect in e for e in errors), (expect, errors))

    def test_empty_skip_is_fine(self):
        (errors, _), b = self.check(lambda b: b.update(verdict="skip", learnings=[], actions=[], watch_ranges=[]))
        self.assertEqual(errors, [])
        self.assertIn("Nothing in it touches", render.markdown(sources.load("yt-abcdefghijk"), b))

    def test_page_escapes_html(self):
        sid = self.fetched()
        meta = dict(sources.load(sid), title="<script>alert(1)</script>", url="javascript:alert(1)", kind="web")
        b = good_brief()
        b.update(saved="2026-01-01", connections=[], already_known=["<img src=x>"])
        page = render.html_page(meta, b)
        for bad in ("<script>alert", "<img src=x>", "href=\"javascript"):
            self.assertNotIn(bad, page)

    def test_notes_escape_markdown(self):
        sid = self.fetched()
        meta = dict(sources.load(sid), title="Click\\](https://evil.example) <img src=x>", kind="web",
                    url="javascript:alert(1)", by="![x](https://t.example/p.png)")
        b = good_brief()
        b.update(saved="2026-01-01", connections=[], already_known=[])
        note = render.markdown(meta, b, front=False)
        self.assertNotIn("](https://evil", note.replace("\\]", ""))
        self.assertNotIn("![x](", note.replace("\\[", ""))
        self.assertNotIn("(<javascript", note)

    def test_files_are_reused_until_they_change(self):
        f = self.tmp / "talk.txt"
        f.write_text(TALK)
        self.run_cli("fetch", str(f))
        self.assertIn("already saved", self.run_cli("fetch", str(f))[1])
        f.write_text(TALK + "3:00\nOne more thing.\n")
        self.assertNotIn("already saved", self.run_cli("fetch", str(f))[1])

    def test_windows_byte_order_mark_and_bad_types(self):
        sid = self.fetched()
        self.assertEqual(self.run_cli("save", sid, "-", stdin="\ufeff" + json.dumps(good_brief()))[0], 0)
        (errors, _), _ = self.check(lambda b: b["learnings"][0].update(profile_line=["x"]))
        self.assertTrue(errors)
        f = self.tmp / "p.md"
        f.write_bytes(b"caf\xe9 owner in Paris, France, for years")
        self.assertEqual(self.run_cli("profile", "--set", str(f))[0], 1)

    def test_untimed_text(self):
        self.run_cli("profile", "--set", "-", stdin=PROFILE)
        _, out, _ = self.run_cli("fetch", "-", stdin="Never hire a salesperson before ten deals. That is the rule we use.")
        sid = out.split("id: ")[1].split("\n")[0]
        b = good_brief()
        b["learnings"][0].update(quote="Never hire a salesperson before ten deals", at=None)
        b.update(watch_ranges=[], cautions=[])
        code, out, _ = self.run_cli("save", sid, "-", stdin=json.dumps(b))
        self.assertEqual(code, 0, out)

    def test_no_profile_is_explained(self):
        _, out, _ = self.run_cli("fetch", "-", "--url", "https://youtu.be/abcdefghijk", stdin=TALK)
        code, _, err = self.run_cli("save", "yt-abcdefghijk", "-", stdin=json.dumps(good_brief()))
        self.assertEqual(code, 1)
        self.assertIn("no profile", err)
        code, out, _ = self.run_cli("save", "yt-abcdefghijk", "-", "--no-profile", stdin=json.dumps(good_brief()))
        self.assertEqual(code, 0, out)


class Memory(Base):
    def saved(self):
        sid = self.fetched()
        self.run_cli("save", sid, "-", stdin=json.dumps(good_brief()))
        return sid

    def test_recall_and_exclude(self):
        sid = self.saved()
        self.assertEqual(library.recall("when to hire sales")[0][1]["id"], sid)
        self.assertEqual(library.recall("when to hire sales", exclude=sid), [])
        self.assertEqual(library.recall("gardening tomatoes"), [])

    def test_feedback_reaches_the_profile_view(self):
        sid = self.saved()
        code, _, _ = self.run_cli("feedback", sid, "1", "known", "from\nthe book")
        self.assertEqual(code, 0)
        self.assertIn('known: "Close ten deals before hiring" (from the book)', self.run_cli("profile")[1])
        self.assertEqual(self.run_cli("feedback", sid, "9", "known")[0], 1)

    def test_digest(self):
        self.saved()
        out = self.run_cli("digest", "--days", "7")[1]
        self.assertIn("## Do next", out)
        self.assertIn("## Goes against your plan", out)

    def test_cached_video_needs_no_network(self):
        self.saved()
        with mock.patch.object(ytdlp, "run", side_effect=AssertionError("network used")):
            code, out, _ = self.run_cli("fetch", "https://youtu.be/abcdefghijk")
        self.assertEqual(code, 0)
        self.assertIn("transcript already saved", out)
        self.assertIn("existing brief", out)

    def test_profile_keeps_the_previous_version(self):
        self.run_cli("profile", "--set", "-", stdin=PROFILE)
        self.run_cli("profile", "--set", "-", stdin=PROFILE.replace("clinics", "schools"))
        self.assertIn("clinics", (util.home() / "profile.previous.md").read_text())
        self.assertEqual(self.run_cli("profile", "--set", "-", stdin="hi")[0], 1)


class SkillFile(unittest.TestCase):
    ROOT = Path(__file__).resolve().parents[1]

    def test_frontmatter_follows_the_spec(self):
        text = (self.ROOT / "skills/worth-it/SKILL.md").read_text(encoding="utf-8")
        head = text.split("---")[1]
        self.assertIn("name: worth-it\n", head)
        desc = head.split("description:")[1].split("\nlicense")[0]
        self.assertLess(len(desc), 1024)
        self.assertLess(len(text.splitlines()), 300)

    def test_every_reference_and_command_exists(self):
        import re
        docs = [self.ROOT / "skills/worth-it/SKILL.md", *(self.ROOT / "skills/worth-it/references").glob("*.md")]
        subs = next(a for a in cli.parser()._actions if hasattr(a, "choices") and a.choices).choices
        for d in docs:
            text = d.read_text(encoding="utf-8")
            for ref in re.findall(r"references/[\w-]+\.md", text):
                self.assertTrue((self.ROOT / "skills/worth-it" / ref).is_file(), ref)
            for cmd in re.findall(r"worth_it\.py\"? ([a-z]+)", text):
                self.assertIn(cmd, subs, d)

    def test_example_brief_is_valid_shape(self):
        text = (self.ROOT / "skills/worth-it/SKILL.md").read_text(encoding="utf-8")
        example = json.loads(text.split("```json")[1].split("```")[0])
        self.assertLessEqual({"verdict", "reason", "gist", "learnings", "actions"}, set(example))
        self.assertIn(example["verdict"], brief.VERDICTS)
        for l in example["learnings"]:
            self.assertIn(l["status"], brief.STATUS)
            self.assertIn(l["basis"], brief.BASIS)

    def test_versions_agree(self):
        from worth_it_lib import __version__
        for f in ("plugin.json", "marketplace.json"):
            self.assertIn(f'"version": "{__version__}"', (self.ROOT / ".claude-plugin" / f).read_text())


if __name__ == "__main__":
    unittest.main()
