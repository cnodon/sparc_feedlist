# /// script
# requires-python = ">=3.10"
# dependencies = ["beautifulsoup4>=4.13,<5", "lxml>=5,<7", "markdownify>=1.2,<2", "readability-lxml>=0.8.4,<0.9", "nh3>=0.2,<0.4"]
# ///
"""Extract readable content from a public URL or browser-exported HTML."""

import argparse
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from html import escape
from pathlib import Path
from urllib.parse import urldefrag, urljoin, urlsplit
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup
from markdownify import markdownify
import nh3
from readability import Document

KNOWN_FEEDS = {
    "bgr.com": "/feed/",
    "theverge.com": "/rss/index.xml",
    "cnet.com": "/rss/news/",
}
HTML_LIMIT = 20 * 1024 * 1024
IMAGE_LIMIT = 15 * 1024 * 1024
IMAGE_TYPES = {
    "image/jpeg": ".jpg", "image/png": ".png", "image/gif": ".gif",
    "image/webp": ".webp", "image/avif": ".avif", "image/bmp": ".bmp",
    "image/tiff": ".tiff", "image/x-icon": ".ico",
    "image/vnd.microsoft.icon": ".ico", "image/svg+xml": ".svg",
}
NOISE = """
    script, style, template, noscript, iframe, form, nav, aside, footer, button, svg,
    [hidden], [aria-hidden=true], [role=navigation], [role=dialog],
    .avatar, .breadcrumbs, .share-buttons, .related-posts, .entry-card,
    .articleAuthorBioFooter, .duet--article--related, .duet--content-cards--content-card,
    .duet--ledes--standard-lede-bottom,
    [data-native-ad-id], .duet--ad--native-ad-rail
"""


class ReadError(Exception):
    pass


@dataclass
class Page:
    title: str
    body: BeautifulSoup
    url: str
    base: str


def web_url(value, base=""):
    try:
        url = urljoin(base, value.strip())
        target = urlsplit(url)
        if target.scheme in {"http", "https"} and target.hostname and not target.username and not target.password:
            if not any(ord(char) < 33 for char in url):
                return url
    except ValueError:
        pass
    return ""


def fetch(url, limit=HTML_LIMIT, referer=None):
    headers = {"User-Agent": "ArticleReaderPKR/1.0"}
    if referer:
        origin = urlsplit(referer)
        headers["Referer"] = f"{origin.scheme}://{origin.netloc}/"
    with urlopen(Request(url, headers=headers), timeout=15) as response:
        content = response.read(limit + 1)
        if len(content) > limit:
            raise ReadError(f"超过 {limit // (1024 * 1024)} MiB 大小限制")
        return content, response.geturl(), response.headers.get_content_type(), response.headers.get_content_charset()


def parse(data, encoding=None):
    return BeautifulSoup(data, "lxml", from_encoding=encoding)


def fragment():
    return parse("<body></body>")


def site(url):
    return (urlsplit(url).hostname or "").removeprefix("www.")


def safe_text(value):
    return re.sub(r"([\\`*_{}\[\]<>])", r"\\\1", " ".join(value.split()))


def link(label, url):
    return f"[{safe_text(label)}](<{url.replace('<', '%3C').replace('>', '%3E')}>)"


def listings(url, limit, local_data=None):
    host = site(url)
    if local_data is None and host in KNOWN_FEEDS and urlsplit(url).path in {"", "/"}:
        url = urljoin(url, KNOWN_FEEDS[host])
    data, final_url, _, _ = fetch(url) if local_data is None else (local_data, url, "", None)
    feed = BeautifulSoup(data, "xml")
    if not feed.find(["rss", "feed", "RDF"]) and local_data is None:
        page = parse(data)
        alternate = page.select_one('link[rel~=alternate][type="application/rss+xml"][href], '
                                    'link[rel~=alternate][type="application/atom+xml"][href]')
        feed_url = web_url(alternate["href"], final_url) if alternate else ""
        if feed_url and feed_url != final_url:
            try:
                feed_data, feed_base, _, _ = fetch(feed_url)
                discovered = BeautifulSoup(feed_data, "xml")
                if discovered.find(["rss", "feed", "RDF"]):
                    feed, final_url = discovered, feed_base
            except (OSError, ReadError, ValueError):
                pass
    if feed.find(["rss", "feed", "RDF"]):
        rows = []
        for item in feed.find_all(["item", "entry"]):
            title = item.find("title")
            target = item.find("link", rel="alternate") or item.find("link", rel=False)
            if title and target:
                rows.append((title.get_text(" ", strip=True), target.get("href") or target.get_text(strip=True)))
    else:
        soup = parse(data)
        selector = (
            "main h2 a[href], main h3 a[href], article h2 a[href], article h3 a[href], "
            "main a[href]:has(h2, h3), article a[href]:has(h2, h3)"
        )
        rows = [(a.get_text(" ", strip=True), a["href"]) for a in soup.select(selector)]
    lines = []
    seen = set()
    for title, target in rows:
        absolute = web_url(target, final_url)
        if title and absolute and absolute not in seen:
            seen.add(absolute)
            lines.append(f"- {link(title, absolute)}")
            if len(lines) == limit:
                break
    if not lines:
        raise ReadError("未找到条目，可能需要浏览器渲染或公开 RSS/Atom 地址")
    return "\n".join(lines) + "\n"


def node_text(node):
    return node.get_text(" ", strip=True) if node else ""


def article_body(soup, url, selector):
    host = site(url)
    if any(marker in node_text(soup.title).lower() for marker in ("just a moment", "access denied", "verify you are human", "attention required", "robot check", "request blocked")):
        raise ReadError("网站返回了访问验证或拦截页面")
    title = node_text(soup.select_one("#activity-name, article h1, main h1, h1"))
    if not title:
        meta = soup.select_one('meta[property="og:title"]')
        title = (meta.get("content") if meta else None) or node_text(soup.title)
    if host == "mp.weixin.qq.com" and not selector:
        selector = "#js_content"
        if not soup.select_one(selector):
            raise ReadError("微信页面未返回正文区 #js_content，可能需要在浏览器中验证或登录")
        if re.search(r"^\s*(?:该内容已被发布者删除|此内容因违规无法查看|该账号已被封禁)", node_text(soup.select_one(selector))):
            raise ReadError("微信正文当前不可访问")
    if selector:
        root = soup.select_one(selector)
        if not root:
            raise ReadError(f"找不到正文选择器 {selector}")
        return title, parse(str(root))
    if host == "theverge.com":
        root = soup.select_one("article .duet--layout--entry-body")
        if root:
            output = fragment()
            cover = soup.select_one("article .duet--layout--entry-image")
            if cover:
                output.body.append(cover.extract())
            output.body.append(root.extract())
            return title, output
    if host == "cnet.com":
        root = soup.select_one("article .entry-content, article .c-article-body")
        if root:
            output = fragment()
            cover = soup.select_one("article figure.post-thumbnail")
            if cover:
                output.body.append(cover.extract())
            output.body.append(root.extract())
            return title, output
    root = soup.select_one("article.news-post") if host == "bgr.com" else None
    root = root or soup.select_one('[itemprop="articleBody"], #article-body, .article-body, .entry-content')
    if not root:
        candidate = soup.select_one("article")
        if candidate and len(soup.select("article")) == 1:
            root = candidate
    if root:
        return title, parse(str(root))
    document = Document(str(soup))
    return title or document.short_title(), parse(document.summary(html_partial=True))


def srcset_url(srcset):
    candidates = []
    for entry in srcset.split(","):
        parts = entry.strip().split()
        if parts and not parts[0].lower().startswith("data:"):
            size = parts[1] if len(parts) > 1 else "1x"
            try:
                candidates.append((float(size.rstrip("wx")), parts[0]))
            except ValueError:
                continue
    return max(candidates, default=(0, ""))[1]


def normalize(page):
    body = page.body
    for node in body.select(NOISE):
        if node.parent:
            node.decompose()
    for node in body.select("a[href]"):
        href = web_url(node["href"], page.base)
        if href:
            node["href"] = href
        else:
            node.unwrap()
    images = {}
    seen = set()
    for image in body.select("img"):
        parent = image.find_parent("picture")
        sources = parent.select("source") if parent else []
        candidates = [image.get(attr, "") for attr in ("data-src", "data-original", "data-lazy-src", "data-url")]
        candidates.extend(srcset_url(image.get(attr, "")) for attr in ("data-srcset", "srcset"))
        candidates.append(image.get("src", ""))
        candidates.extend(srcset_url(source.get("data-srcset") or source.get("srcset", "")) for source in sources)
        target = next((url for value in candidates if value and (url := web_url(value, page.base))), "")
        if not target or image.get("width") == "1" or image.get("height") == "1":
            image.decompose()
            continue
        target = urldefrag(target)[0]
        parts = urlsplit(target)
        key = parts.netloc + parts.path if parts.hostname == "platform.theverge.com" and parts.path.startswith("/wp-content/uploads/") else target
        if key in seen:
            image.decompose()
            continue
        seen.add(key)
        image["src"] = target
        images[target] = image
    for heading in body.select("h1"):
        if node_text(heading) == page.title:
            heading.decompose()
    return images


def download_images(images, page_url, folder, limit):
    if not images:
        return 0, 0
    if len(images) > limit:
        print(f"正文有 {len(images)} 张图，本次尝试前 {limit} 张，可用 --max-images 调整。", file=sys.stderr)
    folder.mkdir()

    def save(entry):
        index, url = entry
        try:
            data, _, mime, _ = fetch(url, IMAGE_LIMIT, page_url)
            if not data or mime not in IMAGE_TYPES:
                raise ReadError(f"响应不是受支持的图片（{mime}）")
            name = f"{index:03d}{IMAGE_TYPES[mime]}"
            with (folder / name).open("xb") as file:
                file.write(data)
            return url, name, None
        except (OSError, ReadError, ValueError) as error:
            return url, None, error

    saved = 0
    with ThreadPoolExecutor(max_workers=4) as executor:
        for url, name, error in executor.map(save, enumerate(list(images)[:limit], 1)):
            if error:
                print(f"图片获取失败 {url}：{error}", file=sys.stderr)
            else:
                images[url]["src"] = f"images/{name}"
                saved += 1
    return saved, len(images) - saved


def read_page(args, data):
    if data is None:
        data, source, mime, encoding = fetch(args.url)
        if mime == "text/plain":
            soup = fragment()
            pre = soup.new_tag("pre")
            pre.string = data.decode(encoding or "utf-8", errors="replace")
            soup.body.append(pre)
            return Page(Path(urlsplit(source).path).name or source, soup, source, source)
        if mime not in {"text/html", "application/xhtml+xml"}:
            raise ReadError(f"当前响应为 {mime}，请使用对应格式的读取工具")
    else:
        source, encoding = args.url, None
    soup = parse(data, encoding)
    base = soup.select_one("base[href]")
    base = (web_url(base["href"], source) if base else "") or source
    title, body = article_body(soup, source, args.selector)
    return Page(title or source, body, source, base)


def positive(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("请使用正整数")
    return number


def render(page, output_format):
    if output_format == "html":
        title = escape(page.title)
        source = escape(page.url, quote=True)
        body = nh3.clean(
            str(page.body), tags=nh3.ALLOWED_TAGS | {"article", "section", "figure", "figcaption"},
            url_schemes={"http", "https"},
        )
        return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
body {{ max-width: 46rem; margin: 2rem auto; padding: 0 1rem; font: 1rem/1.7 system-ui, sans-serif; }}
img {{ max-width: 100%; height: auto; }}
pre, table {{ overflow: auto; max-width: 100%; }}
</style>
</head>
<body>
<main>
<h1>{title}</h1>
<p><a href="{source}">查看原文</a></p>
{body}
</main>
</body>
</html>
"""
    body = markdownify(str(page.body), heading_style="ATX",
                       escape_asterisks=False, escape_underscores=False).strip()
    return f"# {safe_text(page.title)}\n\n来源 {link(page.url, page.url)}\n\n{body}\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="网页 URL，或导出 HTML 的原始 URL")
    parser.add_argument("--html", type=Path, help="读取浏览器导出的 HTML")
    parser.add_argument("--selector", help="指定正文 CSS 选择器")
    parser.add_argument("--list", type=positive, metavar="N", help="列出前 N 个条目")
    parser.add_argument("--output", type=Path, help="保存到指定目录")
    parser.add_argument("--format", choices=("markdown", "html"), default="markdown", help="正文的输出格式")
    parser.add_argument("--images", action="store_true", help="将正文图片保存到 images/")
    parser.add_argument("--no-text", action="store_true", help="只保存图片")
    parser.add_argument("--max-images", type=positive, default=300, help="每页最多尝试下载的图片数量（默认 300）")
    args = parser.parse_args()
    if not web_url(args.url):
        parser.error("请提供有效的 HTTP(S) URL")
    if args.images and not args.output:
        parser.error("--images 需要 --output")
    if args.no_text and not args.images:
        parser.error("--no-text 需要 --images")
    if args.list and (args.output or args.selector or args.format != "markdown"):
        parser.error("--list 仅用于发现条目")
    try:
        data = None
        if args.html:
            with args.html.open("rb") as file:
                data = file.read(HTML_LIMIT + 1)
            if len(data) > HTML_LIMIT:
                raise ReadError("导出的 HTML 超过 20 MiB")
        if args.list:
            print(listings(args.url, args.list, data), end="")
            return 0
        page = read_page(args, data)
        images = normalize(page)
        if not node_text(page.body) and not images:
            raise ReadError("未提取到可读正文或图片")
        failed = 0
        if args.output:
            article_path = args.output / ("article.html" if args.format == "html" else "article.md")
            folder = args.output / "images"
            if (not args.no_text and article_path.exists()) or (args.images and folder.exists()):
                raise ReadError("输出目录中已有同名文件或图片目录，请选择新目录")
            if args.no_text and not images:
                raise ReadError("页面正文没有可下载的图片")
            args.output.mkdir(parents=True, exist_ok=True)
            if args.images:
                saved, failed = download_images(images, page.url, folder, args.max_images)
                print(f"正文图片保存 {saved}/{len(images)} 张。", file=sys.stderr)
                if not saved and folder.exists():
                    folder.rmdir()
        if not args.no_text:
            result = render(page, args.format)
            if args.output:
                with article_path.open("x", encoding="utf-8") as file:
                    file.write(result)
                print(article_path)
            else:
                print(result, end="")
        return 2 if failed else 0
    except (OSError, ReadError, ValueError, SyntaxError) as error:
        print(f"读取失败：{error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
