# x-post-reader

Read and browse X/Twitter **without login or an API key** — a read-only
skill + CLI for Muse, written from scratch (Python standard library
only) in the same style as
[linkedin-post-reader](../linkedin-post-reader/).

X serves nothing useful to a signed-out plain HTTP client (JavaScript
shell + login wall), so unlike LinkedIn there is no direct page to parse:
this tool reads through the free public FxEmbed mirror
(`api.fxtwitter.com`), with vxtwitter and Twitter's syndication endpoint
as fallbacks for a single post.

## Usage

```bash
python scripts/xpost.py tweet <url-or-id> [--json]   # incl. X Article body, media, views
python scripts/xpost.py thread <url-or-id>
python scripts/xpost.py replies <url-or-id> --count 20
python scripts/xpost.py timeline <handle> --count 20
python scripts/xpost.py user <handle>
python scripts/xpost.py trending --count 20
python scripts/xpost.py search "query" --count 20    # shallow index, may be empty
python scripts/xpost.py search-users "query"
python scripts/xpost.py batch urls.txt
```

## Honest limits

- Read-only: no posting, liking, following, DMs.
- Search runs on the mirror's free index — shallow, often empty; empty
  does not mean nothing exists.
- Engagement counts are point-in-time snapshots; mirror rate limit is
  ~1000 requests/minute per IP.
- If the mirror goes down, this tool has no other no-login route to X —
  that is the structural difference from the LinkedIn reader.

## License

MIT — see the repository root [LICENSE](../LICENSE).
