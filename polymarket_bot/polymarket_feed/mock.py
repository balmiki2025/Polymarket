from __future__ import annotations

import asyncio
import random
import time
from collections.abc import AsyncIterator, Sequence

from polymarket_bot.models import MarketMapping, OrderBookTop
from polymarket_bot.polymarket_feed.base import BasePolymarketFeed


class MockPolymarketFeed(BasePolymarketFeed):
    def __init__(self, tick_interval_s: float = 0.35, seed: int = 11) -> None:
        self._tick_interval_s = tick_interval_s
        self._rng = random.Random(seed)

    async def discover_live_markets(
        self, symbols: Sequence[str] | None = None
    ) -> list[MarketMapping]:
        now = time.time()
        base_end = float(int(now // 900) * 900 + 900)
        all_symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT"]
        chosen = list(symbols) if symbols else all_symbols
        markets: list[MarketMapping] = []

        for symbol in chosen:
            slug = f"{symbol[:-4].lower()}-updown-15m-{int(base_end)}"
            markets.append(
                MarketMapping(
                    market_id=f"mock-{slug}",
                    slug=slug,
                    symbol=symbol,
                    token_up=f"{slug}-up-token",
                    token_down=f"{slug}-down-token",
                    start_ts=base_end - 900,
                    end_ts=base_end,
                    resolution_source="mock-source",
                )
            )
        return markets

    async def stream_books(
        self, markets: Sequence[MarketMapping]
    ) -> AsyncIterator[OrderBookTop]:
        fair_probs = {m.market_id: 0.5 for m in markets}

        while True:
            now = time.time()
            for market in markets:
                fair = fair_probs[market.market_id]
                fair += self._rng.gauss(0.0, 0.005)
                fair = min(0.99, max(0.01, fair))
                fair_probs[market.market_id] = fair

                spread = max(0.002, abs(self._rng.gauss(0.0, 0.004)))
                up_mid = min(0.99, max(0.01, fair + self._rng.gauss(0.0, 0.015)))
                down_mid = min(0.99, max(0.01, (1.0 - fair) + self._rng.gauss(0.0, 0.015)))

                up_bid = max(0.001, up_mid - spread / 2.0)
                up_ask = min(0.999, up_mid + spread / 2.0)
                down_bid = max(0.001, down_mid - spread / 2.0)
                down_ask = min(0.999, down_mid + spread / 2.0)

                yield OrderBookTop(
                    market_id=market.market_id,
                    slug=market.slug,
                    token_up=market.token_up,
                    token_down=market.token_down,
                    up_bid=up_bid,
                    up_ask=up_ask,
                    down_bid=down_bid,
                    down_ask=down_ask,
                    ts=now,
                )
            await asyncio.sleep(self._tick_interval_s)
