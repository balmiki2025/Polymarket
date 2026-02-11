# Polymarket 15m Observer Bot (MVP)

This repository contains a **read-only, latency-aware observer** for Polymarket 15-minute crypto markets.

It implements the engineering foundation:
- CEX ticks (Coinbase/Binance WS or mock)
- Polymarket 15m market discovery
- Polymarket market-channel orderbook tops (or mock)
- probability + edge computation (fee-aware)
- risk gating
- structured CSV logging for replay/simulation

No live order placement is performed.

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
cp .env.example .env
polymarket-bot --seconds 120
```

This runs in mock mode by default and writes observations to:
- `data/edge_observations.csv`

## Generate Polymarket API creds

Only needed for future live execution. Observer mode does not require private creds.

1. Fill these in `.env`:
- `POLY_PRIVATE_KEY`
- `POLY_SIGNATURE_TYPE` (`0` EOA, `1` Magic/email proxy, `2` safe)
- `POLY_FUNDER_ADDRESS` (optional for signature type `1` or `2`; tool can auto-discover from public profile)

2. Generate/derive and save `POLY_API_*`:

```bash
polymarket-creds --write-env --verify
```

3. If you want a brand new key every run instead of derive:

```bash
polymarket-creds --create-new --write-env --verify
```

If you intentionally want full secrets printed to terminal (not recommended):

```bash
polymarket-creds --verify --show-secrets
```

Legacy path also works:

```bash
python /Users/Balmiki/Downloads/Optiveon/Projects/Polymarket/Poly_api_key/pol_api.py --write-env --verify
```

## Verify authenticated connectivity

After `POLY_API_*` is present in `.env`, run:

```bash
polymarket-check
```

This is read-only and checks:
- CLOB health (`get_ok`, server time)
- authenticated API access (`get_api_keys`, `get_orders`)
- live 15m market discovery + token orderbook fetch

## Live observer mode

```bash
polymarket-bot --live --seconds 120 --symbols BTCUSDT,ETHUSDT
# or force Binance:
polymarket-bot --live --cex-provider binance --seconds 120
```

Live mode uses:
- Coinbase ticker stream by default (`wss://ws-feed.exchange.coinbase.com`)
- Binance stream is also supported (`wss://stream.binance.com:9443/stream`)
- Polymarket market WS (`wss://ws-subscriptions-clob.polymarket.com/ws/market`)
- Polymarket `/crypto/15M` page payload for market discovery

## CSV output schema

Main fields:
- `timestamp`
- `market_slug`
- `symbol`
- `time_remaining_s`
- `pm_up_mid`, `pm_down_mid`
- `cex_return_since_open`, `cex_momentum_5s`, `cex_realized_vol_30s`
- `model_p_up`
- `edge_up`, `edge_down`, `selected_edge_bps`
- `suggested_side`
- `signal_latency_ms`
- `risk_allowed`, `risk_reason`

## Repository layout

- `polymarket_bot/cex_feed/` - CEX market data connectors + state tracker
- `polymarket_bot/polymarket_feed/` - Polymarket discovery + market WS
- `polymarket_bot/signal/` - probability and edge logic
- `polymarket_bot/risk/` - gating and controls
- `polymarket_bot/execution/` - dry-run order intent logger
- `polymarket_bot/engine/` - async event orchestration
- `tests/` - unit tests for signal and risk

## Notes

- The probability model here is intentionally simple and should be replaced with your calibrated model.
- Do not enable trading until your replay simulation includes conservative fill assumptions and measured fee/slippage drag.
