#!/usr/bin/env python3
"""xpost — read and browse X/Twitter without login or an API key.

Written for Muse (2026-12-09), standard library only. X itself serves
nothing useful to a signed-out plain HTTP client (JavaScript shell +
login wall), so this tool reads through the free public FxEmbed mirror
(api.fxtwitter.com), with vxtwitter and Twitter's syndication endpoint
as fallbacks for a single post. No key, no login, no cookies.

Usage:
  xpost.py tweet <url-or-id> [--json]      one post, full detail (incl.
                                           X Article body, media, views)
  xpost.py thread <url-or-id>             unroll a thread
  xpost.py replies <url-or-id> [--count N] thread + the comment section
  xpost.py timeline <handle> [--count N]  a user's recent posts
  xpost.py user <handle>                  profile
  xpost.py trending [--count N]           trending topics
  xpost.py search <query> [--count N]     search posts (shallow index,
                                           may return empty — that does
                                           not mean nothing exists)
  xpost.py search-users <query>           search people
  xpost.py batch <file>                   many posts (one URL per line)

Read-only: no posting, liking, following or DMs. Engagement counts are
point-in-time snapshots from the mirror (~1000 requests/minute limit).
"""
import argparse
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

UA = "curl/8.0"
V1 = "https://api.fxtwitter.com"
V2 = "https://api.fxtwitter.com/2"
VX = "https://api.vxtwitter.com"
SYND = "https://cdn.syndication.twimg.com/tweet-result"

URL_RE = re.compile(
    r"(?:https?://)?(?:www\.|mobile\.)?(?:x|twitter)\.com/"
    r"([A-Za-z0-9_]{1,20})/status/(\d{10,25})", re.I)
ID_RE = re.compile(r"^\d{10,25}$")


def get_json(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def parse_ref(value):
    v = value.strip()
    m = URL_RE.search(v)
    if m:
        return m.group(1), m.group(2)
    if ID_RE.match(v):
        return None, v
    return None, None


# ---------------- single post (v1: full detail) ------------------------------

def fetch_tweet(ref):
    handle, tid = parse_ref(ref)
    if not tid:
        raise SystemExit(f"error: could not parse a tweet id from: {ref!r}")
    attempts = [
        ("fxtwitter", f"{V1}/{handle}/status/{tid}" if handle else f"{V1}/i/status/{tid}"),
        ("vxtwitter", f"{VX}/{handle}/status/{tid}" if handle else f"{VX}/i/status/{tid}"),
        ("syndication", f"{SYND}?id={tid}&lang=en&token=a"),
    ]
    errors = []
    for name, url in attempts:
        try:
            d = get_json(url)
        except (urllib.error.URLError, urllib.error.HTTPError, ValueError) as e:
            errors.append(f"{name}: {e}")
            continue
        if name == "syndication":
            if d.get("__typename") == "Tweet":
                return name, normalise_syndication(d)
        elif d.get("tweet"):
            return name, d["tweet"]
        else:
            errors.append(f"{name}: empty response")
    raise SystemExit("error: all tweet sources failed.\n  " + "\n  ".join(errors))


def normalise_syndication(d):
    u = d.get("user") or {}
    return {
        "url": f"https://x.com/{u.get('screen_name')}/status/{d.get('id_str')}",
        "id": d.get("id_str"),
        "text": d.get("full_text") or d.get("text") or "",
        "created_at": d.get("created_at"),
        "likes": d.get("favorite_count"),
        "retweets": d.get("retweet_count"),
        "replies": d.get("conversation_count"),
        "author": {"name": u.get("name"), "screen_name": u.get("screen_name"),
                   "followers": u.get("followers_count")},
        "media": d.get("media"),
    }


def article_text(article):
    if not article:
        return ""
    blocks = (article.get("content") or {}).get("blocks") or []
    parts = [f"### {article.get('title', '')}"]
    parts += [b.get("text") or "" for b in blocks]
    return "\n\n".join(p for p in parts if p)


def fmt_tweet(source, t):
    a = t.get("author") or {}
    lines = [
        f"### {a.get('name')} (@{a.get('screen_name')})",
        f"URL: {t.get('url')}  (source: {source})",
    ]
    if t.get("created_at"):
        lines.append(f"created: {t['created_at']}")
    lines.append(
        f"likes={t.get('likes')} reposts={t.get('retweets')} replies={t.get('replies')} "
        f"quotes={t.get('quotes')} bookmarks={t.get('bookmarks')} views={t.get('views')}")
    lines += ["", (t.get("text") or "").strip()]
    art = article_text(t.get("article"))
    if art:
        lines += ["", "--- long-form post (X Article) ---", art]
    q = t.get("quote")
    if q:
        qa = q.get("author") or {}
        lines += ["", f"> quoted @{qa.get('screen_name')}: {q.get('text')}"]
    media = t.get("media") or {}
    for kind in ("videos", "photos"):
        for item in media.get(kind) or []:
            lines.append(f"media[{kind}]: {item.get('url')}")
    return "\n".join(lines)


# ---------------- browse endpoints (v2) --------------------------------------

def status_line(s, full=False):
    a = s.get("author") or {}
    txt = (s.get("text") or "").strip().replace("\n", " ")
    meta = [f"{k}={s[k]}" for k in ("likes", "reposts", "replies", "bookmarks")
            if s.get(k) is not None]
    if s.get("created_at"):
        meta.append(str(s["created_at"])[:16])
    head = f"@{a.get('screen_name', '?')} ({s.get('id')})"
    if meta:
        head += "  [" + ", ".join(meta) + "]"
    return head + f"\n    {txt if full else txt[:200]}"


def cursor_hint(d):
    bottom = (d.get("cursor") or {}).get("bottom")
    return f"(more available: --cursor {bottom})" if bottom else ""


def need_id(ref):
    _, tid = parse_ref(ref)
    if not tid:
        raise SystemExit(f"error: bad ref {ref!r}")
    return tid


# ---------------- commands ---------------------------------------------------

def cmd_tweet(args):
    source, t = fetch_tweet(args.ref)
    if args.json:
        print(json.dumps(t, ensure_ascii=False, indent=2))
    else:
        print(fmt_tweet(source, t))


def cmd_thread(args):
    d = get_json(f"{V2}/thread/{need_id(args.ref)}")
    thread = d.get("thread") or []
    print(f"thread: {len(thread)} posts")
    for s in thread:
        print(status_line(s, full=True))
        print()


def cmd_replies(args):
    d = get_json(f"{V2}/conversation/{need_id(args.ref)}")
    root = d.get("status")
    if root:
        print(f"### ROOT POST: {status_line(root, full=True)}\n")
    thread = d.get("thread") or []
    if thread:
        print(f"--- thread ({len(thread)}) ---")
        for s in thread:
            print(status_line(s, full=True))
        print()
    replies = d.get("replies") or []
    print(f"--- replies ({len(replies)}) ---")
    for s in replies[: args.count]:
        print(status_line(s, full=True))
        print()
    print(cursor_hint(d))


def cmd_timeline(args):
    h = args.handle.lstrip("@")
    q = urllib.parse.urlencode({"count": args.count})
    d = get_json(f"{V2}/profile/{h}/statuses?{q}")
    res = d.get("results") or []
    print(f"@{h}: {len(res)} posts")
    for s in res:
        print(status_line(s))
    print(cursor_hint(d))


def cmd_user(args):
    h = args.handle.lstrip("@")
    d = get_json(f"{V2}/profile/{h}")
    print(json.dumps(d.get("user") or d, ensure_ascii=False, indent=2))


def cmd_trending(args):
    d = get_json(f"{V2}/trends?count={args.count}")
    for t in d.get("trends") or []:
        print(f"- {t.get('name')}  ({t.get('context', '')})")


def cmd_search(args):
    q = urllib.parse.urlencode({"q": args.query, "count": args.count, "feed": args.feed})
    try:
        d = get_json(f"{V2}/search?{q}")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            print("no results (the free search index is shallow; empty does not mean nothing exists)")
            return
        raise
    res = d.get("results") or []
    print(f"search '{args.query}': {len(res)} results")
    for it in res:
        print(status_line(it.get("status") or it))
    print(cursor_hint(d))


def cmd_search_users(args):
    q = urllib.parse.urlencode({"q": args.query, "count": args.count})
    d = get_json(f"{V2}/search/users?{q}")
    for it in d.get("results") or []:
        u = it.get("user") or it
        print(f"  @{u.get('screen_name')}  {u.get('name')}  followers={u.get('followers')}")


def cmd_batch(args):
    refs = [ln.strip() for ln in open(args.file, encoding="utf-8") if ln.strip()]
    for ref in refs:
        try:
            source, t = fetch_tweet(ref)
            print(fmt_tweet(source, t))
        except SystemExit as e:
            print(f"[{ref}] -> {e}")
        print("\n" + "-" * 72 + "\n")


def main(argv=None):
    p = argparse.ArgumentParser(prog="xpost", description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    t = sub.add_parser("tweet", help="one post, full detail")
    t.add_argument("ref")
    t.add_argument("--json", action="store_true")
    t.set_defaults(fn=cmd_tweet)

    th = sub.add_parser("thread", help="unroll a thread")
    th.add_argument("ref")
    th.set_defaults(fn=cmd_thread)

    r = sub.add_parser("replies", help="thread + comments")
    r.add_argument("ref")
    r.add_argument("--count", type=int, default=20)
    r.set_defaults(fn=cmd_replies)

    tl = sub.add_parser("timeline", help="a user's recent posts")
    tl.add_argument("handle")
    tl.add_argument("--count", type=int, default=20)
    tl.set_defaults(fn=cmd_timeline)

    u = sub.add_parser("user", help="profile")
    u.add_argument("handle")
    u.set_defaults(fn=cmd_user)

    tr = sub.add_parser("trending", help="trending topics")
    tr.add_argument("--count", type=int, default=20)
    tr.set_defaults(fn=cmd_trending)

    s = sub.add_parser("search", help="search posts (may return empty)")
    s.add_argument("query")
    s.add_argument("--count", type=int, default=20)
    s.add_argument("--feed", default="latest", choices=["latest", "top"])
    s.set_defaults(fn=cmd_search)

    su = sub.add_parser("search-users", help="search people")
    su.add_argument("query")
    su.add_argument("--count", type=int, default=20)
    su.set_defaults(fn=cmd_search_users)

    b = sub.add_parser("batch", help="read many posts (one URL/id per line)")
    b.add_argument("file")
    b.set_defaults(fn=cmd_batch)

    args = p.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
