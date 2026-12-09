---
name: linkedin-post-reader
description: Read public LinkedIn content without login or an API key - read a feed post (text/image), a video post (with direct MP4 and captions), a document/carousel post caption, a company Page post, or a Pulse/Newsletter article, including the author, publish date, reaction and comment counts, and the subset of comments LinkedIn embeds in the public page. Use when the user pastes a linkedin.com/posts, /feed/update or /pulse link and asks what it says, asks to summarise or rewrite it, or when fetching a LinkedIn URL returns a login wall or an empty page.
---

# Read Public LinkedIn Posts

## Overview

Never log in to LinkedIn, and never use the user's account, cookies or an
API key. LinkedIn serves real content to signed-out visitors on the public
post page itself — fetch that page directly and parse the embedded JSON-LD
block (`SocialMediaPosting` / `VideoObject` / `Article`). No mirror exists
or is needed. Standard library only; the script sends no cookies and no
credentials, only plain GET requests to `linkedin.com`.

## When to use

- The user pastes a `linkedin.com/posts/...`, `/feed/update/urn:li:activity:...`
  or `/pulse/...` link and asks what it says
- Summarising or rewriting someone else's LinkedIn post/article (e.g. into
  the user's own Vietnamese LinkedIn draft — the user posts it themselves)
- Reading the embedded comments under a public post

Do NOT use for: posting/commenting/messaging (read-only), reading profiles
(LinkedIn returns HTTP 999 signed-out), search, timelines, or finding an
author's posts — the tool takes a direct post URL only.

## Use the bundled script

```bash
python scripts/linkedin_post.py post <url>
python scripts/linkedin_post.py post <url> --json
python scripts/linkedin_post.py batch urls.txt   # max 20, 2.5s apart
```

Every result carries a `quality` label — report it, do not hide it:

| quality | meaning |
|---|---|
| `FULL` | feed text/image post, full body from JSON-LD |
| `FULL_VIDEO` | video post: body + direct MP4 + caption (WebVTT) URLs |
| `FULL_DOCUMENT_CAPTION` | document/carousel: caption + counts only, slide content is NOT served signed-out |
| `FULL_ARTICLE` | Pulse/Newsletter article, body extracted from the page's article block |
| `PARTIAL_REPOST` / `PARTIAL_OTHER_SCHEMA` / `PARTIAL_ARTICLE` | degraded record; whatever text exists is returned, flagged |
| `ACTIVITY_TEMPLATE` / `BEACON_SHELL` / `NO_LDJSON` | LinkedIn served no post data signed-out (common for reposts and some Page posts) — say so plainly, do not retry repeatedly |
| `FETCH_FAILED` / blocked (403/429/999) | stop; do not retry, do not switch IPs or proxies |

## What you get (verified 2026-12-09)

- Feed post: full text (feed posts are capped at 3,000 characters by
  LinkedIn; verified complete at 2,984), author name + profile URL +
  avatar + follower count, publish date, total reactions, comment count,
  the **embedded subset** of comments (e.g. 10 of 31) with author, date,
  text and per-comment likes, and the direct image URL.
- Video post: text, direct MP4 URL, WebVTT captions URL, thumbnail, duration.
- Page post (standard text/image): same as a personal post, author is the
  Organization; its embedded comment subset may be empty even when the
  comment count is not.
- Pulse article: title, author, date, counts, cover image, full body text.

## Common mistakes

- Scraping the raw page text instead of the JSON-LD block whose `@id`
  matches the requested URL — the page also embeds *recommended* posts,
  whose counts (e.g. 3,056 reactions) are easily mistaken for the target's.
- Treating the embedded comments as all comments. Always state
  "embedded X of Y".
- Retrying an `ACTIVITY_TEMPLATE` / beacon result — it is per-post, not
  per-IP; retrying does not help.
- Fetching `linkedin.com/in/...` profiles — they return HTTP 999 signed-out.

## Rate limits

Keep it sparse: batch at most 20 URLs, ~2.5s between requests, roughly
50–60 requests/hour per IP. A live test of 37 consecutive requests plus
~25 more in the same session hit no block, but stop at the first
403/429/999 and report it. Engagement counts are point-in-time snapshots.
