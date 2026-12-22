"""Paths, HTTP, time and text helpers shared by every module."""
import hashlib
import html
import http.client
import math
import json
import os
import re
import ssl
import tempfile
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

MAX_DOWNLOAD = 60 * 1024 * 1024
USER_AGENT = "Mozilla/5.0 (compatible; worth-it/1.0)"


class Fail(Exception):
    """An expected problem. `hint` says what to do next; `code` is the exit code."""

    def __init__(self, message, hint="", code=1):
        super().__init__(message)
        self.hint = hint
        self.code = code


def home():
    return Path(os.environ.get("WORTH_IT_HOME") or Path.home() / ".worth-it").expanduser()


def write_text(path, text):
    """Write atomically, so an interrupted run never leaves half a file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def write_json(path, value):
    write_text(path, json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return default
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise Fail(f"{path} is not valid JSON: {e}")


class _Retry(Exception):
    pass


def read_text(path):
    try:
        return Path(path).read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise Fail(f"{Path(path).name} is not a UTF-8 text file.", "Save it as UTF-8 and retry.")


def safe_url(url):
    """Percent-encode anything a URL, a shell or Markdown could trip over."""
    return urllib.parse.quote(url.strip(), safe=":/?#[]@&=+,;%~()*'")


def http_get(url, limit=MAX_DOWNLOAD):
    """GET with two retries for hiccups. Refuses anything but http and https."""
    for wait in (1, 4):
        try:
            return _get(url, limit, last=False)
        except _Retry:
            time.sleep(wait)
    return _get(url, limit, last=True)


def _get(url, limit, last):
    if not re.match(r"https?://", url, re.I):
        raise Fail(f"Only http and https links are supported: {url}")
    try:
        req = urllib.request.Request(safe_url(url), headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read(limit + 1)
            size = r.headers.get("Content-Length") or ""
            if size.isdigit() and len(data) < min(int(size), limit):
                raise http.client.IncompleteRead(data)
    except urllib.error.HTTPError as e:
        if not last and (e.code == 429 or e.code >= 500):
            raise _Retry
        raise Fail(f"{url} answered HTTP {e.code}.")
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
        if isinstance(getattr(e, "reason", None), ssl.SSLError):
            raise Fail(f"Could not verify the certificate for {url}.",
                       "On python.org builds for Mac, run 'Install Certificates.command' once.")
        if not last:
            raise _Retry
        raise Fail(f"Could not reach {url}: {getattr(e, 'reason', e)}",
                   "If this machine has no internet access, paste the transcript instead.")
    if len(data) > limit:
        raise Fail(f"{url} is larger than {limit // 1024 // 1024} MB.")
    return data


def http_text(url):
    return http_get(url).decode("utf-8", "replace")


def short_hash(text, n=10):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:n]


def one_line(text):
    """Strangers' titles and names, with line breaks and control characters removed."""
    text = "".join(c if unicodedata.category(c) not in ("Cc", "Cf") or c == "\u200d" else " "
                   for c in text or "")
    return " ".join(text.split())


def clean(text):
    """One line, no HTML tags, entities decoded."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", text or ""))
    return one_line(text)


def fmt_time(seconds):
    s = max(0, int(seconds))
    h, m, s = s // 3600, s // 60 % 60, s % 60
    return f"{h}:{m:02}:{s:02}" if h else f"{m}:{s:02}"


def parse_time(value):
    """Accept 754, '754', '12:34', '1:02:03' and '01:02:03,500'."""
    if isinstance(value, bool) or value is None:
        raise ValueError(f"not a time: {value!r}")
    if isinstance(value, (int, float)):
        value = str(value)
    parts = value.strip().strip("[]").replace(",", ".").split(":")
    if not 1 <= len(parts) <= 3:
        raise ValueError(f"not a time: {value!r}")
    total = 0.0
    for p in parts:
        total = total * 60 + float(p)
    if not math.isfinite(total) or total < 0:
        raise ValueError(f"not a time: {value!r}")
    return total


def _keep(ch):
    # Letters, numbers and combining marks. \w alone drops Indic vowel signs.
    return unicodedata.category(ch)[0] in "LNM"


def squeeze(text):
    """Lowercase letters, marks and digits only, so punctuation never matters."""
    return "".join(c for c in unicodedata.normalize("NFKC", text).lower() if _keep(c))


def words(text):
    text = unicodedata.normalize("NFKC", text).lower().replace("'", "").replace("’", "")
    return "".join(c if _keep(c) else " " for c in text).split()
