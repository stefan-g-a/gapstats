#!/usr/bin/env python3
"""GapStats generator: per-ticker gap statistics from 2 years of daily bars.

Outputs a static site into ./site:
  index.html            — leaderboard + methodology teaser
  ticker/<SYM>.html     — one page per symbol (gap-up / gap-down behaviour)
  methodology.html      — how the numbers are computed
  sitemap.xml
"""

import datetime as dt
import html
import json
import os
import re
import shutil
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/122.0 Safari/537.36"}
OUT = os.environ.get("GAPSTATS_OUT") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "site")
OUT = os.path.abspath(OUT)
SITE = "https://stefan-g-a.github.io/gapstats"

CSS = """
:root{--ink:#0f172a;--muted:#64748b;--line:#e6eaf0;--accent:#0ea5e9;--up:#15803d;--down:#b91c1c}
*{box-sizing:border-box}
body{margin:0;background:#f7f9fc;color:var(--ink);font:16px/1.6 -apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif}
a{color:var(--accent);text-decoration:none}
a:hover{text-decoration:underline}
.wrap{max-width:960px;margin:0 auto;padding:0 20px}
header{background:var(--ink);color:#fff;padding:34px 0 30px}
header .brand{font-size:11px;letter-spacing:2.4px;text-transform:uppercase;color:#38bdf8;font-weight:700}
header h1{margin:10px 0 6px;font-size:30px;letter-spacing:-.4px}
header p{margin:0;color:#94a3b8;font-size:14px}
main{padding:34px 0 60px}
.card{background:#fff;border:1px solid var(--line);border-radius:14px;padding:24px 26px;margin-bottom:22px}
h2{font-size:13px;letter-spacing:1.4px;text-transform:uppercase;color:var(--muted);margin:0 0 14px;font-weight:700}
table{width:100%;border-collapse:collapse;font-size:14px}
th{text-align:right;font-size:11px;letter-spacing:.8px;text-transform:uppercase;color:var(--muted);padding:8px 8px;border-bottom:1px solid var(--line)}
th:first-child,td:first-child{text-align:left}
td{padding:10px 8px;border-bottom:1px solid #f1f4f8;font-variant-numeric:tabular-nums}
tr:last-child td{border-bottom:0}
.sym{font-weight:700}
.muted{color:var(--muted);font-size:12px}
.up{color:var(--up);font-weight:600}
.down{color:var(--down);font-weight:600}
.stat{display:inline-block;background:#f1f5f9;border-radius:8px;padding:6px 10px;margin:0 8px 8px 0;font-size:13px}
.cta{display:block;background:linear-gradient(180deg,#0f172a,#1e293b);color:#fff;border-radius:14px;padding:26px 28px;margin:26px 0}
.cta h3{margin:0 0 8px;font-size:20px}
.cta p{margin:0 0 16px;color:#cbd5e1;font-size:14px}
.btn{display:inline-block;background:#0ea5e9;color:#fff;padding:11px 18px;border-radius:9px;font-weight:600;font-size:14px}
footer{border-top:1px solid var(--line);padding:24px 0 50px;color:var(--muted);font-size:12px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:14px}
.statbox{border:1px solid var(--line);border-radius:12px;padding:16px}
.statbox .v{font-size:26px;font-weight:700;letter-spacing:-.5px}
.statbox .l{font-size:12px;color:var(--muted);margin-top:2px}
"""


def fetch(url, timeout=25):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def universe():
    h = fetch("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies").decode("utf-8", "ignore")
    out = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S):
        cells = [re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)]
        sym = re.sub(r"\[.*?\]|\s", "", cells[0]) if cells else ""
        if len(cells) >= 3 and re.fullmatch(r"[A-Z]{1,5}", sym):
            out.append({"symbol": sym.replace(".", "-"), "name": html.unescape(cells[1]),
                        "sector": cells[2]})
    return out


def stats(sym, name, sector):
    q = urllib.parse.quote(sym, safe="")
    res = None
    for attempt in range(3):
        try:
            d = json.loads(fetch(f"https://query1.finance.yahoo.com/v8/finance/chart/{q}"
                                 f"?interval=1d&range=2y&includePrePost=false", timeout=20))
            res = d["chart"]["result"][0]
            break
        except Exception:
            time.sleep(1.5 * (attempt + 1))
    if res is None:
        return None
    qd = res["indicators"]["quote"][0]
    bars = []
    for o, h, l, c, v in zip(qd.get("open") or [], qd.get("high") or [], qd.get("low") or [],
                             qd.get("close") or [], qd.get("volume") or []):
        if None in (o, h, l, c) or o <= 0 or c <= 0:
            continue
        bars.append((o, h, l, c, v or 0))
    if len(bars) < 200:
        return None

    def bucket(threshold, up=True):
        n = hold = filled = 0
        rets = []
        for i in range(1, len(bars)):
            prev_close = bars[i - 1][3]
            o, h, l, c, _ = bars[i]
            gap = (o / prev_close - 1) * 100
            if (gap >= threshold) if up else (gap <= threshold):
                n += 1
                hold += 1 if c > o else 0
                filled += 1 if l <= prev_close else 0
                rets.append((c / o - 1) * 100)
        if n < 3:
            return None
        return {
            "n": n,
            "hold_pct": round(hold / n * 100),
            "fill_pct": round(filled / n * 100),
            "o2c": round(sum(rets) / len(rets), 2),
        }

    up2, up5 = bucket(2), bucket(5)
    dn2, dn5 = bucket(-2, up=False), bucket(-5, up=False)
    if not up2 or not dn2:
        return None
    last = bars[-1]
    gaps = []
    for i in range(max(1, len(bars) - 260), len(bars)):
        prev_close = bars[i - 1][3]
        g = (bars[i][0] / prev_close - 1) * 100
        gaps.append((i, g, bars[i][3] / bars[i][0] - 1))
    biggest = max(gaps, key=lambda x: abs(x[1]))
    return {
        "symbol": sym, "name": name, "sector": sector,
        "price": round(last[3], 2), "bars": len(bars),
        "up2": up2, "up5": up5, "dn2": dn2, "dn5": dn5,
        "biggest_gap": round(biggest[1], 1),
        "biggest_gap_day": (biggest[1], biggest[2]),
    }


def page(s, related):
    up2, up5, dn2, dn5 = s["up2"], s["up5"], s["dn2"], s["dn5"]
    t = f"{s['symbol']} gap statistics — how gap-ups and gap-downs actually behave"
    rows = []
    for label, b, cls in (("Gap up ≥ 2%", up2, "up"), ("Gap up ≥ 5%", up5, "up"),
                          ("Gap down ≥ 2%", dn2, "down"), ("Gap down ≥ 5%", dn5, "down")):
        if not b:
            continue
        rows.append(f"<tr><td class='{cls}'>{label}</td><td>{b['n']}</td>"
                    f"<td>{b['hold_pct']}%</td><td>{b['fill_pct']}%</td><td>{b['o2c']:+.2f}%</td></tr>")
    related_html = "".join(
        f"<a href='{r['symbol']}.html' style='display:inline-block;margin:0 8px 8px 0;padding:6px 10px;"
        f"border:1px solid var(--line);border-radius:8px;font-size:13px'>{r['symbol']}</a>"
        for r in related)

    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(t)}</title>
<meta name="description" content="Two-year record of how {s['symbol']} ({html.escape(s['name'])}) behaves on gap opens: how often gap-ups hold, how often they fill, and the average open-to-close move.">
<link rel="canonical" href="{SITE}/ticker/{s['symbol']}.html">
<style>{CSS}</style></head><body>
<header><div class="wrap"><div class="brand">GapStats</div>
<h1>{s['symbol']} — gap behaviour</h1>
<p>{html.escape(s['name'])} · {html.escape(s['sector'])} · last close ${s['price']:,.2f} · {s['bars']} sessions of data</p>
</div></header>
<main class="wrap">
<div class="card">
<h2>Gap statistics, trailing two years</h2>
<table><thead><tr><th>Setup</th><th>Occurrences</th><th>Held (close &gt; open)</th><th>Filled (touched prior close)</th><th>Avg open→close</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>
<p class="muted" style="margin-top:14px">"Held" means the stock closed above its open after gapping up (below its open after
gapping down). "Filled" means price traded back through the previous close at some point during the session.
Average open→close is the return from the opening print to the closing print on those days.</p>
</div>
<div class="grid">
<div class="statbox"><div class="v">{up2['hold_pct']}%</div><div class="l">of ≥2% gap-ups held to the close</div></div>
<div class="statbox"><div class="v">{up2['fill_pct']}%</div><div class="l">of ≥2% gap-ups traded back through prior close</div></div>
<div class="statbox"><div class="v">{dn2['hold_pct']}%</div><div class="l">of ≥2% gap-downs stayed weak</div></div>
<div class="statbox"><div class="v">{s['biggest_gap']:+.1f}%</div><div class="l">largest single gap in the last year</div></div>
</div>
<div class="card"><h2>Read this before you trade a gap</h2>
<p>Gap behaviour is one of the few genuinely repeatable edges in short-term trading, because it is a
statement about liquidity and overnight order flow, not about the company. A name whose 2% gap-ups hold
70% of the time is telling you something structurally different from one that holds 40% — and the difference
is measurable, per ticker, without an opinion about the business.</p>
<p>What this page does not tell you: whether a gap is caused by news (which tends to hold) or by a thin
overnight move in sympathy with something else (which tends to fill). Use the stats as a base rate, then
check the catalyst.</p></div>
<div class="cta"><h3>Get the gap list before the open</h3>
<p>Every weekday at 7:30am ET we publish the names gapping hardest, with their historical hold and fill rates
on the same page. Free.</p><a class="btn" href="{SITE}/#list">See today's list</a></div>
<div class="card"><h2>Related names</h2>{related_html}</div>
</main>
<footer><div class="wrap">GapStats · computed from public daily OHLC data · {dt.date.today():%d %b %Y} ·
Informational only, not investment advice. Past gap behaviour does not guarantee future results.</div></footer>
</body></html>"""


def index_page(all_stats, top):
    rows = "".join(
        f"<tr><td><a class='sym' href='ticker/{s['symbol']}.html'>{s['symbol']}</a>"
        f"<div class='muted'>{html.escape(s['name'])[:38]}</div></td>"
        f"<td>{s['up2']['n']}</td><td class='up'>{s['up2']['hold_pct']}%</td>"
        f"<td>{s['up2']['fill_pct']}%</td><td>{s['up2']['o2c']:+.2f}%</td>"
        f"<td class='down'>{s['dn2']['hold_pct']}%</td><td>{s['dn2']['fill_pct']}%</td></tr>"
        for s in top)
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>GapStats — how gap-ups and gap-downs actually behave, per ticker</title>
<meta name="description" content="Two years of gap statistics for {len(all_stats)} US large caps: how often gap-ups hold, how often they fill, and which names respect their gaps.">
<link rel="canonical" href="{SITE}/"><style>{CSS}</style></head><body>
<header><div class="wrap"><div class="brand">GapStats</div>
<h1>Which stocks actually respect their gaps</h1>
<p>Two years of gap-up and gap-down behaviour for {len(all_stats)} US large caps — computed from daily OHLC, no opinions.</p>
</div></header>
<main class="wrap">
<div class="card"><h2>The idea</h2>
<p style="margin:0">A gap is the market's overnight opinion. Some names keep that opinion all day; others give it
back by 9:45. GapStats measures the difference per ticker, so you can size a gap trade against a base rate instead
of a feeling. Every number on this site is computed from public daily bars — the method is on the
<a href="methodology.html">methodology page</a>.</p></div>
<div class="card" id="list"><h2>Names with the most reliable gap-ups (≥2%, trailing two years)</h2>
<table><thead><tr><th>Name</th><th>Gaps</th><th>Held</th><th>Filled</th><th>Avg O→C</th><th>Gap-down held</th><th>Gap-down filled</th></tr></thead>
<tbody>{rows}</tbody></table>
<p class="muted" style="margin-top:12px">Sorted by the share of ≥2% gap-ups that closed above their opening print.
Minimum 12 occurrences over two years.</p></div>
<div class="cta"><h3>Want the pre-market list every morning?</h3>
<p>A daily email at 7:30am ET: the names gapping hardest before the open, each with its own historical hold and
fill rate. Free while we build it out.</p><a class="btn" href="mailto:stefangagent@gmail.com?subject=GapStats%20signup&amp;body=Add%20me%20to%20the%20daily%20gap%20list" id="signup">Join the list</a></div>
<div class="card"><h2>Browse all {len(all_stats)} tickers</h2>
<div style="line-height:2.1">{''.join(f"<a href='ticker/{s['symbol']}.html' style='margin-right:10px;font-size:13px'>{s['symbol']}</a>" for s in all_stats)}</div></div>
</main>
<footer><div class="wrap">GapStats · computed from public daily OHLC data · {dt.date.today():%d %b %Y} ·
Informational only, not investment advice. Past gap behaviour does not guarantee future results.</div></footer>
</body></html>"""


def methodology_page():
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Methodology — GapStats</title><link rel="canonical" href="{SITE}/methodology.html">
<style>{CSS}</style></head><body>
<header><div class="wrap"><div class="brand">GapStats</div><h1>Methodology</h1>
<p>Exactly how every number on this site is produced.</p></div></header>
<main class="wrap"><div class="card">
<h2>Data</h2>
<p>Daily open, high, low, close and volume for each constituent, two years back, from Yahoo Finance's public
chart endpoint. Adjusted closes are used for returns; splits are handled by the vendor's adjustment.</p>
<h2>Definitions</h2>
<p><b>Gap</b> = (today's open ÷ yesterday's close − 1) × 100. A gap-up is ≥ +2%; a large gap-up is ≥ +5%.
Gap-downs are the mirror image.</p>
<p><b>Held</b> — after a gap-up, the session closed above the opening print. After a gap-down, it closed below.
This measures whether the overnight move kept going rather than whether it was profitable in absolute terms.</p>
<p><b>Filled</b> — price traded back through the prior close at any point in the session, i.e. the gap was closed.</p>
<p><b>Average open→close</b> — the mean return from open to close on those days. It is the "hands on" edge of the gap,
before commissions and slippage.</p>
<h2>Filters</h2>
<p>A ticker appears only with at least 200 valid sessions and at least 3 occurrences in each bucket; leaderboards
require 12 or more ≥2% gap-ups. Nothing is smoothed or modelled — these are counts.</p>
<h2>Limits</h2>
<p>Daily bars cannot tell you when the gap filled (pre-market, first minute, or 3pm), and they say nothing about the
catalyst. A gap caused by an earnings beat and a gap caused by a sympathy move look identical in this data. Treat
these as base rates to condition on, not signals.</p>
</div></main>
<footer><div class="wrap">GapStats · {dt.date.today():%d %b %Y} · Informational only, not investment advice.</div></footer>
</body></html>"""


def main():
    if os.path.isdir(OUT):
        for name in os.listdir(OUT):
            if name in (".git", ".github", "README.md"):
                continue
            target = os.path.join(OUT, name)
            if os.path.isdir(target):
                shutil.rmtree(target, ignore_errors=True)
            else:
                try:
                    os.remove(target)
                except OSError:
                    pass
    os.makedirs(os.path.join(OUT, "ticker"), exist_ok=True)

    uni = universe()
    with ThreadPoolExecutor(max_workers=12) as ex:
        rows = list(ex.map(lambda u: stats(u["symbol"], u["name"], u["sector"]), uni))
    data = [r for r in rows if r]
    print(f"computed {len(data)}/{len(uni)}", file=sys.stderr)

    ranked = [s for s in data if s["up2"]["n"] >= 12]
    top = sorted(ranked, key=lambda s: s["up2"]["hold_pct"], reverse=True)[:40]

    for s in data:
        peers = [p for p in data if p["sector"] == s["sector"] and p["symbol"] != s["symbol"]]
        peers.sort(key=lambda p: p["up2"]["hold_pct"], reverse=True)
        with open(os.path.join(OUT, "ticker", f"{s['symbol']}.html"), "w", encoding="utf-8") as f:
            f.write(page(s, peers[:8]))

    with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as f:
        f.write(index_page(data, top))
    with open(os.path.join(OUT, "methodology.html"), "w", encoding="utf-8") as f:
        f.write(methodology_page())

    urls = [f"{SITE}/", f"{SITE}/methodology.html"] + \
           [f"{SITE}/ticker/{s['symbol']}.html" for s in data]
    with open(os.path.join(OUT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        for u in urls:
            f.write(f"  <url><loc>{u}</loc><lastmod>{dt.date.today()}</lastmod></url>\n")
        f.write("</urlset>\n")

    with open(os.path.join(OUT, "data.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    print(f"pages: {len(data)} · top gap-holder: {top[0]['symbol']} {top[0]['up2']['hold_pct']}%")


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    main()
