# Changelog

All notable changes to Pocket LP are documented here. Format: [Keep a Changelog](https://keepachangelog.com/),
versioning: [Semantic Versioning](https://semver.org/).

## [0.1.2] - 2026-12-18

### Fixed
- v3 position fee reads are pinned to a single block per snapshot — stops the transient zero / $568 glitch fee readings on the Polygon WPOL pools.
- Phantom fee claims removed: WPOL/WETH and WPOL/WBTC (Polygon) now show $0 collected (verified: no `Collect` events on-chain); "need review" flags cleared.
- History: glitch fee drops no longer counted as claims; large openings (>= $100) now appear as large deposits; pre-tracking Polygon deposits backfilled from on-chain `IncreaseLiquidity` events (USDC/WETH 2026-11-30, WPOL/WETH + WPOL/WBTC 2026-12-02).

### Added
- Hourly GitHub Pages snapshot auto-publish from the tracker PC.

## [0.1.1] - 2026-12-18

### Added
- **Telegram alert relay** — the hourly tracker now pushes the digest to Telegram (out-of-range / back-in-range,
  collect-fees-now, IL and refresh failures) whenever the alert set changes. Bot token + chat id live in a local
  `telegram_config.json` that is never committed.

## [0.1.0] - 2026-12-18

Public beta — first open-source release.

### Added
- Tracker: Uniswap **v3 across 33 chains** + **v4 (incl. hooks pools)** auto-discovery; v3 NFT enumeration,
  v4 log scan with bounded backfill and cursor; public-RPC failover, per-chain gas lookups.
- Dashboard: single hero chart with **USD + sats**, 1D / 1W / ALL ranges and hover readout; **gains view**
  (chain-linked flow adjustment strips deposits, withdrawals & claims); 1D/7d windows only when readings are clean.
- Fees: to collect, collected, fee income by day/week/month/year; fee APY on clean windows;
  gas-aware **collect-fees advisor** + hourly "**collect fees now**" alerts.
- **Strategy lenses** (7): Buffett, Barbell 80, Stable Core, Risk-Balanced, Wolf, Yield Max, Moon Lander.
- History timeline with filters and $100+ "large" markers; position detail with range bar.
- Exports: positions CSV, history CSV, fee income CSV, 8949-style CSV.
- FAQ with animated plain-English LP explainer; Dark / Light / Crypto themes.
- PWA manifest + Android WebView beta APK; GitHub Pages hosting; community site (`docs/discord.html`).
- **7-day APY explanations** per position: "Claim reset" (with return date) / "Tracking N.N/7d" / "Liquidity changed"
  instead of blanks.

### Changed
- `WALLET` in `tracker/config.py` now reads env var `PLP_WALLET`; personal paths removed (public release).

### Fixed
- Phantom fee read no longer inflates "collected" for Polygon `v3:3010204`.
- Flow-adjusted charts chain-link from raw previous value (no more ratio drift).
- Mobile layout down to 360 px; advisor/history rows stack cleanly.

[0.1.1]: https://github.com/scissors14/PocketLP/releases/tag/v0.1.1
[0.1.0]: https://github.com/scissors14/PocketLP/releases/tag/v0.1.0
