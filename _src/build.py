#!/usr/bin/env python3
"""Static generator for harrishan.github.io.

Sources:  _src/posts/*.html  (JSON header in a leading HTML comment + HTML fragment body)
          _src/site.json     (profile, eras, links)
Outputs:  index.html, archives/, tags/, categories/, aboutme/, project/, <yyyy>/<mm>/<dd>/<slug>/, atom.xml

Run:  python3 -I _src/build.py      (from the repo root or anywhere)
"""
import html
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "_src"
SITE = json.loads((SRC / "site.json").read_text())
CSS_VER = SITE["css_version"]
BASE_URL = SITE["base_url"].rstrip("/")

FAVICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E"
           "%3Crect width='64' height='64' rx='12' fill='%231d1d1b'/%3E%3Cpath d='M18 17v30M46 17v30M18 32h28' "
           "stroke='%23f2eee6' stroke-width='7'/%3E%3Ccircle cx='47' cy='17' r='6' fill='%23c84a32'/%3E%3C/svg%3E")

esc = html.escape


# ---------------------------------------------------------------- posts
def load_posts():
    posts = []
    for f in sorted((SRC / "posts").glob("*.html")):
        raw = f.read_text()
        m = re.match(r"\s*<!--\s*(\{.*?\})\s*-->\s*(.*)\Z", raw, re.S)
        if not m:
            raise SystemExit(f"bad header: {f}")
        meta = json.loads(m.group(1))
        meta["body"] = highlight_all(m.group(2).strip())
        d = datetime.strptime(meta["date"], "%Y-%m-%d")
        meta["dt"] = d
        if meta.get("legacy_path"):
            meta["path"] = "/" + meta["legacy_path"].strip("/") + "/"
        else:
            meta["path"] = f"/{d:%Y/%m/%d}/{meta['slug']}/"
        meta["era"] = era_of(meta["date"])
        meta["minutes"] = max(1, round(len(re.sub(r"<[^>]+>", "", meta["body"])) / 450))
        posts.append(meta)
    posts.sort(key=lambda p: p["date"], reverse=True)
    return posts


def era_of(date):
    for e in SITE["eras"]:
        if e["from"] <= date[:7] <= (e["to"] or "9999-12"):
            return e
    # gap months (e.g. between two jobs) fall to the most recent earlier era
    earlier = [e for e in SITE["eras"] if e["from"] <= date[:7]]
    return max(earlier, key=lambda e: e["from"]) if earlier else SITE["eras"][-1]


# ---------------------------------------------------------------- tiny syntax highlighter
KEYWORDS = {
    "swift": "import class struct enum protocol extension func var let if else guard return for in while switch case default break continue where self Self init deinit throws throw try catch async await actor some any static private fileprivate internal public open final override mutating inout weak unowned lazy nil true false defer do repeat as is typealias associatedtype get set willSet didSet subscript convenience required @MainActor @Published @State @StateObject @ObservedObject @EnvironmentObject @Binding @escaping @objc",
    "objc": "@interface @implementation @end @property @protocol @class @selector @synthesize @dynamic nonatomic atomic strong weak copy assign readonly readwrite nullable nonnull NS_ASSUME_NONNULL_BEGIN NS_ASSUME_NONNULL_END NS_SWIFT_NAME instancetype id self super return if else for while switch case break void YES NO nil NULL static const typedef struct enum import #import #include",
    "dart": "import class extends implements with mixin abstract final const var late required void return if else for in while switch case default break continue async await yield Future Stream this super new null true false dynamic static get set factory try catch throw on",
    "java": "package import class interface enum extends implements public private protected static final abstract synchronized volatile transient void return if else for while do switch case default break continue new this super null true false try catch finally throw throws var record instanceof",
    "kotlin": "package import class interface object data sealed fun val var return if else for while when in is as null true false try catch finally throw override private public internal suspend",
    "typescript": "import export from const let var function return if else for of in while switch case default break continue new this null undefined true false async await try catch throw class extends interface type as typeof",
    "solidity": "pragma solidity contract interface library function modifier event emit error revert require returns return if else for while public private internal external view pure payable memory storage calldata mapping struct enum address bool string bytes bytes32 uint256 uint128 uint64 uint48 uint8 int256 immutable constant override virtual new delete this msg block abi using is unchecked",
    "bash": "if then else fi for do done in case esac function export echo return local set",
    "ruby": "def end do if else elsif unless return lane platform require module class true false nil",
    "yaml": "",
}
TOKEN = re.compile(
    r"(?P<c>//[^\n]*|/\*.*?\*/|#(?![a-z]*import|include)[^\n]*)"
    r"|(?P<s>\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*')"
    r"|(?P<n>\b0x[0-9a-fA-F]+\b|\b\d+(?:\.\d+)?\b)"
    r"|(?P<w>[@#]?[A-Za-z_][A-Za-z0-9_]*)",
    re.S,
)
HASH_COMMENT = {"bash", "ruby", "yaml"}


def highlight(code, lang):
    text = html.unescape(code)
    kws = set(KEYWORDS.get(lang, "").split())
    out, pos = [], 0
    for m in TOKEN.finditer(text):
        out.append(esc(text[pos:m.start()], quote=False))
        tok = m.group(0)
        kind = m.lastgroup
        if kind == "c" and tok.startswith("#") and lang not in HASH_COMMENT:
            kind = "w"
        if kind == "c":
            out.append(f'<span class="tk-c">{esc(tok, quote=False)}</span>')
        elif kind == "s":
            out.append(f'<span class="tk-s">{esc(tok, quote=False)}</span>')
        elif kind == "n":
            out.append(f'<span class="tk-n">{esc(tok, quote=False)}</span>')
        elif tok in kws:
            out.append(f'<span class="tk-k">{esc(tok, quote=False)}</span>')
        elif tok[:1].isupper() and lang != "yaml":
            out.append(f'<span class="tk-t">{esc(tok, quote=False)}</span>')
        else:
            out.append(esc(tok, quote=False))
        pos = m.end()
    out.append(esc(text[pos:], quote=False))
    return "".join(out)


def highlight_all(body):
    def rep(m):
        lang = m.group(1) or ""
        code = m.group(2)
        label = f'<span class="code-lang">{esc(lang)}</span>' if lang else ""
        return f'<pre class="code">{label}<code class="language-{esc(lang)}">{highlight(code, lang)}</code></pre>'
    return re.sub(r'<pre><code(?: class="language-([a-z0-9+-]*)")?>(.*?)</code></pre>', rep, body, flags=re.S)


# ---------------------------------------------------------------- layout
def nav(current):
    items = [("/", "首页", "home"), ("/archives/", "文章", "archives"), ("/aboutme/", "经历", "about")]
    links = "".join(
        f'<a{" class=\"is-current\" aria-current=\"page\"" if key == current else ""} href="{href}">{label}</a>'
        for href, label, key in items
    )
    return links + '<a href="https://github.com/HarrisHan" target="_blank" rel="noreferrer">GitHub ↗</a>'


def social_links():
    out = []
    for s in SITE["social"]:
        ext = s["url"].startswith("http")
        attrs = ' target="_blank" rel="noreferrer me"' if ext else ""
        out.append(f'<a href="{esc(s["url"])}"{attrs}>{esc(s["label"])}{" ↗" if ext else ""}</a>')
    return "".join(out)


def page(title, body, current="", description=None, body_class="", canonical="/", extra_head=""):
    full_title = f"{title} — Harris Han" if title else "Harris Han — 工程笔记"
    desc = description or SITE["description"]
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(full_title)}</title>
  <meta name="description" content="{esc(desc)}">
  <meta name="author" content="Harris Han">
  <link rel="canonical" href="{BASE_URL}{esc(canonical)}">
  <meta property="og:site_name" content="Harris Han">
  <meta property="og:title" content="{esc(title or 'Harris Han — 工程笔记')}">
  <meta property="og:description" content="{esc(desc)}">
  <meta property="og:url" content="{BASE_URL}{esc(canonical)}">
  <link rel="icon" type="image/svg+xml" href="{FAVICON}">
  <link rel="alternate" type="application/atom+xml" title="Harris Han" href="/atom.xml">
  <link rel="stylesheet" href="/css/style.css?v={CSS_VER}">{extra_head}
</head>
<body class="{body_class}">
  <a class="skip-link" href="#main">跳到正文</a>
  <header class="masthead">
    <a class="wordmark" href="/" aria-label="Harris Han 首页">Harris Han<span class="wordmark-mark">.</span></a>
    <nav class="primary-nav" aria-label="主导航">{nav(current)}</nav>
  </header>
  <main id="main" class="shell">
{body}
  </main>
  <footer class="site-foot">
    <p class="site-foot-name">Harris Han</p>
    <p class="site-foot-tag">{esc(SITE["footer_tagline"])}</p>
    <nav class="site-foot-links" aria-label="联系方式">{social_links()}<a href="/atom.xml">RSS</a></nav>
  </footer>
</body>
</html>
"""


def tags_html(tags):
    return "".join(f'<a class="tag" href="/tags/#{esc(t)}">{esc(t)}</a>' for t in tags)


def note_row(p, show_era=False):
    era = f'<span class="note-era">{esc(p["era"]["company"])}</span>' if show_era else ""
    return f"""      <a class="note" href="{esc(p['path'])}">
        <time datetime="{p['date']}">{p['dt']:%Y.%m.%d}</time>
        <div>
          <h3>{esc(p['title'])}</h3>
          <p>{esc(p['summary'])}</p>
          <p class="note-meta">{era}{''.join(f'<span>{esc(t)}</span>' for t in p['tags'])}</p>
        </div>
        <span class="note-arrow" aria-hidden="true">↗</span>
      </a>"""


def era_posts(posts, era):
    return [p for p in posts if p["era"]["key"] == era["key"]]


def years(e):
    a = e["from"][:4]
    b = e["to"][:4] if e["to"] else "至今"
    return a if a == b else f"{a} — {b}"


# ---------------------------------------------------------------- pages
def build_home(posts):
    recent = "\n".join(note_row(p, show_era=True) for p in posts[:6])
    timeline = []
    for i, e in enumerate(SITE["eras"]):
        ps = era_posts(posts, e)
        first = ps[0] if ps else None
        timeline.append(f"""        <li class="era">
          <a href="/archives/#{e['key']}">
            <span class="era-years">{years(e)}</span>
            <span class="era-company">{esc(e['company'])}</span>
            <span class="era-role">{esc(e['role'])}</span>
            <span class="era-focus">{esc(e['focus'])}</span>
            <span class="era-count">{len(ps)} 篇</span>
          </a>
        </li>""")
    practice = "\n".join(f"""        <article>
          <p class="practice-index">{chr(65 + i)}</p>
          <h3>{esc(x['title'])}</h3>
          <p>{esc(x['text'])}</p>
        </article>""" for i, x in enumerate(SITE["now"]))
    body = f"""    <section class="intro" aria-labelledby="intro-title">
      <p class="eyebrow">{esc(SITE['eyebrow'])}</p>
      <h1 id="intro-title">写代码，也写下<br>代码背后的判断。</h1>
      <div class="intro-copy">
        <p>{esc(SITE['intro'])}</p>
        <p class="availability">{esc(SITE['stack'])}</p>
      </div>
    </section>

    <section class="block" aria-labelledby="notes-title">
      <div class="section-heading">
        <p class="section-number">01</p>
        <h2 id="notes-title">最近文章</h2>
        <a href="/archives/">全部 {len(posts)} 篇</a>
      </div>
      <div class="note-list">
{recent}
      </div>
    </section>

    <section class="block" aria-labelledby="eras-title">
      <div class="section-heading">
        <p class="section-number">02</p>
        <h2 id="eras-title">按经历读</h2>
        <a href="/aboutme/">完整经历</a>
      </div>
      <ol class="era-list">
{chr(10).join(timeline)}
      </ol>
    </section>

    <section class="block block-last" aria-labelledby="practice-title">
      <div class="section-heading">
        <p class="section-number">03</p>
        <h2 id="practice-title">现在关注</h2>
      </div>
      <div class="practice-grid">
{practice}
      </div>
    </section>"""
    write("index.html", page("", body, "home", body_class="home-page", canonical="/"))


def build_archives(posts):
    groups = []
    for e in SITE["eras"]:
        ps = era_posts(posts, e)
        if not ps:
            continue
        rows = "\n".join(note_row(p) for p in ps)
        groups.append(f"""    <section class="era-group" id="{e['key']}" aria-labelledby="h-{e['key']}">
      <header class="era-head">
        <p class="era-years">{years(e)}</p>
        <h2 id="h-{e['key']}">{esc(e['company'])}</h2>
        <p class="era-role">{esc(e['role'])} · {esc(e['focus'])}</p>
      </header>
      <div class="note-list">
{rows}
      </div>
    </section>""")
    jump = "".join(f'<a href="#{e["key"]}">{years(e)} · {esc(e["company"])}</a>' for e in SITE["eras"] if era_posts(posts, e))
    body = f"""    <section class="page-head">
      <p class="eyebrow">Archive · {len(posts)} 篇</p>
      <h1>文章</h1>
      <p class="page-dek">按工作经历分段，从最近往回排。每一段写的，基本就是那几年手上在解决的问题。</p>
      <nav class="jump" aria-label="按经历跳转">{jump}</nav>
    </section>
{chr(10).join(groups)}"""
    write("archives/index.html", page("文章", body, "archives", canonical="/archives/"))

    # year / month archives (keeps old Hexo URLs alive)
    by_year = {}
    for p in posts:
        by_year.setdefault(p["dt"].year, []).append(p)
    for y, ps in by_year.items():
        archive_list(f"archives/{y}/index.html", f"{y} 年", ps)
        by_month = {}
        for p in ps:
            by_month.setdefault(p["dt"].month, []).append(p)
        for mth, mps in by_month.items():
            archive_list(f"archives/{y}/{mth:02d}/index.html", f"{y} 年 {mth} 月", mps)


def archive_list(path, title, ps):
    rows = "\n".join(note_row(p, show_era=True) for p in ps)
    body = f"""    <section class="page-head">
      <p class="eyebrow"><a href="/archives/">← 全部文章</a></p>
      <h1>{esc(title)}</h1>
    </section>
    <section class="era-group">
      <div class="note-list">
{rows}
      </div>
    </section>"""
    write(path, page(title, body, "archives", canonical="/" + path.replace("index.html", "")))


def build_tags(posts):
    tags = {}
    for p in posts:
        for t in p["tags"]:
            tags.setdefault(t, []).append(p)
    order = sorted(tags.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    cloud = "".join(f'<a class="tag" href="#{esc(t)}">{esc(t)} <span>{len(ps)}</span></a>' for t, ps in order)
    sections = "\n".join(f"""    <section class="era-group" id="{esc(t)}">
      <header class="era-head"><h2>{esc(t)}</h2><p class="era-role">{len(ps)} 篇</p></header>
      <div class="note-list">
{chr(10).join(note_row(p, show_era=True) for p in ps)}
      </div>
    </section>""" for t, ps in order)
    body = f"""    <section class="page-head">
      <p class="eyebrow">Tags</p>
      <h1>标签</h1>
      <nav class="tag-cloud" aria-label="标签">{cloud}</nav>
    </section>
{sections}"""
    write("tags/index.html", page("标签", body, "archives", canonical="/tags/"))
    write("categories/index.html", redirect("/archives/"))


def build_posts(posts):
    # oldest → newest for prev/next
    chron = list(reversed(posts))
    for i, p in enumerate(chron):
        prev_p = chron[i - 1] if i > 0 else None
        next_p = chron[i + 1] if i + 1 < len(chron) else None
        pager = '<nav class="pager" aria-label="上一篇 / 下一篇">'
        pager += (f'<a class="pager-prev" href="{esc(prev_p["path"])}"><span>← 更早</span>{esc(prev_p["title"])}</a>'
                  if prev_p else "<span></span>")
        pager += (f'<a class="pager-next" href="{esc(next_p["path"])}"><span>更新 →</span>{esc(next_p["title"])}</a>'
                  if next_p else "<span></span>")
        pager += "</nav>"
        e = p["era"]
        body = f"""    <article class="post">
      <header class="post-head">
        <p class="post-meta"><time datetime="{p['date']}">{p['dt']:%Y.%m.%d}</time><span>·</span><a href="/archives/#{e['key']}">{esc(e['company'])} 时期</a><span>·</span>约 {p['minutes']} 分钟</p>
        <h1>{esc(p['title'])}</h1>
        <p class="post-dek">{esc(p['summary'])}</p>
        <p class="post-tags">{tags_html(p['tags'])}</p>
      </header>
      <div class="prose">
{p['body']}
      </div>
    </article>
    {pager}"""
        out = p["path"].strip("/") + "/index.html"
        write(out, page(p["title"], body, "archives", description=p["summary"], body_class="post-page",
                        canonical=p["path"],
                        extra_head=f'\n  <meta property="og:type" content="article">\n  <meta property="article:published_time" content="{p["date"]}">'))


def build_about(posts):
    rows = []
    for e in SITE["eras"]:
        ps = era_posts(posts, e)
        bullets = "".join(f"<li>{esc(b)}</li>" for b in e["bullets"])
        links = "".join(f'<li><a href="{esc(p["path"])}">{esc(p["title"])}</a></li>' for p in ps)
        writing = f'<div class="cv-writing"><p>这段时期写的</p><ul>{links}</ul></div>' if ps else ""
        end = e["to"].replace("-", ".") if e["to"] else "至今"
        rows.append(f"""      <li class="cv-item" id="{e['key']}">
        <p class="cv-when">{e['from'].replace('-', '.')} — {end}</p>
        <div>
          <h3>{esc(e['company'])}</h3>
          <p class="cv-role">{esc(e['role'])}</p>
          <ul class="cv-bullets">{bullets}</ul>
          {writing}
        </div>
      </li>""")
    edu = SITE["education"]
    projects = "\n".join(f"""        <li>
          <h3>{esc(x['name'])}</h3>
          <p>{esc(x['text'])}</p>
        </li>""" for x in SITE["early_projects"])
    contacts = "".join(
        f'<li><span>{esc(s["label"])}</span><a href="{esc(s["url"])}"'
        f'{" target=\"_blank\" rel=\"noreferrer me\"" if s["url"].startswith("http") else ""}>{esc(s["display"])}</a></li>'
        for s in SITE["social"])
    body = f"""    <section class="page-head">
      <p class="eyebrow">About</p>
      <h1>Harris Han</h1>
      <p class="page-dek">{esc(SITE['about_lead'])}</p>
    </section>

    <section class="block" aria-labelledby="cv-title">
      <div class="section-heading">
        <p class="section-number">01</p>
        <h2 id="cv-title">工作经历</h2>
      </div>
      <ol class="cv">
{chr(10).join(rows)}
      </ol>
    </section>

    <section class="block" aria-labelledby="edu-title">
      <div class="section-heading">
        <p class="section-number">02</p>
        <h2 id="edu-title">教育</h2>
      </div>
      <ol class="cv">
      <li class="cv-item">
        <p class="cv-when">{esc(edu['when'])}</p>
        <div><h3>{esc(edu['school'])}</h3><p class="cv-role">{esc(edu['degree'])}</p></div>
      </li>
      </ol>
    </section>

    <section class="block" id="projects" aria-labelledby="proj-title">
      <div class="section-heading">
        <p class="section-number">03</p>
        <h2 id="proj-title">早期作品</h2>
      </div>
      <ul class="project-list">
{projects}
      </ul>
    </section>

    <section class="block block-last" aria-labelledby="contact-title">
      <div class="section-heading">
        <p class="section-number">04</p>
        <h2 id="contact-title">联系</h2>
      </div>
      <ul class="contact-list">{contacts}</ul>
      <blockquote class="motto">{esc(SITE['motto'])}</blockquote>
    </section>"""
    write("aboutme/index.html", page("经历", body, "about", description=SITE["about_lead"], canonical="/aboutme/"))
    write("project/index.html", redirect("/aboutme/#projects"))


def redirect(to):
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>Harris Han</title>
<meta http-equiv="refresh" content="0; url={to}"><link rel="canonical" href="{BASE_URL}{to}">
<meta name="robots" content="noindex"></head>
<body><p><a href="{to}">跳转中…</a></p></body></html>
"""


def build_feed(posts):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    entries = []
    for p in posts[:20]:
        url = BASE_URL + p["path"]
        entries.append(f"""  <entry>
    <title>{esc(p['title'])}</title>
    <link href="{esc(url)}"/>
    <id>{esc(url)}</id>
    <published>{p['date']}T00:00:00Z</published>
    <updated>{p['date']}T00:00:00Z</updated>
    <summary>{esc(p['summary'])}</summary>
    <content type="html">{esc(p['body'])}</content>
  </entry>""")
    feed = f"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>Harris Han</title>
  <subtitle>{esc(SITE['description'])}</subtitle>
  <link href="{BASE_URL}/atom.xml" rel="self"/>
  <link href="{BASE_URL}/"/>
  <id>{BASE_URL}/</id>
  <updated>{now}</updated>
  <author><name>Harris Han</name></author>
{chr(10).join(entries)}
</feed>
"""
    write("atom.xml", feed)


def write(rel, text):
    out = ROOT / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)


def clean_generated():
    """Remove previously generated post dirs and archive pages so deleted/renamed posts don't linger."""
    for d in ROOT.iterdir():
        if d.is_dir() and re.fullmatch(r"\d{4}", d.name):
            shutil.rmtree(d)
    arch = ROOT / "archives"
    if arch.exists():
        for d in arch.iterdir():
            if d.is_dir():
                shutil.rmtree(d)


def main():
    posts = load_posts()
    clean_generated()
    build_home(posts)
    build_archives(posts)
    build_tags(posts)
    build_posts(posts)
    build_about(posts)
    build_feed(posts)
    print(f"built {len(posts)} posts")
    for e in SITE["eras"]:
        print(f"  {years(e):<12} {e['company']:<16} {len(era_posts(posts, e))}")


if __name__ == "__main__":
    main()
