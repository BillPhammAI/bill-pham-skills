---
name: x-post-reader
description: Read and browse X/Twitter without login or an API key - read a post (including long-form X Articles), unroll threads, read replies and comments, list a user's recent posts, see trending topics, and search posts. Use when the user pastes an x.com or twitter.com link and asks what it says, asks to summarise or rewrite it, or when fetching an X URL returns an empty page, a login wall, or a "fetch failed" error.
---

# Read & Browse X/Twitter

## Overview

Never fetch `x.com` pages directly — they are a JavaScript shell behind a
login wall and return nothing to a plain HTTP client. Use the free public
mirror API (FxEmbed / fxtwitter) instead, with vxtwitter and Twitter's
syndication endpoint as fallbacks for a single post. No key, no login, no
cookies. Standard library only. This is a Muse-native rewrite
(2026-12-09) of the original third-party skill, kept to the commands that
are actually used.

## When to use

- The user pastes an `x.com` / `twitter.com` link and asks what it says
- Reading the **comments / replies** under a post
- Unrolling a **thread**
- Looking at a **user's recent posts** (their timeline) or their profile
- Seeing what's **trending**
- **Searching** for posts or people
- Batch-reading a list of URLs

Do NOT use for: posting/tweeting, liking, following or DMs (read-only),
or Bluesky.

## Use the bundled script

```bash
python scripts/xpost.py tweet <url-or-id> [--json]
python scripts/xpost.py thread <url-or-id>
python scripts/xpost.py replies <url-or-id> --count 20
python scripts/xpost.py timeline <handle> --count 20
python scripts/xpost.py user <handle>
python scripts/xpost.py trending --count 20
python scripts/xpost.py search "query" --count 20
python scripts/xpost.py search-users "query"
python scripts/xpost.py batch urls.txt
```

## Endpoints (all GET, base `https://api.fxtwitter.com/2`)

| Want | Endpoint |
|---|---|
| One post, full detail (incl. X Article body, media, views) | `https://api.fxtwitter.com/i/status/<id>` (v1) |
| Thread unrolled | `/2/thread/<id>` |
| Thread + **replies** | `/2/conversation/<id>` |
| User's posts (timeline) | `/2/profile/<handle>/statuses?count=N` |
| Profile | `/2/profile/<handle>` |
| Trending | `/2/trends?count=N` |
| Search posts / people | `/2/search?q=...` · `/2/search/users?q=...` |

Response shapes:
- single post: `{"tweet": {...}}` on v1 (the `tweet` subcommand uses v1 —
  the v2 `status` object has no `views`/`media`/`article`)
- conversation: `{"status": {...}, "thread": [...], "replies": [...]}`
- lists: `{"results": [...], "cursor": {"bottom": "..."}}`

## Common mistakes

- Fetching `x.com` directly → empty JS shell / `fetch failed`. Use the mirror.
- `search` returning 404/empty — the free index is shallow. Do not treat
  empty as "nothing exists"; fall back to reading a specific post or a
  user's timeline.
- On Windows, PowerShell `>` redirect re-encodes output to UTF-16; capture
  stdout directly, or pipe `| Out-File -Encoding utf8`.

## Rate limits

Mirror limit is ~1000 requests/minute per IP. Engagement counts are
point-in-time snapshots.
