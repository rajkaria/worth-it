"""Saved briefs as Markdown (for notes apps and chat) and as a page to read."""
import html
import json
import re

from .sources import link_at
from .util import fmt_time, home, one_line, parse_time, read_json, safe_url

VERDICT = {"watch": "Watch it", "skim": "Watch only these parts", "skip": "Skip it"}
STATUS = {"new": "New to you", "reinforces": "Backs up what you think",
          "contradicts": "Goes against your plan"}
BASIS = {"data": "backed by data", "experience": "from experience", "opinion": "opinion",
         "promotion": "they're selling this"}


def secs(at):
    return parse_time(at) if at else None


def esc_md(text):
    """Text from strangers can't add links, images or HTML to a note."""
    return re.sub(r"([\\`*\[\]<>])", r"\\\1", one_line(text))


def web(url):
    return safe_url(url) if url and re.match(r"https?://", url, re.I) else None


def named_link(text, url):
    return f"[{esc_md(text)}](<{web(url)}>)" if web(url) else esc_md(text)


def md_link(meta, at, label=None):
    return named_link(label or at, link_at(meta, secs(at)))


def verdict_line(meta, b):
    total = f" ({fmt_time(meta['duration'])} long)" if meta.get("duration") else ""
    return f"**{VERDICT[b['verdict']]}{total}.** {esc_md(b['reason'])}"


def markdown(meta, b, front=True):
    o = []
    if front:
        o += ["---", f"title: {json.dumps(meta['title'], ensure_ascii=False)}",
              f"by: {json.dumps(meta.get('by') or '', ensure_ascii=False)}",
              f"url: {json.dumps(meta.get('url') or '')}", f"published: {meta.get('published') or ''}",
              f"briefed: {b['saved'][:10]}", f"verdict: {b['verdict']}", f"worth_it_id: {meta['id']}",
              f"tags: {json.dumps(b['tags'], ensure_ascii=False)}", "---", ""]
    o.append("# " + named_link(meta["title"], meta.get("url")))
    if meta.get("by"):
        o.append(esc_md(meta["by"]))
    o += ["", verdict_line(meta, b)]
    for r in b["watch_ranges"]:
        o.append(f"- {md_link(meta, r['from'], r['from'] + '–' + r['to'])}: {esc_md(r['why'])}")
    o += ["", esc_md(b["gist"])]
    if b["learnings"]:
        o += ["", "## What it means for you"]
        for i, l in enumerate(b["learnings"], 1):
            o += ["", f"**{i}. {esc_md(l['title'])}**", esc_md(l["detail"])]
            if l.get("profile_line"):
                o.append(f"- For: {esc_md(l['profile_line'])}")
            when = f" ({md_link(meta, l['at'])})" if l.get("at") else ""
            o.append(f"- “{esc_md(l['quote'])}”{when}")
            o.append(f"- {STATUS[l['status']]}; {BASIS[l['basis']]}")
    else:
        o += ["", "Nothing in it touches what you're working on."]
    if b["actions"]:
        o += ["", "## Do next"] + [f"{i}. {esc_md(a['do'])}" for i, a in enumerate(b["actions"], 1)]
    if b["cautions"]:
        o += ["", "## Take with care"]
        for c in b["cautions"]:
            when = f" ({md_link(meta, c['at'])})" if c.get("at") else ""
            o.append(f"- {esc_md(c['claim'])}{when}: {esc_md(c['issue'])}")
    if b["connections"]:
        o += ["", "## From your library"]
        for c in b["connections"]:
            other = read_json(home() / "library" / c["id"] / "meta.json", {})
            o.append(f"- {named_link(other.get('title', c['id']), other.get('url'))}: {esc_md(c['note'])}")
    if b["already_known"]:
        o += ["", "Left out because you know it: " + esc_md("; ".join(b["already_known"])) + "."]
    o += ["", f"_Read from {meta.get('transcript_source', 'a transcript')}. "
          "Anything shown only on screen was not seen._"]
    if meta.get("note"):
        o.append(f"_{meta['note']}_")
    return "\n".join(o) + "\n"


CSS = """
:root{--bg:#f6f7f4;--card:#fff;--ink:#1d2521;--soft:#5d6a63;--line:#dde2dc;--mark:#e4572e;--new:#1f7a54;--con:#b3341a}
@media(prefers-color-scheme:dark){:root{--bg:#141917;--card:#1c2320;--ink:#e9eeea;--soft:#9daaa2;--line:#2e3833;--mark:#ff7a52;--new:#63c799;--con:#ff8a6b}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.55 ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:44rem;margin:0 auto;padding:2.5rem 1rem 4rem}a{color:inherit;text-decoration-color:var(--mark);text-underline-offset:3px}
h1{font-size:1.75rem;line-height:1.2;margin:0 0 .3rem;text-wrap:balance}h2{font-size:1.15rem;margin:2.4rem 0 .8rem}p{margin:.5rem 0}
.soft{color:var(--soft);font-size:.92rem}.verdict{background:var(--card);border:1px solid var(--line);padding:1.2rem 1.3rem;margin:1.5rem 0;overflow-wrap:anywhere}
.bar{position:relative;height:.9rem;background:var(--line);margin:1rem 0 .3rem;border-radius:3px;overflow:hidden}.bar a{position:absolute;top:0;bottom:0;min-width:5px;background:var(--mark)}
.ends{display:flex;justify-content:space-between;font-variant-numeric:tabular-nums}
.verdict b{font-size:1.2rem}.time{font-variant-numeric:tabular-nums;font-weight:600;white-space:nowrap}
article{padding:1.1rem 0;border-top:1px solid var(--line)}article h3{margin:0 0 .3rem;font-size:1.05rem}
blockquote{margin:.7rem 0;padding-left:.9rem;border-left:3px solid var(--line);color:var(--soft)}
.new{color:var(--new)}.contradicts{color:var(--con)}.new,.contradicts{font-weight:600}li{margin:.35rem 0}ul,ol{padding-left:1.3rem}
"""


def page(title, body):
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            f"<title>{html.escape(title)}</title><style>{CSS}</style></head><body><main>{body}</main></body></html>\n")


def h_link(url, text, cls=""):
    c = f' class="{cls}"' if cls else ""
    if not url or not url.lower().startswith(("http://", "https://")):
        return f"<span{c}>{html.escape(text)}</span>"
    return f'<a{c} href="{html.escape(url, quote=True)}">{html.escape(text)}</a>'


def html_page(meta, b):
    e = html.escape
    at = lambda t, label=None: h_link(link_at(meta, secs(t)), label or t, "time")
    o = [f"<h1>{h_link(meta.get('url'), meta['title'])}</h1>"]
    facts = [x for x in (meta.get("by"), meta.get("published"),
                         fmt_time(meta["duration"]) if meta.get("duration") else None) if x]
    o.append(f"<p class=soft>{e(' · '.join(facts))}</p>")
    o.append(f"<div class=verdict><b>{VERDICT[b['verdict']]}</b><p>{e(b['reason'])}</p>")
    total = meta.get("duration")
    if b["watch_ranges"] and total:
        # The whole running time, with the parts worth playing filled in.
        o.append("<div class=bar>")
        for r in b["watch_ranges"]:
            a, z = secs(r["from"]), min(secs(r["to"]), total)
            href = e(link_at(meta, a) or "#", quote=True)
            o.append(f'<a href="{href}" title="{e(r["from"])} to {e(r["to"])}" '
                     f'style="left:{100 * a / total:.2f}%;width:{100 * (z - a) / total:.2f}%"></a>')
        o.append(f"</div><div class='ends soft'><span>0:00</span><span>{fmt_time(total)}</span></div>")
    if b["watch_ranges"]:
        o.append("<ul>" + "".join(f"<li>{at(r['from'], r['from'] + '–' + r['to'])} {e(r['why'])}</li>"
                                  for r in b["watch_ranges"]) + "</ul>")
    o.append(f"</div><p>{e(b['gist'])}</p>")
    if b["learnings"]:
        o.append("<h2>What it means for you</h2>")
        for i, l in enumerate(b["learnings"], 1):
            o.append(f"<article><h3>{i}. {e(l['title'])}</h3><p>{e(l['detail'])}</p>")
            if l.get("profile_line"):
                o.append(f"<p class=soft>For: {e(l['profile_line'])}</p>")
            o.append(f"<blockquote>“{e(l['quote'])}” {at(l['at']) if l.get('at') else ''}</blockquote>"
                     f"<p class=soft><span class={l['status']}>{STATUS[l['status']]}</span>, "
                     f"{BASIS[l['basis']]}</p></article>")
    else:
        o.append("<p>Nothing in it touches what you're working on.</p>")
    if b["actions"]:
        o.append("<h2>Do next</h2><ol>" + "".join(f"<li>{e(a['do'])}</li>" for a in b["actions"]) + "</ol>")
    if b["cautions"]:
        o.append("<h2>Take with care</h2><ul>" + "".join(
            f"<li>{e(c['claim'])} {at(c['at']) if c.get('at') else ''}<br><span class=soft>{e(c['issue'])}</span></li>"
            for c in b["cautions"]) + "</ul>")
    if b["connections"]:
        o.append("<h2>From your library</h2><ul>")
        for c in b["connections"]:
            title = read_json(home() / "library" / c["id"] / "meta.json", {}).get("title", c["id"])
            o.append(f"<li><a href=\"../{e(c['id'])}/brief.html\">{e(title)}</a>: {e(c['note'])}</li>")
        o.append("</ul>")
    if b["already_known"]:
        o.append(f"<p class=soft>Left out because you know it: {e('; '.join(b['already_known']))}.</p>")
    o.append(f"<p class=soft>Read from {e(meta.get('transcript_source', 'a transcript'))}. "
             "Anything shown only on screen was not seen.</p>")
    if meta.get("note"):
        o.append(f"<p class=soft>{e(meta['note'])}</p>")
    return page(meta["title"], "".join(o))


def index_page(rows):
    e = html.escape
    o = ["<h1>Your library</h1>", f"<p class=soft>{len(rows)} saved</p>"]
    for meta, b in rows:
        o.append(f"<article><h3><a href=\"library/{e(meta['id'])}/brief.html\">{e(meta['title'])}</a></h3>"
                 f"<p class=soft>{e(meta.get('by') or '')} · {VERDICT[b['verdict']]} · {b['saved'][:10]}</p>"
                 f"<p>{e(b['reason'])}</p></article>")
    return page("Worth It library", "".join(o))


def digest(rows, days):
    """The last few days on one sheet: what to do first, then each episode."""
    o = [f"# Your last {days} days", "", f"{len(rows)} episodes read."]
    acts = [(a, m) for m, b in rows for a in b["actions"]]
    if acts:
        o += ["", "## Do next"] + [f"- {esc_md(a['do'])} ({esc_md(m['title'])})" for a, m in acts]
    clash = [(l, m) for m, b in rows for l in b["learnings"] if l["status"] == "contradicts"]
    if clash:
        o += ["", "## Goes against your plan"]
        o += [f"- **{esc_md(l['title'])}** {esc_md(l['detail'])}" + (f" ({md_link(m, l['at'])})" if l.get("at") else "")
              for l, m in clash]
    for v, head in (("watch", "Worth watching"), ("skim", "Watch parts of"), ("skip", "Skipped for you")):
        group = [(m, b) for m, b in rows if b["verdict"] == v]
        if group:
            o += ["", f"## {head}"]
        for m, b in group:
            o.append(f"- {named_link(m['title'], m.get('url'))}: {esc_md(b['reason'])}")
            o += [f"  - {md_link(m, r['from'], r['from'] + '–' + r['to'])}: {esc_md(r['why'])}" for r in b["watch_ranges"]]
    return "\n".join(o) + "\n"
