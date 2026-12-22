"""Everything that goes through yt-dlp."""
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

from .util import Fail


def command():
    if shutil.which("yt-dlp"):
        return ["yt-dlp"]
    if shutil.which("uvx"):
        return ["uvx", "yt-dlp"]
    raise Fail("yt-dlp is not installed, and it is needed for video links.",
               "Install it with 'brew install yt-dlp', 'pipx install yt-dlp' or "
               "'winget install yt-dlp.yt-dlp', or paste the transcript instead.", 4)


def explain(stderr):
    """Map yt-dlp's errors to what the person can do about them."""
    s = stderr.lower()
    table = [
        ("private video", "That video is private.", ""),
        ("members-only", "That video is for channel members only.", ""),
        ("join this channel", "That video is for channel members only.", ""),
        ("confirm your age", "YouTube wants a signed-in, age-checked account for that video.",
         "If you want to use your own browser's sign-in, add --cookies-from-browser chrome."),
        ("not a bot", "YouTube is asking this machine to sign in.",
         "Wait and retry, add --cookies-from-browser chrome to use your own sign-in, or paste the transcript."),
        ("http error 429", "YouTube is limiting requests from this connection.",
         "Wait a few minutes and retry, or paste the transcript."),
        ("video is unavailable", "That video is unavailable (removed, or the link is wrong).", ""),
        ("video unavailable", "That video is unavailable (removed, or blocked in this country).", ""),
        ("unsupported url", "That link is not a video or audio page Worth It can read.",
         "Paste the transcript instead."),
        (" drm", "That site locks its media, so it can't be read.", "Paste the transcript instead."),
        ("requested content is not available", "That video is unavailable.", ""),
    ]
    for key, msg, hint in table:
        if key in s:
            return Fail(msg, hint, 5)
    lines = [l for l in stderr.splitlines() if l.startswith("ERROR")]
    detail = re.sub(r"^ERROR:\s*", "", lines[-1]) if lines else stderr.strip()[-300:]
    return Fail(f"yt-dlp could not read that link: {detail}",
                "If the link opens in a browser, update yt-dlp and retry.", 5)


def run(args, cookies=None, timeout=600, check=True):
    cmd = command() + ["--ignore-config", "--no-warnings", "--no-progress"]
    if cookies:
        cmd += ["--cookies-from-browser", cookies]
    try:
        p = subprocess.run(cmd + args, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        raise Fail("yt-dlp took too long and was stopped.", "Retry on a faster connection.")
    if check and p.returncode:
        raise explain(p.stderr)
    return p


def info(url, cookies=None):
    p = run(["-J", "--no-playlist", "--", url], cookies)
    data = json.loads(p.stdout)
    if data.get("_type") in ("playlist", "multi_video"):
        raise Fail("That link is a playlist or channel, not one video.",
                   "Use 'list' to see what is in it, then fetch the ones you want.")
    if data.get("live_status") in ("is_live", "is_upcoming"):
        raise Fail("That stream is live or hasn't started.", "Try again once it has ended.")
    return data


def pick_track(data, lang=None):
    """Choose one caption track: (key, is_auto, is_translated), or None.

    One track per video on purpose: asking for several at once is what gets
    a connection rate limited.
    """
    manual = {k: v for k, v in (data.get("subtitles") or {}).items() if k != "live_chat" and v}
    auto = {k: v for k, v in (data.get("automatic_captions") or {}).items() if v}
    spoken = data.get("language") or ""
    originals = [k for k in auto if k.endswith("-orig")]
    if not spoken and originals:
        spoken = originals[0][:-5]
    want = lang or spoken
    base = want.split("-")[0].lower()

    def match(tracks):
        if want in tracks:
            return want
        return next((k for k in tracks if base and k.split("-")[0].lower() == base), None)

    key = match(manual)
    if key:
        return key, False, False
    if lang and base != spoken.split("-")[0].lower():
        key = match(auto)
        return (key, True, True) if key else None
    own = [k for k in originals if not base or k.split("-")[0].lower() == base]
    if own:
        return own[0], True, False
    key = match(auto)
    if key:
        return key, True, False
    if not want and manual:
        return ("en" if "en" in manual else sorted(manual)[0]), False, False
    return None


def captions(url, data, track, workdir, cookies=None):
    """Download one track, retrying once. Returns (text, extension) or None."""
    key, is_auto, _ = track
    saved = Path(workdir) / "info.json"
    saved.write_text(json.dumps(data), encoding="utf-8")
    args = ["--skip-download", "--write-auto-subs" if is_auto else "--write-subs",
            "--sub-langs", "^" + re.escape(key) + "$", "--sub-format", "json3/vtt/srt/best",
            "-o", str(Path(workdir) / "cap.%(ext)s")]
    for source in (["--load-info-json", str(saved)], ["--", url]):
        run(args + source, cookies, check=False)
        found = [f for f in Path(workdir).glob("cap.*")
                 if f.suffix in (".json3", ".vtt", ".srt", ".ttml", ".json") and f.stat().st_size]
        if found:
            return found[0].read_text(encoding="utf-8", errors="replace"), found[0].suffix[1:]
        time.sleep(4)
    return None


def audio(url, workdir, cookies=None):
    run(["-f", "ba[abr<=80]/ba/b", "--no-playlist", "-o",
         str(Path(workdir) / "audio.%(ext)s"), "--", url], cookies, timeout=3600)
    found = list(Path(workdir).glob("audio.*"))
    if not found:
        raise Fail("The audio could not be downloaded.")
    return found[0]


def flat(url, limit, cookies=None):
    """A playlist, channel or search as a list of entries, without opening each one."""
    p = run(["-J", "--flat-playlist", "--playlist-end", str(limit), "--", url], cookies)
    return json.loads(p.stdout)
