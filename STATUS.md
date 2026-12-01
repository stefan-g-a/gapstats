# GapStats — project status

Last updated: 30 November 2026

## What exists

- **Live site:** https://stefan-g-a.github.io/gapstats/ (HTTP 200, deployed from `main` via GitHub Pages)
- **Pages:** 452 per-ticker pages (`/ticker/<SYM>.html`), a leaderboard (`/index.html`), a methodology page
  and `data.json` — 454 URLs in `sitemap.xml`
- **Data:** public daily OHLC from the Yahoo chart endpoint, recomputed on every build
- **Automation:** `.github/workflows/rebuild.yml` rebuilds and commits every Monday 11:15 UTC
- **Repo:** github.com/stefan-g-a/gapstats

## What is missing before it is a business

| Gap | Why it matters | Owner |
|---|---|---|
| No analytics | No idea whether anyone visits, what they read, or where they come from | Paul (account) |
| Not submitted to Search Console / Bing | The sitemap is not known to either engine; nothing is being indexed on purpose | Paul (account) |
| No custom domain | `*.github.io` is a weak trust signal and you do not control the URL | Paul (decision) |
| Ticker pages are ~410 words from one template, no schema markup | Thin for a finance (YMYL) query set; Google has no reason to rank 452 near-identical pages | Me |
| No audience capture | Ads and affiliate only work at traffic levels this has not reached; an email list is the asset | Me + Paul |
| No distribution | Nothing links to it. A site with no links is invisible regardless of quality | Me |

## Phase plan

1. **Instrument** — analytics, Search Console, Bing, confirm indexation. *Blocked on Paul's accounts.*
2. **Depth** — per-ticker pages get the last 10 gaps with dates and outcomes, sector comparison,
   and schema markup. Fewer, better pages beat 452 stubs.
3. **Distribution** — the Monday rebuild already produces fresh numbers; turn it into a weekly
   post/newsletter that links to the site, and seed the communities that already argue about gaps.
4. **Monetization** — email capture first (own the audience), then a light affiliate or a paid tier.
   Not before traffic.

## Honest read

The build is done; the business is not started. Programmatic statistics pages in a finance niche are a
hard sell in 2026 — the ceiling is low unless the pages carry something a reader cannot get elsewhere
(the per-ticker history and the "does this gap fill" verdict are that thing). The alternative, and
arguably the better business, is to keep the site as the free calling card and sell the weekly read
that comes out of the same data.
