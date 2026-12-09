---
name: skool-reader
description: Read Skool communities the user is a member of — posts, post detail, comments, members, search, classroom, about — through the open-source catknows library (MIT), using the user's own Skool session cookie. Read-only, Muse-only (no MCP server). Use when the user pastes a Skool link or asks about content inside a Skool community they belong to. For public groups only, the signed-out skool reading in the research notes may suffice; this skill is the member layer.
---

# Skool Reader (member layer, via catknows)

Wraps the open-source **catknows** library (https://github.com/nklsschroeer707/catknows, MIT)
instead of reimplementing Skool's internal API. Read-only: this skill never calls
any catknows write method.

## Requirements

- Python environment with catknows installed. On Coach Bill's Muse VM that is:
  `~/workspace/catknows-install/catknows/.venv/bin/python` (catknows 0.2.0, editable install).
  Elsewhere: create a venv and `pip install "git+https://github.com/nklsschroeer707/catknows"`.
- A Skool session cookie (the user's OWN account). The script reads it from
  env `SKOOL_COOKIE` or `~/.skool-reader/cookie.txt` (chmod 600). The cookie
  file must NEVER live inside this skill folder or any git repo.

## Commands

Run with the catknows venv python:

```
PY=~/workspace/catknows-install/catknows/.venv/bin/python
$PY scripts/skool.py communities [--json]
$PY scripts/skool.py posts <slug> [--limit 25] [--sort activity|new|top_week|...] [--category NAME] [--author NAME] [--json]
$PY scripts/skool.py post <slug> <post_name>          # full JSON detail
$PY scripts/skool.py comments <post_id> <group_id>    # full JSON
$PY scripts/skool.py members <slug> [--limit 25] [--json]
$PY scripts/skool.py search <slug> "<query>" [--kind posts|members]
$PY scripts/skool.py about <slug>
$PY scripts/skool.py classroom <slug>
```

Start with `communities` when you don't know the slug — every other command
needs one. Post URLs look like `skool.com/<slug>/<post_name>`; the post's
numeric ids for `comments` come from `posts --json` output.

## Session notes (verified against catknows 0.2.0)

- The cookie header must contain `auth_token` (long-lived, ~1 year) — without
  it the script exits with a clear error before any request.
- The same header's `aws-waf-token` only lives ~3–4 days. When Skool starts
  refusing requests (401/403), the fix is a FRESH cookie header copied from a
  logged-in skool.com tab (DevTools → Network → any skool.com request →
  Request Headers → `cookie`). Do not retry in a loop; ask the user for a
  fresh cookie.
- Skool has no public API; this uses its internal endpoints through the
  user's own session. Skool's ToS restricts automated access — the account
  risk sits with the account owner. Read at a human pace, small limits,
  never poll.
- A 404 usually means "not a member of that community", not "does not exist".

## Safety

- Never print, echo, log or commit the cookie. Never put it in chat output,
  memory files or the GitHub repo.
- Read-only only. Posting, commenting, liking, DM sending and member
  management are out of scope for this skill even though catknows supports
  some of them.
