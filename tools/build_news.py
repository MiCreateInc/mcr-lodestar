#!/usr/bin/env python3
"""Build the News section from the Markdown files in posts/.

Writes news.html, news/<post>.html and feed.xml, and puts the latest posts on
the home page between the <!-- news:start --> and <!-- news:end --> markers in
index.html. The GitHub Pages workflow runs this before every deploy, so the
generated files are never committed.

A post is posts/YYYY-MM-DD-a-few-words.md:
  first line  the title
  next line   optional "Category: News", "Events", "Hiring" or "Research"
  the rest    the post, in simple Markdown (see posts/README.md)

Uses only the Python standard library. Run locally with:
  python3 tools/build_news.py
"""
import html
import re
import shutil
import subprocess
from datetime import date, datetime, timezone
from email.utils import format_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POSTS = ROOT / "posts"
OUT = ROOT / "news"
SITE = "https://micreateinc.github.io/mcr-lodestar/"
HOME_LIMIT = 3
SUMMARY_LEN = 220

# Categories, in the order the News page shows its filters. Words people might
# type on the Category line map to one of these; anything else counts as News.
CATEGORIES = {
    "news": "News", "events": "Events", "hiring": "Hiring", "research": "Research",
}
CATEGORY_WORDS = {
    "news": "news", "announcement": "news", "announcements": "news", "update": "news", "updates": "news",
    "newsletter": "news",
    "event": "events", "events": "events",
    "hiring": "hiring", "job": "hiring", "jobs": "hiring", "role": "hiring", "roles": "hiring",
    "open role": "hiring", "open roles": "hiring", "volunteer": "hiring", "volunteers": "hiring",
    "board": "hiring",
    "research": "research", "legal": "research", "blog": "research",
}
EMPTY = {
    "news": "No news yet.", "events": "No events posted right now.",
    "hiring": "No open roles right now.", "research": "No research posts yet.",
}


def esc(s):
    return html.escape(s, quote=True)


# ---------- a small Markdown renderer (the subset posts/README.md documents) ----------

TOKEN = re.compile(
    r"!\[([^\]]*)\]\(([^)\s]+)\)"            # image
    r"|\[([^\]]+)\]\(([^)\s]+)\)"            # link
    r"|(https?://[^\s<>()]+[^\s<>().,;:!?'\"])"  # bare URL
)
YOUTUBE = re.compile(
    r"^https?://(?:www\.|m\.)?(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|embed/)|youtu\.be/)([\w-]{11})\S*$"
)


def safe_url(u):
    """Allow web, mail and relative links; drop anything like javascript:."""
    if re.match(r"^[a-zA-Z][\w+.-]*:", u) and not u.lower().startswith(("http:", "https:", "mailto:")):
        return "#"
    return u


def is_relative(u):
    return not re.match(r"^([a-zA-Z][\w+.-]*:|#|/)", u)


def emphasis(s):
    s = re.sub(r"\*\*(?!\s)(.+?)(?<!\s)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", s)
    s = re.sub(r"(?<!\w)_(?!\s)(.+?)(?<!\s)_(?!\w)", r"<em>\1</em>", s)
    return s


def inline(raw, prefix):
    out, pos = [], 0
    for m in TOKEN.finditer(raw):
        out.append(emphasis(esc(raw[pos:m.start()])))
        if m.group(2) is not None:                      # image: relative paths live in posts/
            src = safe_url(m.group(2))
            if is_relative(src):
                src = prefix + "posts/" + src
            out.append(f'<img src="{esc(src)}" alt="{esc(m.group(1))}" loading="lazy">')
        elif m.group(4) is not None:                    # link
            href = safe_url(m.group(4))
            if is_relative(href):
                href = prefix + href
            out.append(f'<a href="{esc(href)}">{emphasis(esc(m.group(3)))}</a>')
        else:                                           # bare URL
            out.append(f'<a href="{esc(m.group(5))}">{esc(m.group(5))}</a>')
        pos = m.end()
    out.append(emphasis(esc(raw[pos:])))
    return "".join(out)


def render(md, prefix="", video_title="Video"):
    out, para, quote, lst = [], [], [], None   # lst = [tag, [items]]

    def flush_para():
        if not para:
            return
        if len(para) == 1 and YOUTUBE.match(para[0].strip()):
            vid = YOUTUBE.match(para[0].strip()).group(1)
            out.append(
                f'<div class="video"><iframe src="https://www.youtube-nocookie.com/embed/{vid}" '
                f'title="{esc(video_title)}" loading="lazy" allow="encrypted-media; picture-in-picture" '
                f'allowfullscreen></iframe></div>'
            )
        else:
            parts = []
            for i, line in enumerate(para):
                hard = line.endswith("  ") or line.endswith("\\")
                parts.append(inline(line.rstrip().rstrip("\\"), prefix))
                if i < len(para) - 1:
                    parts.append("<br>" if hard else " ")
            out.append("<p>" + "".join(parts) + "</p>")
        para.clear()

    def flush_quote():
        if quote:
            out.append("<blockquote><p>" + " ".join(inline(q, prefix) for q in quote) + "</p></blockquote>")
            quote.clear()

    def flush_list():
        nonlocal lst
        if lst:
            items = "".join(f"<li>{inline(it, prefix)}</li>" for it in lst[1])
            out.append(f"<{lst[0]}>{items}</{lst[0]}>")
            lst = None

    def flush_all():
        flush_para(); flush_quote(); flush_list()

    for line in md.split("\n"):
        s = line.strip()
        if not s:
            flush_all()
            continue
        if re.fullmatch(r"(-\s*){3,}|(\*\s*){3,}|(_\s*){3,}", s):
            flush_all(); out.append("<hr>"); continue
        m = re.match(r"(button|note)\s*:\s*(.+)$", s, re.I)
        if m:
            kind, rest = m.group(1).lower(), m.group(2).strip()
            link = re.fullmatch(r"\[([^\]]+)\]\(([^)\s]+)\)", rest)
            if kind == "note":
                flush_all()
                out.append(f'<p class="post-note">{inline(rest, prefix)}</p>')
                continue
            if link:                                   # Button: [Text](https://...)
                flush_all()
                href = safe_url(link.group(2))
                if is_relative(href):
                    href = prefix + href
                out.append(f'<p class="post-cta"><a class="btn btn-coral" href="{esc(href)}">{esc(link.group(1))}</a></p>')
                continue
        m = re.match(r"(#{1,6})\s+(.*?)\s*#*$", s)
        if m:
            flush_all()
            level = 2 if len(m.group(1)) <= 2 else min(len(m.group(1)), 4)   # the page title is the only h1
            out.append(f"<h{level}>{inline(m.group(2), prefix)}</h{level}>")
            continue
        m = re.match(r"[-*+]\s+(.*)", s) or re.match(r"\d+[.)]\s+(.*)", s)
        if m:
            tag = "ul" if s[0] in "-*+" else "ol"
            flush_para(); flush_quote()
            if lst and lst[0] != tag:
                flush_list()
            if not lst:
                lst = [tag, []]
            lst[1].append(m.group(1))
            continue
        if s.startswith(">"):
            flush_para(); flush_list()
            quote.append(s.lstrip(">").strip())
            continue
        if lst:                                        # continuation of a list item
            lst[1][-1] += " " + s
            continue
        flush_quote()
        para.append(line.lstrip())
    flush_all()
    return "\n".join(out)


def plain(md_line):
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", md_line)
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"[*_`>#]", "", s)
    return " ".join(s.split())


def summary(body):
    para = []
    for line in body.split("\n"):
        s = line.strip()
        if not s:
            if para:
                break
            continue
        if re.match(r"(#|[-*+]\s|\d+[.)]\s|!\[|https?://\S+$|(-\s*){3,}|(?i:button|note)\s*:|\*\*[^*]{1,40}:\*\*)", s):
            if para:
                break
            continue
        para.append(s)
    text = plain(" ".join(para))
    if len(text) > SUMMARY_LEN:
        text = text[:SUMMARY_LEN].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return text


# ---------- posts ----------

def git_date(path):
    try:
        out = subprocess.run(["git", "log", "-1", "--format=%cs", "--", str(path)],
                             cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
        return date.fromisoformat(out) if out else None
    except (OSError, subprocess.CalledProcessError, ValueError):
        return None


def load_posts():
    posts = []
    if not POSTS.is_dir():
        return posts
    for path in POSTS.iterdir():
        if path.suffix.lower() != ".md" or path.name.lower() == "readme.md" or not path.is_file():
            continue
        lines = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").split("\n")
        first = next((i for i, l in enumerate(lines) if l.strip()), None)
        if first is None:
            print(f"skip {path.name}: empty")
            continue
        title = lines[first].strip().lstrip("#").strip()
        rest = lines[first + 1:]
        cat = "news"
        nxt = next((i for i, l in enumerate(rest) if l.strip()), None)
        if nxt is not None:
            m = re.match(r"\s*(category|type|tag)\s*:\s*(.+?)\s*$", rest[nxt], re.I)
            if m:
                cat = CATEGORY_WORDS.get(m.group(2).lower().strip(" .*_"), "news")
                rest = rest[:nxt] + rest[nxt + 1:]
        body = "\n".join(rest)
        d = None
        m = re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})", path.stem)
        if m:
            try:
                d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except ValueError:
                d = None
        d = d or git_date(path) or date.today()
        slug = re.sub(r"[^a-z0-9]+", "-", path.stem.lower()).strip("-") or "post"
        posts.append({"title": title, "body": body, "date": d, "slug": slug, "cat": cat,
                      "summary": summary(body), "file": path.name})
    posts.sort(key=lambda p: (p["date"], p["slug"]), reverse=True)
    return posts


def nice_date(d):
    return f"{d.strftime('%B')} {d.day}, {d.year}"


# ---------- page shell, taken from about.html so header and footer stay in sync ----------

def shell(title, description, prefix):
    src = (ROOT / "about.html").read_text(encoding="utf-8")
    start = src.index('<main id="main">') + len('<main id="main">')
    end = src.index("</main>")
    top, bottom = src[:start], src[end:]
    top = top.replace(' aria-current="page"', "")
    top = top.replace('<li><a href="news.html">', '<li><a href="news.html" aria-current="page">', 1)
    top = re.sub(r"<title>.*?</title>", f"<title>{esc(title)} | Lodestar Lab</title>", top, flags=re.S)
    for pat in (r'(<meta name="description" content=")[^"]*', r'(<meta property="og:description" content=")[^"]*'):
        top = re.sub(pat, lambda m: m.group(1) + esc(description), top)
    top = re.sub(r'(<meta property="og:title" content=")[^"]*', lambda m: m.group(1) + esc(title) + " | Lodestar Lab", top)
    top = top.replace("</head>", '<link rel="alternate" type="application/rss+xml" title="Lodestar Lab news" href="feed.xml">\n</head>', 1)
    if prefix:
        fix = lambda s: re.sub(r'\b(href|src)="(?!([a-zA-Z][\w+.-]*:|#|/))', rf'\1="{prefix}', s)
        top, bottom = fix(top), fix(bottom)
    return top, bottom


def list_items(posts, prefix, heading):
    rows = []
    for p in posts:
        blurb = f"<p>{esc(p['summary'])}</p>" if p["summary"] else ""
        rows.append(
            f'<li data-cat="{p["cat"]}"><p class="meta"><span class="cat">{CATEGORIES[p["cat"]]}</span>'
            f'<time datetime="{p["date"].isoformat()}">{nice_date(p["date"])}</time></p>'
            f'<div><{heading}><a href="{prefix}news/{p["slug"]}.html">{esc(p["title"])}</a></{heading}>{blurb}</div></li>'
        )
    return '<ol class="newslist">\n' + "\n".join(rows) + "\n</ol>"


def build_index(posts):
    top, bottom = shell("News", "Announcements and updates from Lodestar Lab, MiCreate's volunteer technology lab.", "")
    chips = "".join(
        f'<button class="chip" type="button" data-cat="{k}" aria-pressed="false">{v}</button>' for k, v in CATEGORIES.items()
    )
    empties = "".join(f'<p class="empty" data-empty="{k}" hidden>{v}</p>' for k, v in EMPTY.items())
    body = (
        f'<div class="filters newsfilter" role="group" aria-label="Show posts by category" hidden>'
        f'<button class="chip" type="button" data-cat="all" aria-pressed="true">All</button>{chips}</div>\n'
        + (list_items(posts, "", "h2") if posts else "")
        + f'<p class="empty" data-empty="all"{"" if not posts else " hidden"}>No posts yet. Check back soon.</p>'
        + empties
    )
    main = f"""
<div class="intro">
  <div class="wrap">
    <h1 class="bar">News</h1>
    <p class="lede">Announcements, events, open roles and research from the lab and MiCreate.</p>
  </div>
</div>

<section>
  <div class="wrap">
    {body}
    <p class="note"><a href="feed.xml">Follow with RSS</a></p>
  </div>
</section>
"""
    (ROOT / "news.html").write_text(top + main + bottom, encoding="utf-8")


def build_post(p, newer, older):
    top, bottom = shell(p["title"], p["summary"] or p["title"], "../")
    nav = []
    if older:
        nav.append(f'<a href="{older["slug"]}.html">Older: {esc(older["title"])}</a>')
    if newer:
        nav.append(f'<a href="{newer["slug"]}.html">Newer: {esc(newer["title"])}</a>')
    more = f'<nav class="post-nav" aria-label="More posts">{"".join(nav)}</nav>' if nav else ""
    main = f"""
<div class="intro">
  <div class="wrap">
    <a class="crumb" href="../news.html">News</a>
    <h1 class="bar">{esc(p["title"])}</h1>
    <p class="post-date"><a class="cat" href="../news.html#{p["cat"]}">{CATEGORIES[p["cat"]]}</a><time datetime="{p["date"].isoformat()}">{nice_date(p["date"])}</time></p>
  </div>
</div>

<section>
  <div class="wrap">
    <article class="prose">
{render(p["body"], "../", p["title"])}
    </article>
    {more}
    <p class="note"><a href="../news.html">All news</a></p>
  </div>
</section>
"""
    (OUT / f'{p["slug"]}.html').write_text(top + main + bottom, encoding="utf-8")


def build_feed(posts):
    items = []
    for p in posts[:20]:
        url = f'{SITE}news/{p["slug"]}.html'
        when = format_datetime(datetime(p["date"].year, p["date"].month, p["date"].day, 12, tzinfo=timezone.utc))
        items.append(
            f"<item><title>{esc(p['title'])}</title><link>{url}</link><guid>{url}</guid>"
            f"<pubDate>{when}</pubDate><category>{CATEGORIES[p['cat']]}</category>"
            f"<description>{esc(p['summary'])}</description></item>"
        )
    feed = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
<channel>
<title>Lodestar Lab news</title>
<link>{SITE}news.html</link>
<description>Announcements and updates from Lodestar Lab, MiCreate's volunteer technology lab.</description>
<language>en-us</language>
<atom:link href="{SITE}feed.xml" rel="self" type="application/rss+xml"/>
{chr(10).join(items)}
</channel>
</rss>
"""
    (ROOT / "feed.xml").write_text(feed, encoding="utf-8")


def build_home(posts):
    path = ROOT / "index.html"
    src = path.read_text(encoding="utf-8")
    pat = re.compile(r"(<!-- news:start -->).*?(<!-- news:end -->)", re.S)
    if not pat.search(src):
        print("index.html has no news markers; home page left as is")
        return
    block = ""
    if posts:
        block = f"""
<section class="news-home">
  <div class="wrap">
    <div class="news-head"><h2 class="bar">Latest news</h2><a class="more" href="news.html">All news</a></div>
    {list_items(posts[:HOME_LIMIT], "", "h3")}
  </div>
</section>
"""
    path.write_text(pat.sub(lambda m: m.group(1) + block + m.group(2), src), encoding="utf-8")


def main():
    posts = load_posts()
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    for i, p in enumerate(posts):
        build_post(p, posts[i - 1] if i > 0 else None, posts[i + 1] if i + 1 < len(posts) else None)
    build_index(posts)
    build_feed(posts)
    build_home(posts)
    print(f"built {len(posts)} post(s): " + ", ".join(p["file"] for p in posts))


if __name__ == "__main__":
    main()
