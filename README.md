# GapStats

Per-ticker gap statistics for US large caps: how often gap-ups hold, how often they fill,
and the average open-to-close move on those days. Every number is computed from public
daily OHLC data (Yahoo Finance chart endpoint) — no opinions, no modelling.

Pages
- `/index.html` — leaderboard of names whose gap-ups hold most reliably
- `/ticker/<SYM>.html` — one page per symbol (464 built)
- `/methodology.html` — exact definitions and limits
- `/sitemap.xml`, `/data.json` — for indexing and reuse

Rebuild: `python build_site.py` (regenerates every page from fresh daily bars).

Informational only. Not investment advice.
