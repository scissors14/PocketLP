# Pocket LP

[![License: AGPL-3.0](https://img.shields.io/badge/license-AGPL--3.0-blue.svg)](LICENSE) [![Release](https://img.shields.io/github/v/release/scissors14/PocketLP?include_prereleases&sort=semver)](https://github.com/scissors14/PocketLP/releases) [![Discord](https://img.shields.io/badge/Discord-join-5865F2?logo=discord&logoColor=white)](https://discord.gg/Vt6su2yw2r) [![Changelog](https://img.shields.io/badge/changelog-v0.1.0-informational)](CHANGELOG.md)

**Pocket LP** is a read-only, mobile-friendly Uniswap liquidity-provider tracker: it finds your Uniswap v3 & v4 positions across 33 chains automatically, values them in **USD and satoshis**, and tells you when collecting fees actually beats gas.

![Portfolio](marketing/store/shot-1-portfolio.png)

**Community:** [Discord &amp; channel map](https://scissors14.github.io/PocketLP/discord.html) · [GitHub Issues](https://github.com/scissors14/PocketLP/issues) · **Live demo:** https://scissors14.github.io/PocketLP/

> Not affiliated with or endorsed by Uniswap Labs. Informational only — not financial or tax advice.

## Features
- **Auto-discovery, 33 chains** — Uniswap v3 (all 33) & v4 (22 of them), incl. v4 hooks pools; deployments taken from Uniswap's official deployments feed and validated live.
- **One hero chart** — USD (solid) + sats (dashed, own scale), ranges 1D/1W/ALL (more as history builds), hover readout.
- **Gains view** — chain-linked flow adjustment that strips deposits, withdrawals & fee claims from the chart so you see real performance.
- **Fees** — to collect (in tokens), collected so far, fee income & fee APY by day/week/month/year, per-position windows only when readings are clean.
- **Collect-fees advisor** — optimal claim timing from live gas: `T* = √(730·g / (rc·λ))`, target `1.25 × max(5g, λ·T*)`; hourly “Collect fees now” alert transitions.
- **Strategies** — 7 lenses (Buffett → Moon Lander) scored against your real positions with dollar gaps.
- **History** — detected deposits/withdrawals, fee claims, opens & closes; ≥$100 flagged large.
- **Exports** — positions CSV, history CSV, fee-income CSV (Schedule 1 style), Form 8949-style CSV.
- **FAQ** — plain-English explainers with animated SVG diagrams.
- **Themes** — Dark / Light / Crypto · offline PWA & a tiny Android WebView wrapper (`android/`).

## Repo layout
```
tracker/   Python tracker: 33-chain Uniswap v3/v4 reads, ledger, report, hourly wrapper (no external deps)
web/       Static dashboard generator (monitor.py + portfolio.tpl), tests, privacy page
android/   WebView wrapper APK build (aapt2 + javac + d8, see android/build.bat)
marketing/ Store icon, feature graphic, phone screenshots, listing copy
docs/      GitHub Pages site (built page + privacy + APK)
```

## Quick start
```bash
# 1) tracker — set your wallet and sweep
export PLP_WALLET=0xYourWalletAddress
cd tracker && python track.py            # writes ~/uniswap_yield_ledger.csv, cache + report

# 2) dashboard — build the static page
mkdir -p ../web/data
cp ~/uniswap_yield_ledger.csv ~/uniswap_positions_cache.json ~/uniswap_latest_report.md ../web/data/
cd ../web && python monitor.py           # writes Pocket-LP.html (DATA embedded; no client-side APIs)
python -m unittest test_chart test_preview test_claim
```
Run `tracker/hourly.py` from cron for the hourly sweep + alert diff; the site is rebuilt from the fresh ledger and never calls third-party APIs itself (only the tracker does, via free public RPCs/price endpoints).

## License
AGPL-3.0 (see [LICENSE](LICENSE)). The code is open; the “Pocket LP” name and logo are not covered by the license. If you host a modified version as a service, AGPL requires you to publish your changes.
