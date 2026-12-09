#!/usr/bin/env python3
"""linkedin_post — read public LinkedIn posts without login or an API key.

Reads only what LinkedIn itself serves to a signed-out visitor: the
server-rendered public post page and its embedded JSON-LD block.
Standard library only — no pip install, no cookies, no credentials.

Usage:
  linkedin_post.py post <url> [--json]     one post / article, full detail
  linkedin_post.py batch <file>            many posts (one URL per line,
                                           max 20, 2.5s apart, stops on
                                           the first 403/429/999)

Accepted URLs:
  https://www.linkedin.com/posts/<slug>-activity-<id>-<hash>
  https://www.linkedin.com/feed/update/urn:li:activity:<id>/
  https://www.linkedin.com/pulse/<slug>          (Article / Newsletter)

Honest limits (verified 2026-12-09, see SKILL.md):
  - Public posts only. Comments are the subset LinkedIn embeds in the
    page, not the full comment list.
  - Document/carousel posts: caption + counts only, slide content is
    not served signed-out.
  - Reposts and some Page posts may come back as an empty activity
    template; the tool reports that instead of guessing.
  - Poll options/votes are not served signed-out.
  - Profile pages are not readable (HTTP 999); there is no search or
    timeline — the tool takes a direct post URL only.
"""
import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from html.parser import HTMLParser

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

UA = "curl/8.0"
BLOCK_CODES = {403, 429, 999}
BATCH_MAX = 20
BATCH_DELAY = 2.5

ACTIVITY_RE = re.compile(r"activity[-:](\d{10,25})", re.I)
PULSE_RE = re.compile(r"linkedin\.com/pulse/", re.I)
LD_RE = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)
OG_RE = re.compile(r'<meta property="(og:[^"]+)" content="([^"]*)"')


class BlockedError(Exception):
    def __init__(self, code, url):
        super().__init__(f"HTTP {code} from LinkedIn for {url} — stopping, do not retry")
        self.code = code


def fetch(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        if e.code in BLOCK_CODES:
            raise BlockedError(e.code, url)
        return e.code, e.read().decode("utf-8", errors="replace")


def parse_ref(value):
    """Return (kind, activity_id, canonical_url). kind: post|pulse"""
    v = value.strip()
    if PULSE_RE.search(v):
        return "pulse", None, v
    m = ACTIVITY_RE.search(v)
    if m:
        aid = m.group(1)
        # Prefer the original /posts/ URL when given (same payload);
        # otherwise use the feed/update form.
        if "/posts/" in v:
            return "post", aid, v
        return "post", aid, f"https://www.linkedin.com/feed/update/urn:li:activity:{aid}/"
    if re.fullmatch(r"\d{10,25}", v):
        return "post", v, f"https://www.linkedin.com/feed/update/urn:li:activity:{v}/"
    return None, None, None


def og_tags(html):
    import html as ihtml
    return {k: ihtml.unescape(v) for k, v in OG_RE.findall(html)}


def ld_blocks(html):
    out = []
    for raw in LD_RE.findall(html):
        try:
            d = json.loads(raw)
        except ValueError:
            continue
        if isinstance(d, dict):
            out.append(d)
        elif isinstance(d, list):
            out.extend(x for x in d if isinstance(x, dict))
    return out


def counter(stats, action):
    """interactionStatistic may be a list (post) or a single dict (comment)."""
    if isinstance(stats, dict):
        stats = [stats]
    for s in stats or []:
        if action in (s.get("interactionType") or ""):
            return s.get("userInteractionCount")
    return None


def norm_author(a):
    if not isinstance(a, dict):
        return {}
    img = a.get("image")
    return {
        "name": a.get("name"),
        "url": a.get("url"),
        "type": a.get("@type"),
        "followers": counter(a.get("interactionStatistic"), "FollowAction"),
        "avatar": img.get("url") if isinstance(img, dict) else img,
    }


def norm_comments(d):
    out = []
    for c in d.get("comment") or []:
        out.append({
            "author": (c.get("author") or {}).get("name"),
            "date": c.get("datePublished"),
            "likes": counter(c.get("interactionStatistic"), "LikeAction"),
            "text": c.get("text") or "",
        })
    return out


class ArticleBodyExtractor(HTMLParser):
    """Collect text inside the Pulse article-main block."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.active = False
        self.parts = []

    def handle_starttag(self, tag, attrs):
        cls = dict(attrs).get("class") or ""
        if not self.active and "article-main" in cls:
            self.active = True
            self.depth = 1
            return
        if self.active:
            if tag in ("div", "section", "article", "figure"):
                self.depth += 1
            if tag in ("p", "h1", "h2", "h3", "h4", "li", "blockquote", "br"):
                self.parts.append("\n")

    def handle_endtag(self, tag):
        if self.active and tag in ("div", "section", "article", "figure"):
            self.depth -= 1
            if self.depth <= 0:
                self.active = False

    def handle_data(self, data):
        if self.active:
            self.parts.append(data)

    def text(self):
        raw = "".join(self.parts)
        lines = [ln.strip() for ln in raw.splitlines()]
        return "\n".join(ln for ln in lines if ln)


class ParagraphExtractor(HTMLParser):
    """Collect <p> texts (used on the embed page fallback)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_p = False
        self.buf = []
        self.paras = []

    def handle_starttag(self, tag, attrs):
        if tag == "p":
            self.in_p = True
            self.buf = []

    def handle_endtag(self, tag):
        if tag == "p" and self.in_p:
            self.paras.append("".join(self.buf).strip())
            self.in_p = False

    def handle_data(self, data):
        if self.in_p:
            self.buf.append(data)


def embed_body(activity_id):
    """Fallback: the official embed page carries the full post text."""
    url = f"https://www.linkedin.com/embed/feed/update/urn:li:activity:{activity_id}"
    status, html = fetch(url)
    if status != 200:
        return ""
    p = ParagraphExtractor()
    p.feed(html)
    paras = [x for x in p.paras if len(x) > 40]
    return max(paras, key=len) if paras else ""


def read_post(ref):
    kind, aid, url = parse_ref(ref)
    if not url:
        raise SystemExit(f"error: could not parse a LinkedIn post URL from: {ref!r}")
    status, html = fetch(url)
    if status != 200:
        return {"url": url, "activity_id": aid, "quality": "FETCH_FAILED",
                "http_status": status}
    og = og_tags(html)
    blocks = ld_blocks(html)
    # Prefer the block whose @id matches the requested activity.
    chosen = None
    for b in blocks:
        if aid and aid in (b.get("@id") or ""):
            chosen = b
            break
    if chosen is None and blocks:
        chosen = blocks[0]
    base = {"url": (chosen or {}).get("@id") or url, "activity_id": aid,
            "source_url": url}

    if chosen is None:
        if "d_public_post_jsbeacon" in html:
            base["quality"] = "BEACON_SHELL"
        elif "activity on LinkedIn" in (og.get("og:title") or ""):
            base["quality"] = "ACTIVITY_TEMPLATE"
        else:
            base["quality"] = "NO_LDJSON"
        base["note"] = ("LinkedIn served no post data signed-out for this URL "
                         "(common for reposts and some Page posts).")
        return base

    t = chosen.get("@type")
    stats = chosen.get("interactionStatistic")
    result = dict(base)
    result.update({
        "type": t,
        "date": chosen.get("datePublished"),
        "reactions": counter(stats, "LikeAction"),
        "comment_count": chosen.get("commentCount",
                                     counter(stats, "CommentAction")),
        "comments_embedded": norm_comments(chosen),
    })

    if t == "SocialMediaPosting":
        result["author"] = norm_author(chosen.get("author"))
        result["text"] = chosen.get("articleBody") or ""
        img = chosen.get("image") or {}
        result["image"] = img.get("url") if isinstance(img, dict) else None
        result["is_document"] = "feedshare-document-master-manifest" in html
        author_name = (result["author"] or {}).get("name")
        if not result["text"] and author_name == "LinkedIn Member":
            result["quality"] = "PARTIAL_REPOST"
            result["note"] = ("Degenerate repost record: no body in JSON-LD. "
                               "Trying embed fallback.")
            body = embed_body(aid) if aid else ""
            if body:
                result["text"] = body
        elif result["is_document"]:
            result["quality"] = "FULL_DOCUMENT_CAPTION"
            result["note"] = ("Document/carousel post: caption only — slide "
                               "content is not served signed-out.")
        else:
            result["quality"] = "FULL"
        return result

    if t == "VideoObject":
        result["author"] = norm_author(chosen.get("creator") or chosen.get("author"))
        result["text"] = chosen.get("description") or ""
        result["video_url"] = chosen.get("contentUrl")
        cap = chosen.get("caption") or {}
        result["caption_url"] = cap.get("contentUrl") if isinstance(cap, dict) else None
        result["thumbnail"] = chosen.get("thumbnailUrl")
        result["duration"] = chosen.get("duration")
        result["quality"] = "FULL_VIDEO"
        return result

    if t == "Article":
        result["author"] = norm_author(chosen.get("author"))
        result["title"] = og.get("og:title") or chosen.get("name")
        img = chosen.get("image") or {}
        result["image"] = img.get("url") if isinstance(img, dict) else None
        ex = ArticleBodyExtractor()
        ex.feed(html)
        result["text"] = ex.text()
        result["quality"] = "FULL_ARTICLE" if result["text"] else "PARTIAL_ARTICLE"
        return result

    # Some other schema: keep whatever text exists.
    result["author"] = norm_author(chosen.get("author") or chosen.get("creator"))
    result["text"] = (chosen.get("articleBody") or chosen.get("description")
                      or og.get("og:description") or "")
    result["quality"] = "PARTIAL_OTHER_SCHEMA"
    return result


def fmt(r):
    a = r.get("author") or {}
    lines = [
        f"### {a.get('name') or '(unknown author)'}",
        f"URL: {r.get('url')}",
        f"quality: {r.get('quality')}  type: {r.get('type')}",
    ]
    if a.get("url"):
        lines.append(f"author_url: {a['url']}  followers={a.get('followers')}")
    if r.get("date"):
        lines.append(f"date: {r['date']}")
    if r.get("title"):
        lines.append(f"title: {r['title']}")
    lines.append(f"reactions={r.get('reactions')} comments={r.get('comment_count')} "
                 f"(embedded: {len(r.get('comments_embedded') or [])})")
    if r.get("note"):
        lines.append(f"note: {r['note']}")
    if r.get("image"):
        lines.append(f"image: {r['image']}")
    if r.get("video_url"):
        lines.append(f"video: {r['video_url']}")
        lines.append(f"duration: {r.get('duration')}  thumbnail: {r.get('thumbnail')}")
        if r.get("caption_url"):
            lines.append(f"captions: {r['caption_url']}")
    lines += ["", (r.get("text") or "").strip()]
    comments = r.get("comments_embedded") or []
    if comments:
        lines += ["", f"--- embedded comments ({len(comments)}) ---"]
        for c in comments:
            lines.append(f"[{c.get('author')} · {c.get('date')} · likes={c.get('likes')}]")
            lines.append(c.get("text") or "")
            lines.append("")
    return "\n".join(lines)


def cmd_post(args):
    r = read_post(args.ref)
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        print(fmt(r))


def cmd_batch(args):
    refs = [ln.strip() for ln in open(args.file, encoding="utf-8") if ln.strip()]
    if len(refs) > BATCH_MAX:
        print(f"note: {len(refs)} URLs given, batch limit is {BATCH_MAX}; "
              f"processing the first {BATCH_MAX}.")
        refs = refs[:BATCH_MAX]
    for i, ref in enumerate(refs):
        if i:
            time.sleep(BATCH_DELAY)
        try:
            r = read_post(ref)
        except BlockedError as e:
            print(f"[{ref}] -> BLOCKED: {e}")
            break
        print(fmt(r))
        print("\n" + "-" * 72 + "\n")


def main(argv=None):
    p = argparse.ArgumentParser(prog="linkedin_post", description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    t = sub.add_parser("post", help="one post / article, full detail")
    t.add_argument("ref")
    t.add_argument("--json", action="store_true")
    t.set_defaults(fn=cmd_post)

    b = sub.add_parser("batch", help="read many posts (max 20, spaced, stops on block)")
    b.add_argument("file")
    b.set_defaults(fn=cmd_batch)

    args = p.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
