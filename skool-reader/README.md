# skool-reader

A Muse skill for reading Skool communities you are a member of — posts,
comments, members, search, classroom — **read-only**, built as a thin wrapper
around the open-source [catknows](https://github.com/nklsschroeer707/catknows)
library (MIT). No MCP server; just a SKILL.md and one Python CLI your Muse
agent calls directly.

## Why a wrapper?

Skool has no public API. catknows already maintains the hard parts (session
handling, WAF token, internal endpoint changes). This skill pins that library
as a dependency instead of copying it, so upstream fixes flow to you.

## Setup

1. Install catknows into a venv:

   ```sh
   python3 -m venv .venv && .venv/bin/pip install "git+https://github.com/nklsschroeer707/catknows"
   ```

2. Get your Skool Cookie header from your own logged-in browser tab
   (DevTools → Network → any skool.com request → Request Headers → `cookie`)
   and store it OUTSIDE this folder:

   ```sh
   mkdir -p ~/.skool-reader
   # paste the header into ~/.skool-reader/cookie.txt, then:
   chmod 600 ~/.skool-reader/cookie.txt
   ```

   Or set the `SKOOL_COOKIE` environment variable instead. Never commit the
   cookie anywhere — it is a full session credential for your account.

3. Run:

   ```sh
   .venv/bin/python scripts/skool.py communities
   .venv/bin/python scripts/skool.py posts <community-slug> --limit 10
   ```

## Notes

- The `aws-waf-token` inside the cookie lives only ~3–4 days; when requests
  start failing with 401/403, copy a fresh cookie header.
- Skool's Terms of Service restrict automated access. This tool only reads
  communities your own account can already see, but the account risk is
  yours — use it at a human pace.
- Not affiliated with Skool or catknows. catknows is © its contributors, MIT.
