#!/usr/bin/env python3
"""某一般路过的灵质空间：一个零依赖的个人文章、说说与影像站点生成器。

用法：
    python site.py build
    python site.py preview --port 4173
"""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import threading
import urllib.request
import webbrowser
from collections import Counter
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, urljoin


ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
ASSETS = ROOT / "assets"
DIST = ROOT / "dist"

esc = lambda value: html.escape(str(value), quote=True)

THEME_INIT = """<script>
(function () {
  try {
    var saved = localStorage.getItem('shiguang-theme');
    var prefersDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
    document.documentElement.setAttribute('data-theme', saved || (prefersDark ? 'dark' : 'light'));
  } catch (error) {
    document.documentElement.setAttribute('data-theme', 'light');
  }
})();
</script>"""


# ---------------------------------------------------------------------------
# 数据读取与 Markdown
# ---------------------------------------------------------------------------


def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise SystemExit(f"找不到文件：{path}")
    except json.JSONDecodeError as exc:
        raise SystemExit(f"JSON 格式有误：{path}（第 {exc.lineno} 行）")


def parse_scalar(raw: str):
    raw = raw.strip()
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in "\"'":
        return raw[1:-1]
    if raw.startswith("[") and raw.endswith("]"):
        body = raw[1:-1].strip()
        if not body:
            return []
        return [item.strip().strip("\"'") for item in body.split(",") if item.strip()]
    lowered = raw.lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    return raw


def parse_front_matter(text: str):
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if not text.startswith("---\n"):
        return {}, text.strip()
    lines = text.split("\n")
    end = None
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            end = index
            break
    if end is None:
        raise ValueError("front matter 缺少结束的 ---")
    meta = {}
    for line in lines[1:end]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            raise ValueError(f"front matter 行缺少冒号：{line}")
        key, value = line.split(":", 1)
        meta[key.strip()] = parse_scalar(value)
    return meta, "\n".join(lines[end + 1 :]).strip()


def build_url(raw: str, prefix: str = "", image: bool = False) -> str:
    url = html.unescape(raw.strip())
    if re.match(r"^(?:javascript|vbscript|data):", url, re.I):
        return "#"
    if url.startswith("images/"):
        return prefix + "assets/" + url
    if url.startswith("assets/"):
        return prefix + url
    if url.startswith(
        (
            "index.html",
            "archive.html",
            "notes.html",
            "gallery.html",
            "world.html",
            "world/",
            "about.html",
            "feed.xml",
        )
    ):
        return prefix + url
    return url


def render_inline(text: str, prefix: str = "") -> str:
    """渲染常用行内 Markdown，先转义再处理，避免内容注入。"""
    tokens: list[str] = []

    def keep(fragment: str) -> str:
        tokens.append(fragment)
        return f"\u0000{len(tokens) - 1}\u0000"

    out = html.escape(text, quote=False)
    out = re.sub(
        r"`([^`\n]+)`",
        lambda match: keep(f"<code>{match.group(1)}</code>"),
        out,
    )
    out = re.sub(
        r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)",
        lambda match: keep(
            '<img src="{}" alt="{}" loading="lazy">'.format(
                esc(build_url(match.group(2), prefix, image=True)),
                esc(html.unescape(match.group(1))),
            )
        ),
        out,
    )

    def link_tag(match: re.Match) -> str:
        label = match.group(1)
        url = build_url(match.group(2), prefix)
        external = bool(re.match(r"^https?://", url, re.I))
        attrs = ' target="_blank" rel="noopener noreferrer"' if external else ""
        return keep(f'<a href="{esc(url)}"{attrs}>{label}</a>')

    out = re.sub(r"\[([^\]]+)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)", link_tag, out)
    out = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"~~(.+?)~~", r"<del>\1</del>", out)
    out = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"<em>\1</em>", out)

    while "\u0000" in out:
        out = re.sub(r"\u0000(\d+)\u0000", lambda match: tokens[int(match.group(1))], out)
    return out


_CJK = re.compile(r"[\u2e80-\u9fff\uf900-\ufaff\uff00-\uffef\u3000-\u303f]")
_NO_SPACE_BEFORE = "，。！？；：、）》」』】…”’*`"
_NO_SPACE_AFTER = "（《「『【“‘*`"


def smart_join(lines: list[str]) -> str:
    """中文软换行不添空格，英文单词之间保留一个空格。"""
    result = ""
    for raw in lines:
        part = raw.strip()
        if not part:
            continue
        if not result:
            result = part
        elif (
            _CJK.match(result[-1])
            or _CJK.match(part[0])
            or result[-1] in _NO_SPACE_BEFORE
            or part[0] in _NO_SPACE_AFTER
        ):
            result += part
        else:
            result += " " + part
    return result


BLOCK_START = re.compile(
    r"^(?:#{1,4}\s+|```|>\s?|\s*[-*+]\s+|\s*\d+\.\s+|(?:-{3,}|\*{3,}|_{3,})\s*$)"
)
IMAGE_ONLY = re.compile(r"^!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)\s*$")


def markdown_to_html(text: str, prefix: str = "") -> str:
    """支持标题、段落、强调、链接、图片、引用、列表、代码块和分隔线。"""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").strip("\n").split("\n")
    out: list[str] = []
    index = 0
    heading_index = 0

    while index < len(lines):
        line = lines[index]
        if not line.strip():
            index += 1
            continue

        fence = re.match(r"^```(\S*)\s*$", line)
        if fence:
            language = fence.group(1)
            index += 1
            buffer: list[str] = []
            while index < len(lines) and not re.match(r"^```\s*$", lines[index]):
                buffer.append(lines[index])
                index += 1
            index += 1
            css_class = f' class="language-{esc(language)}"' if language else ""
            out.append(f"<pre><code{css_class}>{html.escape(chr(10).join(buffer))}</code></pre>")
            continue

        heading = re.match(r"^(#{1,4})\s+(.+?)\s*#*$", line)
        if heading:
            level = len(heading.group(1))
            heading_index += 1
            anchor_id = f"section-{heading_index}"
            content = render_inline(heading.group(2), prefix)
            out.append(
                f'<h{level} id="{anchor_id}">{content}'
                f'<a class="anchor" href="#{anchor_id}" aria-label="链接到这一节">#</a></h{level}>'
            )
            index += 1
            continue

        if re.match(r"^(?:-{3,}|\*{3,}|_{3,})\s*$", line):
            out.append("<hr>")
            index += 1
            continue

        if line.startswith(">"):
            quoted: list[str] = []
            while index < len(lines) and lines[index].startswith(">"):
                quoted.append(re.sub(r"^>\s?", "", lines[index]))
                index += 1
            out.append(
                "<blockquote><p>"
                + render_inline(smart_join(quoted), prefix)
                + "</p></blockquote>"
            )
            continue

        if re.match(r"^\s*[-*+]\s+", line):
            items: list[str] = []
            while index < len(lines) and re.match(r"^\s*[-*+]\s+", lines[index]):
                items.append(re.sub(r"^\s*[-*+]\s+", "", lines[index]))
                index += 1
            out.append(
                "<ul>"
                + "".join(f"<li>{render_inline(item, prefix)}</li>" for item in items)
                + "</ul>"
            )
            continue

        if re.match(r"^\s*\d+\.\s+", line):
            items = []
            while index < len(lines) and re.match(r"^\s*\d+\.\s+", lines[index]):
                items.append(re.sub(r"^\s*\d+\.\s+", "", lines[index]))
                index += 1
            out.append(
                "<ol>"
                + "".join(f"<li>{render_inline(item, prefix)}</li>" for item in items)
                + "</ol>"
            )
            continue

        image_line = IMAGE_ONLY.match(line)
        if image_line:
            alt = html.unescape(image_line.group(1))
            url = build_url(image_line.group(2), prefix, image=True)
            caption = f"<figcaption>{esc(alt)}</figcaption>" if alt else ""
            out.append(
                f'<figure class="prose-figure"><img src="{esc(url)}" alt="{esc(alt)}" '
                f'loading="lazy">{caption}</figure>'
            )
            index += 1
            continue

        paragraph = [line]
        index += 1
        while (
            index < len(lines)
            and lines[index].strip()
            and not BLOCK_START.match(lines[index])
            and not IMAGE_ONLY.match(lines[index])
        ):
            paragraph.append(lines[index])
            index += 1
        out.append(f"<p>{render_inline(smart_join(paragraph), prefix)}</p>")

    return "\n".join(out)


def plain_text(text: str) -> str:
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"[#>*_`~\[\]()|-]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def make_summary(body: str, limit: int = 116) -> str:
    for block in body.split("\n\n"):
        block = block.strip()
        if not block or block.startswith(("#", "```", ">", "-", "*", "!", "|")):
            continue
        text = plain_text(block)
        if text:
            return text if len(text) <= limit else text[: limit - 1].rstrip("，。；、 ") + "…"
    return plain_text(body)[:limit]


def reading_minutes(body: str) -> int:
    plain = plain_text(body)
    cjk = len(re.findall(r"[\u3400-\u9fff]", plain))
    latin_words = len(re.findall(r"[A-Za-z0-9]+", plain))
    raw = cjk / 360 + latin_words / 200 + len(plain) / 1400
    return max(1, round(raw))


def iso_to_display(value: str) -> str:
    return value.replace("-", ".")


def validate_date(value: str) -> str:
    try:
        return datetime.strptime(value, "%Y-%m-%d").strftime("%Y-%m-%d")
    except (TypeError, ValueError):
        raise ValueError(f"日期应为 YYYY-MM-DD，当前为：{value!r}")


def as_list(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    return [item.strip() for item in str(value).split(",") if item.strip()]


def load_site() -> dict:
    site = load_json(CONTENT / "site.json")
    required = ["name", "latin", "tagline", "description", "author", "base_url"]
    for key in required:
        if not str(site.get(key, "")).strip():
            raise SystemExit(f"content/site.json 缺少必填字段：{key}")
    site["base_url"] = str(site["base_url"]).rstrip("/")
    return site


def load_posts() -> list[dict]:
    posts_dir = CONTENT / "posts"
    if not posts_dir.exists():
        raise SystemExit("找不到 content/posts 目录")
    posts: list[dict] = []
    slugs: set[str] = set()
    for path in sorted(posts_dir.glob("*.md")):
        meta, body = parse_front_matter(path.read_text(encoding="utf-8-sig"))
        if meta.get("draft") is True:
            continue
        title = str(meta.get("title", "")).strip()
        if not title:
            raise SystemExit(f"文章缺少标题：{path.name}")
        try:
            date_value = validate_date(str(meta.get("date", "")))
        except ValueError as exc:
            raise SystemExit(f"{path.name}：{exc}")
        slug = str(meta.get("slug") or path.stem).strip()
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", slug):
            raise SystemExit(f"{path.name}：slug 只能包含英文、数字、连字符和下划线")
        if slug in slugs:
            raise SystemExit(f"slug 重复：{slug}")
        slugs.add(slug)
        category = str(meta.get("category") or "随笔").strip()
        tags = as_list(meta.get("tags")) or [category]
        summary = str(meta.get("summary") or make_summary(body)).strip()
        cover = str(meta.get("cover") or "").strip()
        posts.append(
            {
                "title": title,
                "slug": slug,
                "date": date_value,
                "category": category,
                "tags": tags,
                "summary": summary,
                "cover": cover,
                "pinned": bool(meta.get("pinned", False)),
                "body": body,
                "read_minutes": reading_minutes(body),
                "source": path.name,
                "url": f"posts/{slug}.html",
            }
        )
    if not posts:
        raise SystemExit("content/posts 里还没有可发布的文章")
    posts.sort(key=lambda post: (post["date"], post["source"]), reverse=True)
    return posts


def load_gallery() -> list[dict]:
    path = CONTENT / "gallery.json"
    if not path.exists():
        return []
    data = load_json(path)
    items = data.get("items", data if isinstance(data, list) else [])
    gallery: list[dict] = []
    for index, raw in enumerate(items, start=1):
        if not isinstance(raw, dict):
            raise SystemExit(f"gallery.json 第 {index} 项格式有误")
        title = str(raw.get("title", "")).strip()
        image = str(raw.get("image", "")).strip()
        if not title or not image:
            raise SystemExit(f"gallery.json 第 {index} 项需要 title 和 image")
        if not (CONTENT / image).exists():
            raise SystemExit(f"找不到影像文件：content/{image}")
        date_value = str(raw.get("date", "")).strip()
        if date_value:
            date_value = validate_date(date_value)
        gallery.append(
            {
                "id": str(raw.get("id") or f"photo-{index}"),
                "title": title,
                "image": image,
                "category": str(raw.get("category") or "日常").strip(),
                "date": date_value,
                "caption": str(raw.get("caption") or "").strip(),
                "alt": str(raw.get("alt") or title).strip(),
            }
        )
    gallery.sort(key=lambda item: (item["date"], item["title"]), reverse=True)
    return gallery


def load_notes() -> list[dict]:
    """读取 content/notes.json 里的「说说」：短文字，可带 0~多张图片。"""
    path = CONTENT / "notes.json"
    if not path.exists():
        return []
    data = load_json(path)
    items = data.get("items", data if isinstance(data, list) else [])
    notes: list[dict] = []
    ids: set[str] = set()
    for index, raw in enumerate(items, start=1):
        if not isinstance(raw, dict):
            raise SystemExit(f"notes.json 第 {index} 项格式有误")
        note_id = str(raw.get("id") or f"note-{index}").strip()
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", note_id):
            raise SystemExit(f"notes.json 第 {index} 项：id 只能包含英文、数字、连字符和下划线")
        if note_id in ids:
            raise SystemExit(f"notes.json 中 id 重复：{note_id}")
        ids.add(note_id)
        try:
            date_value = validate_date(str(raw.get("date", "")).strip())
        except ValueError as exc:
            raise SystemExit(f"notes.json 第 {index} 项：{exc}")
        time_value = str(raw.get("time") or "").strip()
        if time_value and not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", time_value):
            raise SystemExit(f"notes.json 第 {index} 项：time 应为 HH:MM，当前为 {time_value!r}")
        text = str(raw.get("text") or "").strip()
        images_raw = raw.get("images") or []
        if isinstance(images_raw, str):
            images_raw = [images_raw]
        images: list[dict] = []
        for image_index, image_raw in enumerate(images_raw, start=1):
            if isinstance(image_raw, str):
                src, alt, caption = image_raw.strip(), "", ""
            elif isinstance(image_raw, dict):
                src = str(image_raw.get("src") or image_raw.get("image") or "").strip()
                caption = str(image_raw.get("caption") or "").strip()
                alt = str(image_raw.get("alt") or caption or "说说配图").strip()
            else:
                raise SystemExit(f"notes.json 第 {index} 项的第 {image_index} 张图片格式有误")
            if not src:
                raise SystemExit(f"notes.json 第 {index} 项的第 {image_index} 张图片缺少 src")
            if not (CONTENT / src).exists():
                raise SystemExit(f"找不到说说配图：content/{src}")
            images.append({"src": src, "alt": alt, "caption": caption})
        if not text and not images:
            raise SystemExit(f"notes.json 第 {index} 项需要 text 或至少一张图片")
        notes.append(
            {
                "id": note_id,
                "date": date_value,
                "time": time_value,
                "text": text,
                "images": images,
                "tags": as_list(raw.get("tags")),
                "url": f"notes.html#note-{note_id}",
            }
        )
    notes.sort(key=lambda note: (note["date"], note["time"]), reverse=True)
    return notes


def load_reviews() -> list[dict]:
    """读取 content/reviews/ 里的动漫与影视鉴赏。"""
    reviews_dir = CONTENT / "reviews"
    if not reviews_dir.exists():
        return []
    reviews: list[dict] = []
    slugs: set[str] = set()
    for path in sorted(reviews_dir.glob("*.md")):
        meta, body = parse_front_matter(path.read_text(encoding="utf-8-sig"))
        if meta.get("draft") is True:
            continue
        title = str(meta.get("title", "")).strip()
        if not title:
            raise SystemExit(f"鉴赏缺少标题：{path.name}")
        work = str(meta.get("work") or "").strip()
        if not work:
            raise SystemExit(f"鉴赏缺少作品名 work：{path.name}")
        try:
            date_value = validate_date(str(meta.get("date", "")))
        except ValueError as exc:
            raise SystemExit(f"{path.name}：{exc}")
        slug = str(meta.get("slug") or path.stem).strip()
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", slug):
            raise SystemExit(f"{path.name}：slug 只能包含英文、数字、连字符和下划线")
        if slug in slugs:
            raise SystemExit(f"鉴赏 slug 重复：{slug}")
        slugs.add(slug)
        kind = str(meta.get("kind") or meta.get("type") or "动画").strip()
        tags = [kind] + [tag for tag in as_list(meta.get("tags")) if tag != kind]
        summary = str(meta.get("summary") or make_summary(body)).strip()
        cover = str(meta.get("cover") or "").strip()
        reviews.append(
            {
                "title": title,
                "slug": slug,
                "date": date_value,
                "kind": kind,
                "work": work,
                "tags": tags,
                "summary": summary,
                "cover": cover,
                "body": body,
                "read_minutes": reading_minutes(body),
                "source": path.name,
                "url": f"world/{slug}.html",
            }
        )
    reviews.sort(key=lambda review: (review["date"], review["source"]), reverse=True)
    return reviews


def tag_counts(posts: list[dict]) -> Counter:
    counter: Counter = Counter()
    for post in posts:
        counter.update(post["tags"])
    return counter


# ---------------------------------------------------------------------------
# 共用模板
# ---------------------------------------------------------------------------


def absolute_url(site: dict, path: str) -> str:
    if re.match(r"^https?://", path, re.I):
        return path
    return site["base_url"].rstrip("/") + "/" + path.lstrip("/")


def head_html(
    site: dict,
    *,
    title: str,
    description: str,
    canonical_path: str,
    prefix: str,
    og_type: str = "website",
    image_path: str = "",
    extra_head: str = "",
) -> str:
    full_title = f"{site['name']} — {site['tagline']}" if not title else f"{title} · {site['name']}"
    canonical = absolute_url(site, canonical_path) if canonical_path else site["base_url"] + "/"
    image_url = absolute_url(site, image_path) if image_path else ""
    image_tags = ""
    if image_url:
        image_tags = (
            f'\n    <meta property="og:image" content="{esc(image_url)}">'
            f'\n    <meta name="twitter:image" content="{esc(image_url)}">'
        )
    twitter_card = "summary_large_image" if image_url else "summary"
    return f"""    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{esc(full_title)}</title>
    <meta name="description" content="{esc(description)}">
    <meta name="generator" content="shiguang-static-site">
    <meta name="author" content="{esc(site['author'])}">
    <meta name="theme-color" content="#f5f1e9" media="(prefers-color-scheme: light)">
    <meta name="theme-color" content="#181b18" media="(prefers-color-scheme: dark)">
    <link rel="canonical" href="{esc(canonical)}">
    <meta property="og:type" content="{esc(og_type)}">
    <meta property="og:site_name" content="{esc(site['name'])}">
    <meta property="og:title" content="{esc(full_title)}">
    <meta property="og:description" content="{esc(description)}">
    <meta property="og:url" content="{esc(canonical)}">{image_tags}
    <meta name="twitter:card" content="{twitter_card}">
    <meta name="twitter:title" content="{esc(full_title)}">
    <meta name="twitter:description" content="{esc(description)}">
    <link rel="icon" href="{prefix}assets/favicon.svg" type="image/svg+xml">
    <link rel="alternate" type="application/rss+xml" title="{esc(site['name'])} RSS" href="{prefix}feed.xml">
    <link rel="stylesheet" href="{prefix}assets/styles.css">
{THEME_INIT}
{extra_head}"""


def banner_html(site: dict) -> str:
    notice = str(site.get("demo_notice", "")).strip()
    if not notice:
        return ""
    return f"""    <div class="demo-banner" id="demo-banner" role="note">
      <div class="wrap demo-banner-inner">
        <p><span class="pulse-dot" aria-hidden="true"></span>{esc(notice)}</p>
        <button class="banner-close" id="demo-banner-close" type="button" aria-label="关闭提示">×</button>
      </div>
    </div>"""


NAV_ITEMS = [
    ("home", "首页", "index.html"),
    ("archive", "文章", "archive.html"),
    ("notes", "说说", "notes.html"),
    ("gallery", "影像", "gallery.html"),
    ("world", "关于世界的另一种可能", "world.html"),
    ("about", "关于", "about.html"),
]


def header_html(site: dict, prefix: str, active: str) -> str:
    links = "\n".join(
        f'            <a href="{prefix}{href}"'
        + (' aria-current="page"' if key == active else "")
        + f">{label}</a>"
        for key, label, href in NAV_ITEMS
    )
    return f"""    <header class="site-header">
      <div class="wrap header-inner">
        <a class="brand" href="{prefix}index.html" aria-label="{esc(site['name'])} 首页">
          <span class="brand-mark" aria-hidden="true"></span>
          <span class="brand-text">
            <span class="brand-name">{esc(site['name'])}</span>
            <span class="brand-sub">{esc(site['latin'])}</span>
          </span>
        </a>
        <div class="header-right">
          <nav class="site-nav" aria-label="主导航">
{links}
          </nav>
          <button class="theme-toggle" id="theme-toggle" type="button" aria-label="切换深浅色" title="切换深浅色">
            <svg class="icon-moon" viewBox="0 0 24 24" aria-hidden="true"><path d="M20.2 15.1A8.6 8.6 0 0 1 8.9 3.8 8.7 8.7 0 1 0 20.2 15.1Z"/></svg>
            <svg class="icon-sun" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="3.7"/><path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M18.7 5.3l-1.6 1.6M6.9 17.1l-1.6 1.6"/></svg>
          </button>
        </div>
      </div>
    </header>"""


def footer_html(site: dict, prefix: str, posts: list[dict]) -> str:
    year = datetime.now().year
    footer_line = site.get("footer_line") or site["tagline"]
    footer_note = site.get("footer_note") or "文字与影像归作者所有。"
    return f"""    <footer class="site-footer">
      <div class="wrap footer-main">
        <div class="footer-brand">
          <p class="footer-name">{esc(site['name'])}</p>
          <p class="footer-line">{esc(footer_line)}</p>
        </div>
        <nav class="footer-nav" aria-label="页脚导航">
          <a href="{prefix}archive.html">文章</a>
          <a href="{prefix}notes.html">说说</a>
          <a href="{prefix}gallery.html">影像</a>
          <a href="{prefix}world.html">关于世界的另一种可能</a>
          <a href="{prefix}about.html">关于</a>
          <a href="{prefix}feed.xml">RSS</a>
        </nav>
      </div>
      <div class="wrap footer-meta">
        <span>© {year} {esc(site['name'])}</span>
        <span>{esc(footer_note)}</span>
      </div>
    </footer>"""


def lightbox_html() -> str:
    return """    <dialog class="lightbox" id="lightbox" aria-label="影像查看器">
      <div class="lightbox-shell">
        <button class="lightbox-close" type="button" aria-label="关闭查看器">×</button>
        <button class="lightbox-nav lightbox-prev" type="button" aria-label="上一张">←</button>
        <figure class="lightbox-figure">
          <img id="lightbox-image" alt="">
          <figcaption>
            <div>
              <strong id="lightbox-title"></strong>
              <p id="lightbox-caption"></p>
            </div>
            <span id="lightbox-counter" class="lightbox-counter"></span>
          </figcaption>
        </figure>
        <button class="lightbox-nav lightbox-next" type="button" aria-label="下一张">→</button>
      </div>
    </dialog>"""


def page_shell(
    site: dict,
    posts: list[dict],
    *,
    active: str,
    prefix: str,
    title: str,
    description: str,
    canonical_path: str,
    main_html: str,
    body_class: str = "",
    og_type: str = "website",
    image_path: str = "",
    extra_head: str = "",
) -> str:
    return f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="light">
  <head>
{head_html(site, title=title, description=description, canonical_path=canonical_path, prefix=prefix, og_type=og_type, image_path=image_path, extra_head=extra_head)}
  </head>
  <body class="{esc(body_class)}">
    <a class="skip-link" href="#main">跳到正文</a>
{banner_html(site)}
{header_html(site, prefix, active)}
{main_html}
{footer_html(site, prefix, posts)}
{lightbox_html()}
    <script src="{prefix}assets/app.js" defer></script>
  </body>
</html>
"""


# ---------------------------------------------------------------------------
# 组件
# ---------------------------------------------------------------------------


def pill(label: str) -> str:
    return f'<span class="pill">{esc(label)}</span>'


def tag_links(tags: list[str], prefix: str) -> str:
    return "".join(
        f'<a class="tag" href="{prefix}archive.html?tag={quote(tag)}">#{esc(tag)}</a>'
        for tag in tags
    )


def post_meta(post: dict, prefix: str) -> str:
    return (
        '<div class="post-meta">'
        + f'<span class="pill">{esc(post["category"])}</span>'
        + f'<time datetime="{post["date"]}">{iso_to_display(post["date"])}</time>'
        + f'<span>{post["read_minutes"]} 分钟阅读</span>'
        + "</div>"
    )


def render_featured(site: dict, post: dict, prefix: str) -> str:
    if post.get("cover"):
        media = (
            f'<a class="featured-media" href="{prefix}{post["url"]}" aria-label="阅读《{esc(post["title"])}》">'
            f'<img src="{prefix}assets/{esc(post["cover"])}" alt="{esc(post["title"])}" loading="eager" fetchpriority="high">'
            "</a>"
        )
    else:
        media = (
            f'<a class="featured-media featured-placeholder" href="{prefix}{post["url"]}" aria-label="阅读《{esc(post["title"])}》">'
            f'<span>{esc(site["name"])}</span></a>'
        )
    return f"""          <article class="featured">
            {media}
            <div class="featured-copy">
              {post_meta(post, prefix)}
              <h3><a href="{prefix}{post['url']}">{esc(post['title'])}</a></h3>
              <p>{esc(post['summary'])}</p>
              <a class="read-more" href="{prefix}{post['url']}">阅读全文<span aria-hidden="true">→</span></a>
            </div>
          </article>"""


def render_post_row(post: dict, prefix: str) -> str:
    return f"""            <li class="post-row">
              <div class="post-row-meta">
                <time datetime="{post['date']}">{iso_to_display(post['date'])}</time>
                <span>{esc(post['category'])}</span>
              </div>
              <div class="post-row-body">
                <h3><a href="{prefix}{post['url']}">{esc(post['title'])}</a></h3>
                <p>{esc(post['summary'])}</p>
              </div>
              <a class="row-arrow" href="{prefix}{post['url']}" aria-label="阅读《{esc(post['title'])}》">→</a>
            </li>"""


def render_photo_card(item: dict, prefix: str, index: int) -> str:
    meta = " · ".join(part for part in [item["category"], iso_to_display(item["date"]) if item["date"] else ""] if part)
    return f"""          <figure class="photo-card" data-category="{esc(item['category'])}">
            <button class="photo-open" type="button" data-lightbox data-full="{prefix}assets/{esc(item['image'])}" data-title="{esc(item['title'])}" data-caption="{esc(item['caption'])}" data-meta="{esc(meta)}" aria-label="放大查看：{esc(item['title'])}">
              <span class="photo-frame">
                <img src="{prefix}assets/{esc(item['image'])}" alt="{esc(item['alt'])}" loading="lazy">
                <span class="photo-expand" aria-hidden="true">↗</span>
              </span>
            </button>
            <figcaption>
              <span class="photo-title">{esc(item['title'])}</span>
              <span class="photo-meta">{esc(meta)}</span>
            </figcaption>
          </figure>"""


def render_note(note: dict, prefix: str, index: int) -> str:
    display_date = iso_to_display(note["date"])
    datetime_value = note["date"] + (f"T{note['time']}" if note["time"] else "")
    time_html = f'<span class="note-time">{esc(note["time"])}</span>' if note["time"] else ""
    text_html = markdown_to_html(note["text"], prefix) if note["text"] else ""
    figures = []
    for image in note["images"]:
        caption_html = (
            f"<figcaption>{esc(image['caption'])}</figcaption>" if image["caption"] else ""
        )
        figures.append(
            f"""              <figure class="note-figure">
                <button class="photo-open" type="button" data-lightbox data-full="{prefix}assets/{esc(image['src'])}" data-title="说说 · {esc(display_date)}" data-caption="{esc(image['caption'])}" data-meta="{esc(note['time'])}" aria-label="放大查看：{esc(image['alt'])}">
                  <span class="photo-frame">
                    <img src="{prefix}assets/{esc(image['src'])}" alt="{esc(image['alt'])}" loading="lazy">
                    <span class="photo-expand" aria-hidden="true">↗</span>
                  </span>
                </button>
                {caption_html}
              </figure>"""
        )
    gallery_html = ""
    if figures:
        count_class = min(len(figures), 3)
        gallery_html = (
            f'\n            <div class="note-gallery note-gallery-{count_class}">\n'
            + "\n".join(figures)
            + "\n            </div>"
        )
    tags_html = ""
    if note["tags"]:
        tags_html = (
            '\n            <div class="note-foot">'
            + "".join(f'<span class="tag">#{esc(tag)}</span>' for tag in note["tags"])
            + "</div>"
        )
    text_block = (
        f'\n            <div class="note-text">\n{text_html}\n            </div>'
        if text_html
        else ""
    )
    return f"""          <article class="note-card" id="note-{esc(note['id'])}">
            <div class="note-rail">
              <time datetime="{datetime_value}">{display_date}</time>
              {time_html}
              <span class="note-no">NO. {index:02d}</span>
            </div>
            <div class="note-body">{text_block}{gallery_html}{tags_html}
            </div>
          </article>"""


def render_review_card(review: dict, prefix: str) -> str:
    cover_html = ""
    if review.get("cover"):
        cover_html = f"""            <a class="review-cover" href="{prefix}{review['url']}" aria-label="阅读关于《{esc(review['work'])}》的鉴赏">
              <img src="{prefix}assets/{esc(review['cover'])}" alt="{esc(review['work'])}" loading="lazy">
            </a>
"""
    return f"""          <article class="review-card">
{cover_html}            <div class="review-card-body">
              <div class="post-meta">
                <span class="pill">{esc(review['kind'])}</span>
                <span class="review-work">《{esc(review['work'])}》</span>
                <time datetime="{review['date']}">{iso_to_display(review['date'])}</time>
              </div>
              <h3><a href="{prefix}{review['url']}">{esc(review['title'])}</a></h3>
              <p>{esc(review['summary'])}</p>
              <a class="read-more" href="{prefix}{review['url']}">阅读鉴赏<span aria-hidden="true">→</span></a>
            </div>
          </article>"""


def review_meta(review: dict) -> str:
    return (
        '<div class="post-meta">'
        + f'<span class="pill">{esc(review["kind"])}</span>'
        + f'<span class="review-work">《{esc(review["work"])}》</span>'
        + f'<time datetime="{review["date"]}">{iso_to_display(review["date"])}</time>'
        + f'<span>{review["read_minutes"]} 分钟阅读</span>'
        + "</div>"
    )


# ---------------------------------------------------------------------------
# 页面
# ---------------------------------------------------------------------------


def home_page(
    site: dict,
    posts: list[dict],
    notes: list[dict],
    reviews: list[dict],
    gallery: list[dict],
) -> str:
    prefix = ""
    pinned = next((post for post in posts if post["pinned"]), posts[0])
    rest = [post for post in posts if post is not pinned][:3]
    now_items = site.get("now_items") or [
        {"label": "写下", "text": "把正在想的事说清楚"},
        {"label": "影像", "text": "留住看见的光"},
        {"label": "存档", "text": "让它们随时可以被找回"},
    ]
    now_html = "".join(
        f'<li><span class="now-no">{index:02d}</span><div><strong>{esc(item.get("label", ""))}</strong>'
        f'<small>{esc(item.get("text", ""))}</small></div></li>'
        for index, item in enumerate(now_items, start=1)
    )
    counts = tag_counts(posts)
    topics = [tag for tag, _ in counts.most_common(4)]
    topic_html = "".join(
        f'<a class="topic" href="archive.html?tag={quote(tag)}"><span>#</span>{esc(tag)}</a>' for tag in topics
    )
    gallery_preview = "\n".join(render_photo_card(item, prefix, index) for index, item in enumerate(gallery[:3]))
    notes_block = ""
    if notes:
        notes_preview = "\n".join(
            render_note(note, prefix, index) for index, note in enumerate(notes[:2], start=1)
        )
        notes_block = f"""      <section class="section" aria-labelledby="notes-title">
        <div class="wrap">
          <div class="section-heading">
            <span class="section-num">02</span>
            <h2 class="section-title" id="notes-title">说说<span class="section-sub">三言两语，和随手记下的画面</span></h2>
            <a class="text-link" href="notes.html">全部说说 <span aria-hidden="true">↗</span></a>
          </div>
          <div class="notes-preview">
{notes_preview}
          </div>
        </div>
      </section>"""
    world_block = ""
    if reviews:
        review_cards = "\n".join(render_review_card(review, prefix) for review in reviews[:2])
        world_block = f"""      <section class="section" aria-labelledby="world-title">
        <div class="wrap">
          <div class="section-heading">
            <span class="section-num">04</span>
            <h2 class="section-title" id="world-title">关于世界的另一种可能<span class="section-sub">动漫与影视，看过的另一个世界</span></h2>
            <a class="text-link" href="world.html">全部鉴赏 <span aria-hidden="true">↗</span></a>
          </div>
          <div class="world-preview">
{review_cards}
          </div>
        </div>
      </section>"""
    gallery_block = ""
    if gallery:
        gallery_block = f"""      <section class="section" aria-labelledby="images-title">
        <div class="wrap">
          <div class="section-heading">
            <span class="section-num">03</span>
            <h2 class="section-title" id="images-title">影像切片<span class="section-sub">把看见的光留住</span></h2>
            <a class="text-link" href="gallery.html">全部影像 <span aria-hidden="true">↗</span></a>
          </div>
          <div class="gallery-preview">
{gallery_preview}
          </div>
        </div>
      </section>"""
    rows_html = ""
    if rest:
        rows_html = f"""          <ol class="post-list">
{chr(10).join(render_post_row(post, prefix) for post in rest)}
          </ol>"""
    teaser = site.get("about_teaser") or site["description"]
    topics_title = site.get("topics_title") or "从这里开始"
    now_heading = site.get("now_heading") or "文字、影像，以及它们背后的时间。"
    now_note = site.get("now_note") or "不追热点，只做长期存档。"
    feature_image = f"assets/{pinned['cover']}" if pinned.get("cover") else ""
    hero_stats = [f"{len(posts)} 篇文章"]
    if notes:
        hero_stats.append(f"{len(notes)} 条说说")
    if gallery:
        hero_stats.append(f"{len(gallery)} 张影像")
    if reviews:
        hero_stats.append(f"{len(reviews)} 篇鉴赏")
    hero_stats.append("持续更新")
    hero_footnote = '<span aria-hidden="true">/</span>'.join(
        f"<span>{esc(stat)}</span>" for stat in hero_stats
    )

    main = f"""    <main id="main">
      <section class="hero wrap" aria-labelledby="hero-title">
        <div class="hero-copy">
          <p class="eyebrow"><span class="eyebrow-line" aria-hidden="true"></span>{esc(site.get('hero_eyebrow') or 'A QUIET PLACE TO KEEP THINGS')}</p>
          <h1 id="hero-title" class="hero-title">{esc(site.get('hero_title') or '把值得留下的，')}<br><em>{esc(site.get('hero_title_em') or '慢慢收进这里。')}</em></h1>
          <p class="hero-text">{esc(site.get('hero_text') or site['description'])}</p>
          <div class="hero-actions">
            <a class="btn btn-primary" href="archive.html">读一读文章<span aria-hidden="true">→</span></a>
            <a class="btn btn-ghost" href="gallery.html">看看影像<span aria-hidden="true">↗</span></a>
          </div>
          <p class="hero-footnote">{hero_footnote}</p>
        </div>
        <div class="hero-visual" aria-label="网站近况">
          <div class="hero-card">
            <div class="card-top"><span>卷宗 · NOW</span><span>NO. 001</span></div>
            <p class="card-kicker">正在收集</p>
            <h2>{esc(now_heading)}</h2>
            <ol class="now-list">
              {now_html}
            </ol>
            <p class="card-note"><span aria-hidden="true"></span>{esc(now_note)}</p>
          </div>
        </div>
      </section>

      <section class="section" aria-labelledby="writing-title">
        <div class="wrap">
          <div class="section-heading">
            <span class="section-num">01</span>
            <h2 class="section-title" id="writing-title">最近写下<span class="section-sub">一些认真想过的事</span></h2>
            <a class="text-link" href="archive.html">全部文章 <span aria-hidden="true">↗</span></a>
          </div>
{render_featured(site, pinned, prefix)}
{rows_html}
        </div>
      </section>

{notes_block}

{gallery_block}

{world_block}

      <section class="section" aria-labelledby="about-title">
        <div class="wrap about-strip">
          <div class="about-strip-head">
            <span class="section-num">05 / ABOUT</span>
            <h2 id="about-title">{esc(site.get('about_title') or '这是一个人的小站，也是一份慢慢长大的档案。')}</h2>
          </div>
          <div class="about-strip-body">
            <p>{esc(teaser)}</p>
            <div class="topic-block">
              <span class="topic-label">{esc(topics_title)}</span>
              <div class="topics">{topic_html}</div>
            </div>
            <a class="text-link" href="about.html">更多关于这里 <span aria-hidden="true">→</span></a>
          </div>
        </div>
      </section>
    </main>"""

    return page_shell(
        site,
        posts,
        active="home",
        prefix=prefix,
        title="",
        description=site["description"],
        canonical_path="",
        main_html=main,
        body_class="page-home",
        image_path=feature_image,
    )


def archive_page(site: dict, posts: list[dict]) -> str:
    prefix = ""
    counts = tag_counts(posts)
    tags = [tag for tag, _ in counts.most_common()]
    filter_html = ['<button class="chip is-active" type="button" data-filter="all" aria-pressed="true">全部 <span>{}</span></button>'.format(len(posts))]
    filter_html.extend(
        f'<button class="chip" type="button" data-filter="{esc(tag)}" aria-pressed="false">{esc(tag)} <span>{counts[tag]}</span></button>'
        for tag in tags
    )
    rows = []
    for post in posts:
        tags_value = "|".join(post["tags"])
        search_value = " ".join([post["title"], post["summary"], post["category"], " ".join(post["tags"])]).lower()
        rows.append(
            f"""          <li class="archive-row" data-tags="{esc(tags_value)}" data-search="{esc(search_value)}">
            <div class="archive-row-meta">
              <time datetime="{post['date']}">{iso_to_display(post['date'])}</time>
              <span>{esc(post['category'])}</span>
            </div>
            <div class="archive-row-body">
              <h2><a href="{post['url']}">{esc(post['title'])}</a></h2>
              <p>{esc(post['summary'])}</p>
              <div class="row-tags">{tag_links(post['tags'], prefix)}</div>
            </div>
            <a class="row-arrow" href="{post['url']}" aria-label="阅读《{esc(post['title'])}》">↗</a>
          </li>"""
        )
    lead = site.get("archive_lead") or "所有文章都按时间安静地排在这里。可以搜索、按标签筛选，也可以只是随便翻翻。"
    main = f"""    <main id="main">
      <section class="page-head wrap">
        <p class="eyebrow"><span class="eyebrow-line" aria-hidden="true"></span>WRITING / 文字</p>
        <h1>文章<span class="page-head-count">{len(posts)} 篇记录</span></h1>
        <p class="page-lead">{esc(lead)}</p>
      </section>

      <section class="section archive-section">
        <div class="wrap">
          <div class="archive-toolbar">
            <label class="search-box">
              <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.2 4.2"/></svg>
              <span class="sr-only">搜索文章</span>
              <input id="archive-search" type="search" placeholder="搜索标题、摘要或标签…" autocomplete="off">
              <kbd class="search-hint" aria-hidden="true">/</kbd>
            </label>
            <div class="filter-row" id="archive-filters" role="group" aria-label="按标签筛选">
              {''.join(filter_html)}
            </div>
          </div>
          <div class="archive-summary">
            <span id="archive-count">共 {len(posts)} 篇文章</span>
            <span>按时间倒序</span>
          </div>
          <ol class="archive-list" id="archive-list">
{chr(10).join(rows)}
          </ol>
          <div class="empty-state" id="archive-empty" hidden>
            <span class="empty-mark" aria-hidden="true">∅</span>
            <p>没有找到对应的文章。</p>
            <button class="btn btn-ghost" id="archive-reset" type="button">清除筛选</button>
          </div>
        </div>
      </section>
    </main>"""
    return page_shell(
        site,
        posts,
        active="archive",
        prefix=prefix,
        title="文章",
        description=lead,
        canonical_path="archive.html",
        main_html=main,
        body_class="page-archive",
    )


def gallery_page(site: dict, posts: list[dict], gallery: list[dict]) -> str:
    prefix = ""
    categories: Counter = Counter(item["category"] for item in gallery)
    filter_html = [f'<button class="chip is-active" type="button" data-filter="all" aria-pressed="true">全部 <span>{len(gallery)}</span></button>']
    filter_html.extend(
        f'<button class="chip" type="button" data-filter="{esc(category)}" aria-pressed="false">{esc(category)} <span>{count}</span></button>'
        for category, count in categories.most_common()
    )
    cards = "\n".join(render_photo_card(item, prefix, index) for index, item in enumerate(gallery))
    grid = ""
    if gallery:
        grid = f"""          <div class="gallery-grid" id="gallery-grid">
{cards}
          </div>
          <div class="empty-state" id="gallery-empty" hidden>
            <span class="empty-mark" aria-hidden="true">∅</span>
            <p>这个分类下还没有影像。</p>
            <button class="btn btn-ghost" id="gallery-reset" type="button">查看全部</button>
          </div>"""
    else:
        grid = """          <div class="empty-state">
            <span class="empty-mark" aria-hidden="true">＋</span>
            <p>还没有影像。把图片放进 content/images，再在 gallery.json 里写一句说明。</p>
          </div>"""
    lead = site.get("gallery_lead") or "比起一次拍很多，更想把少数几张留在身边。这里收着不同时间、不同地方的光。"
    main = f"""    <main id="main">
      <section class="page-head wrap">
        <p class="eyebrow"><span class="eyebrow-line" aria-hidden="true"></span>IMAGES / 影像</p>
        <h1>影像<span class="page-head-count">{len(gallery)} 帧画面</span></h1>
        <p class="page-lead">{esc(lead)}</p>
      </section>

      <section class="section gallery-section">
        <div class="wrap">
          <div class="filter-row gallery-filters" id="gallery-filters" role="group" aria-label="按类别筛选影像">
            {''.join(filter_html)}
          </div>
{grid}
        </div>
      </section>
    </main>"""
    return page_shell(
        site,
        posts,
        active="gallery",
        prefix=prefix,
        title="影像",
        description=lead,
        canonical_path="gallery.html",
        main_html=main,
        body_class="page-gallery",
    )


def notes_page(site: dict, posts: list[dict], notes: list[dict]) -> str:
    prefix = ""
    lead = site.get("notes_lead") or "一些没长成文章的碎碎念、路过时看见的画面，随手放在这里。"
    if notes:
        cards = "\n".join(
            render_note(note, prefix, index) for index, note in enumerate(notes, start=1)
        )
        feed_html = f"""          <div class="archive-summary">
            <span>共 {len(notes)} 条说说</span>
            <span>按时间倒序</span>
          </div>
          <div class="notes-feed" id="notes-feed">
{cards}
          </div>"""
    else:
        feed_html = """          <div class="empty-state">
            <span class="empty-mark" aria-hidden="true">＋</span>
            <p>还没有说说。打开 content/notes.json，写下一句此刻想记的话。</p>
          </div>"""
    main = f"""    <main id="main">
      <section class="page-head wrap">
        <p class="eyebrow"><span class="eyebrow-line" aria-hidden="true"></span>MOMENTS / 说说</p>
        <h1>说说<span class="page-head-count">{len(notes)} 条记录</span></h1>
        <p class="page-lead">{esc(lead)}</p>
      </section>

      <section class="section notes-section">
        <div class="wrap">
{feed_html}
        </div>
      </section>
    </main>"""
    return page_shell(
        site,
        posts,
        active="notes",
        prefix=prefix,
        title="说说",
        description=lead,
        canonical_path="notes.html",
        main_html=main,
        body_class="page-notes",
    )


def world_page(site: dict, posts: list[dict], reviews: list[dict]) -> str:
    prefix = ""
    lead = (
        site.get("world_lead")
        or "动漫与影视，是现实之外的另一种可能。这里放一些看过的作品和看完之后还想多说几句的话。"
    )
    if reviews:
        kinds: Counter = Counter(review["kind"] for review in reviews)
        filter_html = [
            f'<button class="chip is-active" type="button" data-filter="all" aria-pressed="true">全部 <span>{len(reviews)}</span></button>'
        ]
        filter_html.extend(
            f'<button class="chip" type="button" data-filter="{esc(kind)}" aria-pressed="false">{esc(kind)} <span>{count}</span></button>'
            for kind, count in kinds.most_common()
        )
        rows = []
        for review in reviews:
            tags_value = "|".join([review["kind"]] + [tag for tag in review["tags"] if tag != review["kind"]])
            search_value = " ".join(
                [
                    review["work"],
                    review["title"],
                    review["summary"],
                    review["kind"],
                    " ".join(review["tags"]),
                ]
            ).lower()
            tags_html = "".join(f'<span class="tag">#{esc(tag)}</span>' for tag in review["tags"])
            rows.append(
                f"""          <li class="archive-row" data-tags="{esc(tags_value)}" data-search="{esc(search_value)}">
            <div class="archive-row-meta">
              <time datetime="{review['date']}">{iso_to_display(review['date'])}</time>
              <span>{esc(review['kind'])} · 《{esc(review['work'])}》</span>
            </div>
            <div class="archive-row-body">
              <h2><a href="{review['url']}">{esc(review['title'])}</a></h2>
              <p>{esc(review['summary'])}</p>
              <div class="row-tags">{tags_html}</div>
            </div>
            <a class="row-arrow" href="{review['url']}" aria-label="阅读鉴赏《{esc(review['title'])}》">↗</a>
          </li>"""
            )
        body_html = f"""          <div class="archive-toolbar">
            <label class="search-box">
              <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.2 4.2"/></svg>
              <span class="sr-only">搜索鉴赏</span>
              <input id="archive-search" type="search" placeholder="搜索作品、标题或标签…" autocomplete="off">
              <kbd class="search-hint" aria-hidden="true">/</kbd>
            </label>
            <div class="filter-row" id="archive-filters" role="group" aria-label="按作品类型筛选">
              {''.join(filter_html)}
            </div>
          </div>
          <div class="archive-summary">
            <span id="archive-count">共 {len(reviews)} 篇鉴赏</span>
            <span>按时间倒序</span>
          </div>
          <ol class="archive-list" id="archive-list" data-unit="篇鉴赏">
{chr(10).join(rows)}
          </ol>
          <div class="empty-state" id="archive-empty" hidden>
            <span class="empty-mark" aria-hidden="true">∅</span>
            <p>没有找到对应的鉴赏。</p>
            <button class="btn btn-ghost" id="archive-reset" type="button">清除筛选</button>
          </div>"""
    else:
        body_html = """          <div class="empty-state">
            <span class="empty-mark" aria-hidden="true">＋</span>
            <p>还没有鉴赏。在 content/reviews 里放入第一篇 Markdown 原稿。</p>
          </div>"""
    main = f"""    <main id="main">
      <section class="page-head wrap">
        <p class="eyebrow"><span class="eyebrow-line" aria-hidden="true"></span>ANOTHER WORLD / 鉴赏</p>
        <h1>关于世界的另一种可能<span class="page-head-count">{len(reviews)} 篇鉴赏</span></h1>
        <p class="page-lead">{esc(lead)}</p>
      </section>

      <section class="section archive-section">
        <div class="wrap">
{body_html}
        </div>
      </section>
    </main>"""
    return page_shell(
        site,
        posts,
        active="world",
        prefix=prefix,
        title="关于世界的另一种可能",
        description=lead,
        canonical_path="world.html",
        main_html=main,
        body_class="page-world",
    )


def review_page(site: dict, posts: list[dict], reviews: list[dict], review: dict) -> str:
    prefix = "../"
    body_html = markdown_to_html(review["body"], prefix)
    toc_html = build_toc(body_html)
    index = reviews.index(review)
    newer = reviews[index - 1] if index > 0 else None
    older = reviews[index + 1] if index + 1 < len(reviews) else None
    cover_html = ""
    if review.get("cover"):
        cover_html = f"""          <figure class="article-cover">
            <img src="{prefix}assets/{esc(review['cover'])}" alt="{esc(review['work'])}" loading="eager">
          </figure>"""
    prev_card = (
        f'<a class="post-nav-item prev" href="{esc(newer["slug"])}.html"><span class="post-nav-label">← 更新的一篇</span><strong>{esc(newer["title"])}</strong></a>'
        if newer
        else '<span class="post-nav-spacer" aria-hidden="true"></span>'
    )
    next_card = (
        f'<a class="post-nav-item next" href="{esc(older["slug"])}.html"><span class="post-nav-label">更早的一篇 →</span><strong>{esc(older["title"])}</strong></a>'
        if older
        else '<span class="post-nav-spacer" aria-hidden="true"></span>'
    )
    tags_html = "".join(f'<span class="tag">#{esc(tag)}</span>' for tag in review["tags"])
    layout_class = "article-layout has-toc" if toc_html else "article-layout"
    main = f"""    <main id="main" class="article-page">
      <div class="wrap">
        <nav class="breadcrumbs" aria-label="面包屑">
          <a href="{prefix}index.html">首页</a><span aria-hidden="true">/</span>
          <a href="{prefix}world.html">关于世界的另一种可能</a><span aria-hidden="true">/</span>
          <span aria-current="page">{esc(review['work'])}</span>
        </nav>
        <div class="{layout_class}">
          <article class="article">
            <header class="article-header">
              {review_meta(review)}
              <h1>{esc(review['title'])}</h1>
              <p class="article-summary">{esc(review['summary'])}</p>
            </header>
{cover_html}
            <div class="prose article-body">
{body_html}
            </div>
            <footer class="article-footer">
              <div class="article-tags">
                <span class="article-tags-label">标签</span>
                {tags_html}
              </div>
              <a class="back-link" href="{prefix}world.html">← 回到全部鉴赏</a>
            </footer>
          </article>
{toc_html}
        </div>
        <nav class="post-nav" aria-label="鉴赏导航">
          {prev_card}
          {next_card}
        </nav>
      </div>
    </main>"""
    canonical_article = absolute_url(site, review["url"])
    og_image = f"assets/{review['cover']}" if review.get("cover") else ""
    image_absolute = absolute_url(site, og_image) if og_image else ""
    ld = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": review["title"],
        "description": review["summary"],
        "datePublished": review["date"],
        "dateModified": review["date"],
        "articleSection": "关于世界的另一种可能",
        "about": {"@type": "CreativeWork", "name": review["work"]},
        "author": {"@type": "Person", "name": site["author"]},
        "publisher": {"@type": "Organization", "name": site["name"]},
        "mainEntityOfPage": {"@type": "WebPage", "@id": canonical_article},
    }
    if image_absolute:
        ld["image"] = [image_absolute]
    extra_head = (
        '    <script type="application/ld+json">'
        + json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")
        + "</script>"
    )
    return page_shell(
        site,
        posts,
        active="world",
        prefix=prefix,
        title=review["title"],
        description=review["summary"],
        canonical_path=review["url"],
        main_html=main,
        body_class="page-post page-review",
        og_type="article",
        image_path=og_image,
        extra_head=extra_head,
    )


def about_page(
    site: dict,
    posts: list[dict],
    gallery: list[dict],
    notes: list[dict],
    reviews: list[dict],
) -> str:
    prefix = ""
    about_path = CONTENT / "about.md"
    body = about_path.read_text(encoding="utf-8-sig") if about_path.exists() else ""
    about_html = markdown_to_html(body, prefix)
    topics = [tag for tag, _ in tag_counts(posts).most_common(4)]
    topic_html = "".join(
        f'<a class="topic" href="archive.html?tag={quote(tag)}"><span>#</span>{esc(tag)}</a>' for tag in topics
    )
    lead = site.get("about_lead") or "一个用来写文章、收藏影像、整理想法的地方。"
    main = f"""    <main id="main">
      <section class="page-head wrap">
        <p class="eyebrow"><span class="eyebrow-line" aria-hidden="true"></span>ABOUT / 关于</p>
        <h1>关于这里</h1>
        <p class="page-lead">{esc(lead)}</p>
      </section>

      <section class="section about-section">
        <div class="wrap about-layout">
          <div class="prose about-prose">
{about_html}
          </div>
          <aside class="site-card" aria-label="站点名片">
            <div class="site-card-top">
              <span class="brand-mark" aria-hidden="true"></span>
              <span>站点名片</span>
            </div>
            <p class="site-card-name">{esc(site['name'])}</p>
            <p class="site-card-latin">{esc(site['latin'])}</p>
            <p class="site-card-tagline">{esc(site['tagline'])}</p>
            <dl class="site-card-stats">
              <div><dt>文章</dt><dd>{len(posts)}</dd></div>
              <div><dt>说说</dt><dd>{len(notes)}</dd></div>
              <div><dt>影像</dt><dd>{len(gallery)}</dd></div>
              <div><dt>鉴赏</dt><dd>{len(reviews)}</dd></div>
              <div><dt>始于</dt><dd>{esc(site.get('since') or '2026')}</dd></div>
            </dl>
            <div class="site-card-topics">
              <span>常写</span>
              <div class="topics">{topic_html}</div>
            </div>
            <a class="site-card-rss" href="feed.xml">订阅 RSS <span aria-hidden="true">↗</span></a>
          </aside>
        </div>
      </section>
    </main>"""
    return page_shell(
        site,
        posts,
        active="about",
        prefix=prefix,
        title="关于",
        description=lead,
        canonical_path="about.html",
        main_html=main,
        body_class="page-about",
    )


def build_toc(body_html: str) -> str:
    matches = re.findall(r'<h([23]) id="([^"]+)">(.*?)<a class="anchor"', body_html)
    if not matches:
        return ""
    items = []
    for level, anchor_id, content in matches:
        label = html.unescape(re.sub(r"<[^>]+>", "", content))
        items.append(f'<li class="toc-level-{level}"><a href="#{anchor_id}">{esc(label)}</a></li>')
    return f"""        <aside class="toc" aria-label="本文目录">
          <p class="toc-title">本文目录</p>
          <ol>
            {''.join(items)}
          </ol>
          <a class="toc-top" href="#main">回到顶部 ↑</a>
        </aside>"""


def post_page(site: dict, posts: list[dict], post: dict) -> str:
    prefix = "../"
    body_html = markdown_to_html(post["body"], prefix)
    toc_html = build_toc(body_html)
    index = posts.index(post)
    newer = posts[index - 1] if index > 0 else None
    older = posts[index + 1] if index + 1 < len(posts) else None
    cover_html = ""
    if post.get("cover"):
        cover_html = f"""          <figure class="article-cover">
            <img src="{prefix}assets/{esc(post['cover'])}" alt="{esc(post['title'])}" loading="eager">
          </figure>"""
    prev_card = (
        f'<a class="post-nav-item prev" href="{esc(newer["slug"])}.html"><span class="post-nav-label">← 更新的一篇</span><strong>{esc(newer["title"])}</strong></a>'
        if newer
        else '<span class="post-nav-spacer" aria-hidden="true"></span>'
    )
    next_card = (
        f'<a class="post-nav-item next" href="{esc(older["slug"])}.html"><span class="post-nav-label">更早的一篇 →</span><strong>{esc(older["title"])}</strong></a>'
        if older
        else '<span class="post-nav-spacer" aria-hidden="true"></span>'
    )
    tags_html = tag_links(post["tags"], prefix)
    layout_class = "article-layout has-toc" if toc_html else "article-layout"
    main = f"""    <main id="main" class="article-page">
      <div class="wrap">
        <nav class="breadcrumbs" aria-label="面包屑">
          <a href="{prefix}index.html">首页</a><span aria-hidden="true">/</span>
          <a href="{prefix}archive.html">文章</a><span aria-hidden="true">/</span>
          <span aria-current="page">{esc(post['category'])}</span>
        </nav>
        <div class="{layout_class}">
          <article class="article">
            <header class="article-header">
              {post_meta(post, prefix)}
              <h1>{esc(post['title'])}</h1>
              <p class="article-summary">{esc(post['summary'])}</p>
            </header>
{cover_html}
            <div class="prose article-body">
{body_html}
            </div>
            <footer class="article-footer">
              <div class="article-tags">
                <span class="article-tags-label">标签</span>
                {tags_html}
              </div>
              <a class="back-link" href="{prefix}archive.html">← 回到全部文章</a>
            </footer>
          </article>
{toc_html}
        </div>
        <nav class="post-nav" aria-label="文章导航">
          {prev_card}
          {next_card}
        </nav>
      </div>
    </main>"""
    canonical_article = absolute_url(site, post["url"])
    og_image = f"assets/{post['cover']}" if post.get("cover") else ""
    image_absolute = absolute_url(site, og_image) if og_image else ""
    ld = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": post["title"],
        "description": post["summary"],
        "datePublished": post["date"],
        "dateModified": post["date"],
        "author": {"@type": "Person", "name": site["author"]},
        "publisher": {"@type": "Organization", "name": site["name"]},
        "mainEntityOfPage": {"@type": "WebPage", "@id": canonical_article},
    }
    if image_absolute:
        ld["image"] = [image_absolute]
    extra_head = '    <script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False).replace("</", "<\\/") + "</script>"
    return page_shell(
        site,
        posts,
        active="archive",
        prefix=prefix,
        title=post["title"],
        description=post["summary"],
        canonical_path=post["url"],
        main_html=main,
        body_class="page-post",
        og_type="article",
        image_path=og_image,
        extra_head=extra_head,
    )


# ---------------------------------------------------------------------------
# 订阅与索引
# ---------------------------------------------------------------------------


def feed_xml(site: dict, posts: list[dict], reviews: list[dict]) -> str:
    base = site["base_url"].rstrip("/")
    entries = sorted(
        posts + reviews, key=lambda item: (item["date"], item["source"]), reverse=True
    )
    latest = datetime.strptime(entries[0]["date"], "%Y-%m-%d").replace(
        tzinfo=timezone(timedelta(hours=8))
    )
    items = []
    for post in entries[:30]:
        published = datetime.strptime(post["date"], "%Y-%m-%d").replace(
            tzinfo=timezone(timedelta(hours=8))
        )
        categories = "".join(f"<category>{esc(tag)}</category>" for tag in post["tags"])
        items.append(
            "      <item>\n"
            f"        <title>{esc(post['title'])}</title>\n"
            f"        <link>{esc(base + '/' + post['url'])}</link>\n"
            f'        <guid isPermaLink="true">{esc(base + '/' + post["url"])}</guid>\n'
            f"        <pubDate>{format_datetime(published)}</pubDate>\n"
            f"        <description>{esc(post['summary'])}</description>\n"
            f"        {categories}\n"
            "      </item>"
        )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>{esc(site['name'])}</title>
    <link>{esc(base + '/')}</link>
    <description>{esc(site['description'])}</description>
    <language>zh-CN</language>
    <lastBuildDate>{format_datetime(latest)}</lastBuildDate>
    <atom:link href="{esc(base + '/feed.xml')}" rel="self" type="application/rss+xml"/>
{chr(10).join(items)}
  </channel>
</rss>
"""


def sitemap_xml(
    site: dict, posts: list[dict], notes: list[dict], reviews: list[dict]
) -> str:
    dates = [post["date"] for post in posts]
    dates.extend(note["date"] for note in notes)
    dates.extend(review["date"] for review in reviews)
    latest = max(dates)
    entries = [
        ("", latest),
        ("archive.html", posts[0]["date"]),
        ("notes.html", notes[0]["date"] if notes else latest),
        ("gallery.html", latest),
        ("world.html", reviews[0]["date"] if reviews else latest),
        ("about.html", latest),
    ]
    entries.extend((post["url"], post["date"]) for post in posts)
    entries.extend((review["url"], review["date"]) for review in reviews)
    xml = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for path, lastmod in entries:
        xml.append(
            f"  <url><loc>{esc(absolute_url(site, path))}</loc><lastmod>{lastmod}</lastmod></url>"
        )
    xml.append("</urlset>\n")
    return "\n".join(xml)


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


def build_site() -> tuple[dict, list[dict], list[dict], list[dict], list[dict]]:
    site = load_site()
    posts = load_posts()
    notes = load_notes()
    reviews = load_reviews()
    gallery = load_gallery()
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)
    shutil.copytree(ASSETS, DIST / "assets")
    image_dir = CONTENT / "images"
    if image_dir.exists():
        shutil.copytree(image_dir, DIST / "assets" / "images")

    write_text(DIST / "index.html", home_page(site, posts, notes, reviews, gallery))
    write_text(DIST / "archive.html", archive_page(site, posts))
    write_text(DIST / "notes.html", notes_page(site, posts, notes))
    write_text(DIST / "gallery.html", gallery_page(site, posts, gallery))
    write_text(DIST / "world.html", world_page(site, posts, reviews))
    for review in reviews:
        write_text(DIST / "world" / f"{review['slug']}.html", review_page(site, posts, reviews, review))
    write_text(DIST / "about.html", about_page(site, posts, gallery, notes, reviews))
    for post in posts:
        write_text(DIST / "posts" / f"{post['slug']}.html", post_page(site, posts, post))
    write_text(DIST / "feed.xml", feed_xml(site, posts, reviews))
    write_text(DIST / "sitemap.xml", sitemap_xml(site, posts, notes, reviews))
    write_text(
        DIST / "robots.txt",
        "User-agent: *\nAllow: /\nSitemap: " + absolute_url(site, "sitemap.xml") + "\n",
    )
    return site, posts, notes, reviews, gallery


class PreviewHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def preview(host: str, port: int, open_browser: bool = False) -> None:
    url = f"http://{host}:{port}/"
    site, posts, notes, reviews, gallery = build_site()
    print(
        f"已生成 {len(posts)} 篇文章、{len(notes)} 条说说、{len(reviews)} 篇鉴赏、{len(gallery)} 张影像。"
    )

    def is_existing_preview() -> bool:
        try:
            with urllib.request.urlopen(url, timeout=1.5) as response:
                snippet = response.read(4096).decode("utf-8", "ignore")
                return response.status == 200 and 'content="shiguang-static-site"' in snippet
        except Exception:
            return False

    if is_existing_preview():
        print(f"预览已经在运行：{url}")
        if open_browser:
            webbrowser.open(url)
        return

    class Handler(PreviewHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(DIST), **kwargs)

    try:
        server = ThreadingHTTPServer((host, port), Handler)
    except OSError as exc:
        raise SystemExit(f"无法监听 {host}:{port}：{exc}")
    print(f"\n《{site['name']}》本地预览：{url}")
    print("按 Ctrl+C 停止预览。\n")
    if open_browser:
        timer = threading.Timer(0.8, lambda: webbrowser.open(url))
        timer.daemon = True
        timer.start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止预览。")
    finally:
        server.server_close()


def main() -> None:
    parser = argparse.ArgumentParser(description="某一般路过的灵质空间静态站点生成器")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("build", help="生成 dist/ 静态网站")
    preview_parser = commands.add_parser("preview", help="生成并在本地预览")
    preview_parser.add_argument("--port", type=int, default=4173, help="预览端口，默认 4173")
    preview_parser.add_argument("--host", default="127.0.0.1", help="监听地址，默认 127.0.0.1")
    preview_parser.add_argument("--open", action="store_true", help="启动后自动打开浏览器")
    args = parser.parse_args()

    if args.command == "build":
        site, posts, notes, reviews, gallery = build_site()
        print(
            f"《{site['name']}》已生成：{len(posts)} 篇文章、{len(notes)} 条说说、{len(reviews)} 篇鉴赏、{len(gallery)} 张影像。"
        )
        print(f"输出目录：{DIST}")
    else:
        preview(args.host, args.port, args.open)


if __name__ == "__main__":
    main()
