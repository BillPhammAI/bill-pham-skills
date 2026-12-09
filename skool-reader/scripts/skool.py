#!/usr/bin/env python3
"""skool-reader — read Skool communities you are a member of, via the
open-source catknows library (MIT), for Muse only. READ-ONLY.

Session: your own Skool Cookie header, taken from (first match wins):
  1. env var SKOOL_COOKIE
  2. file ~/.skool-reader/cookie.txt   (keep it chmod 600, NEVER commit it)
The cookie is never printed, logged or sent anywhere except skool.com
through the catknows client.
"""
import argparse
import json
import os
import sys
from pathlib import Path

COOKIE_FILE = Path.home() / ".skool-reader" / "cookie.txt"


def load_cookie():
    env = os.environ.get("SKOOL_COOKIE", "").strip()
    if env:
        return env
    if COOKIE_FILE.exists():
        return COOKIE_FILE.read_text(encoding="utf-8").strip()
    return ""


def get_client():
    try:
        from catknows import SkoolClient, session_from_cookie
    except ImportError:
        sys.exit(
            "ERROR: catknows library not installed for this Python.\n"
            "Install it (see SKILL.md): pip install from "
            "https://github.com/nklsschroeer707/catknows"
        )
    cookie = load_cookie()
    if not cookie:
        sys.exit(
            "ERROR: no Skool session found. Set SKOOL_COOKIE or write your "
            f"Cookie header to {COOKIE_FILE} (chmod 600)."
        )
    session = session_from_cookie(cookie)
    if not session.is_valid:
        sys.exit(
            "ERROR: the stored cookie has no auth_token — it is incomplete "
            "or expired. Provide a fresh Cookie header from a logged-in "
            "skool.com tab."
        )
    return SkoolClient(session)


def emit(data, as_json, render):
    if as_json:
        print(json.dumps(data, ensure_ascii=False, indent=2, default=str))
    else:
        render(data)


def cmd_communities(args):
    from catknows import normalize
    client = get_client()
    groups = client.self_groups()
    my_id = (client.self_user() or {}).get("id", "")
    rows = [normalize.my_community(g, my_id) for g in groups]

    def render(rows):
        for r in rows:
            print(f"- {r.get('name')}  (slug: {r.get('slug')}, role: {r.get('role')}, "
                  f"members: {r.get('members')})")
    emit(rows, args.json, render)


def cmd_posts(args):
    from catknows import normalize
    client = get_client()
    if args.author:
        handle = client.resolve_member(args.slug, args.author)["name"]
        trees = client.posts_by(args.slug, handle, limit=args.limit)
    else:
        category_id = client.resolve_category(args.slug, args.category) if args.category else ""
        trees = client.posts(args.slug, limit=args.limit, sort=args.sort,
                             category_id=category_id)
    rows = [normalize.post(t) for t in trees]

    def render(rows):
        for r in rows:
            print(f"## {r.get('title')}")
            print(f"by {r.get('author')} · {r.get('created_at')} · "
                  f"upvotes {r.get('upvotes')} · comments {r.get('comments')}")
            content = (r.get('content') or '').strip()
            if content:
                print(content[:2000])
            print(f"url: {r.get('url')}\n")
    emit(rows, args.json, render)


def cmd_post(args):
    client = get_client()
    data = client.post_detail(args.slug, args.post_name)
    emit(data, True, lambda d: print(json.dumps(d, ensure_ascii=False, indent=2, default=str)))


def cmd_comments(args):
    client = get_client()
    data = client.comments(args.post_id, args.group_id)
    emit(data, True, lambda d: print(json.dumps(d, ensure_ascii=False, indent=2, default=str)))


def cmd_members(args):
    from catknows import normalize
    client = get_client()
    result = client.members(args.slug, limit=args.limit)
    users = result.users if hasattr(result, 'users') else result
    rows = [normalize.member(u) for u in users]

    def render(rows):
        for r in rows:
            print(f"- {r.get('name')} (@{r.get('username')}) · {r.get('role')} · "
                  f"points {r.get('points')}")
    emit(rows, args.json, render)


def cmd_search(args):
    client = get_client()
    data = client.search(args.slug, args.query, kind=args.kind)
    emit(data, True, lambda d: print(json.dumps(d, ensure_ascii=False, indent=2, default=str)))


def cmd_about(args):
    client = get_client()
    data = client.community_about(args.slug)
    emit(data, True, lambda d: print(json.dumps(d, ensure_ascii=False, indent=2, default=str)))


def cmd_classroom(args):
    client = get_client()
    data = client.classroom_courses(args.slug)
    emit(data, True, lambda d: print(json.dumps(d, ensure_ascii=False, indent=2, default=str)))


def main():
    p = argparse.ArgumentParser(prog='skool', description='Read Skool via catknows (read-only)')
    sub = p.add_subparsers(dest='cmd', required=True)

    sp = sub.add_parser('communities'); sp.add_argument('--json', action='store_true'); sp.set_defaults(fn=cmd_communities)
    sp = sub.add_parser('posts')
    sp.add_argument('slug'); sp.add_argument('--limit', type=int, default=25)
    sp.add_argument('--sort', default='activity'); sp.add_argument('--category', default='')
    sp.add_argument('--author', default=''); sp.add_argument('--json', action='store_true')
    sp.set_defaults(fn=cmd_posts)
    sp = sub.add_parser('post'); sp.add_argument('slug'); sp.add_argument('post_name'); sp.set_defaults(fn=cmd_post)
    sp = sub.add_parser('comments'); sp.add_argument('post_id'); sp.add_argument('group_id'); sp.set_defaults(fn=cmd_comments)
    sp = sub.add_parser('members'); sp.add_argument('slug'); sp.add_argument('--limit', type=int, default=25)
    sp.add_argument('--json', action='store_true'); sp.set_defaults(fn=cmd_members)
    sp = sub.add_parser('search'); sp.add_argument('slug'); sp.add_argument('query')
    sp.add_argument('--kind', default='posts'); sp.set_defaults(fn=cmd_search)
    sp = sub.add_parser('about'); sp.add_argument('slug'); sp.set_defaults(fn=cmd_about)
    sp = sub.add_parser('classroom'); sp.add_argument('slug'); sp.set_defaults(fn=cmd_classroom)

    args = p.parse_args()
    try:
        args.fn(args)
    except SystemExit:
        raise
    except Exception as e:
        msg = str(e)
        if '404' in msg:
            sys.exit(f"ERROR: Skool returned 404 — either the community/post does not exist, "
                     f"or your account is not a member of it. ({msg[:200]})")
        if '401' in msg or '403' in msg:
            sys.exit(f"ERROR: Skool refused the session (expired cookie or WAF token). "
                     f"Provide a fresh Cookie header. ({msg[:200]})")
        sys.exit(f"ERROR: {msg[:400]}")


if __name__ == '__main__':
    main()
