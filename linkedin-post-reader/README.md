# linkedin-post-reader

Read public LinkedIn posts **without login, cookies, or an API key** — a
read-only skill + CLI in the spirit of
[x-post-reader](https://github.com/escape9th/x-post-reader), built for
LinkedIn's very different surface.

LinkedIn serves real content to signed-out visitors on the public post page
itself. This tool fetches that page and parses the embedded JSON-LD block
(`SocialMediaPosting` / `VideoObject` / `Article`). No mirror, no account,
no credentials — Python standard library only.

## Install

Copy the folder into your skills directory (e.g. `~/.claude/skills/` or
`~/workspace/custom-skills/` for Muse), or just use the script directly:

```bash
python scripts/linkedin_post.py post <url>
python scripts/linkedin_post.py post <url> --json
python scripts/linkedin_post.py batch urls.txt   # max 20 URLs, 2.5s apart
```

Accepted URLs:

- `https://www.linkedin.com/posts/<slug>-activity-<id>-<hash>`
- `https://www.linkedin.com/feed/update/urn:li:activity:<id>/`
- `https://www.linkedin.com/pulse/<slug>` (Article / Newsletter)

## What you get (verified 2026-12-09)

| Post type | Result |
|---|---|
| Feed text/image | Full text (feed posts are capped at 3,000 chars by LinkedIn; verified complete at 2,984), author + profile URL + followers, date, reactions, comment count, embedded comment subset, direct image URL |
| Video | Text, direct MP4 URL, WebVTT captions URL, thumbnail, duration |
| Document / carousel | Caption, counts and embedded comments — slide content is **not** served signed-out |
| Company Page (standard post) | Same as a personal post; embedded comments may be empty |
| Pulse / Newsletter article | Title, author, date, counts, cover image, full body text |

Every result carries a `quality` label (`FULL`, `FULL_VIDEO`,
`FULL_DOCUMENT_CAPTION`, `FULL_ARTICLE`, `PARTIAL_*`, `ACTIVITY_TEMPLATE`,
`BEACON_SHELL`…). Reposts and some Page posts return an empty activity
template signed-out; the tool reports that instead of guessing.

## Honest limits

- Public posts only. Comments are the subset LinkedIn embeds in the page
  (e.g. 10 of 31), never the full list.
- No profile reading (HTTP 999 signed-out), no search, no timeline — a
  direct post URL is required.
- Poll options/votes are not served signed-out.
- Keep requests sparse: batch ≤ 20, ~2.5s apart, ~50–60/hour per IP; stop
  at the first 403/429/999.
- Engagement counts are point-in-time snapshots.

## Safety

Read-only. The script sends plain GET requests to `linkedin.com` only,
with no cookie jar and no credential handling of any kind. It never logs
in — using your own LinkedIn session/cookies with scrapers is exactly
what gets accounts restricted, and this tool is designed to avoid that
entirely.

## License

MIT — see [LICENSE](LICENSE).
