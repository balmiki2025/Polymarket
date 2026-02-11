from __future__ import annotations

import asyncio
import random
import time
from collections.abc import AsyncIterator, Sequence

from polymarket_bot.cex_feed.base import BaseCexFeed
from polymarket_bot.models import CexTick


class MockCexFeed(BaseCexFeed):
    DEFAULT_PRICES = {
        "BTCUSDT": 98000.0,
        "ETHUSDT": 3400.0,
        "SOLUSDT": 185.0,
        "XRPUSDT": 2.3,
    }

    def __init__(self, tick_interval_s: float = 0.2, seed: int = 7) -> None:
        self._tick_interval_s = tick_interval_s
        self._rng = random.Random(seed)

    async def stream_ticks(self, symbols: Sequence[str]) -> AsyncIterator[CexTick]:
        prices: dict[str, float] = {}
        for symbol in symbols:
            prices[symbol] = self.DEFAULT_PRICES.get(symbol, 100.0)

        while True:
            now = time.time()
            for symbol in symbols:
                shock = self._rng.gauss(0.0, 0.0008)
                prices[symbol] = max(0.0001, prices[symbol] * (1.0 + shock))
                yield CexTick(symbol=symbol, price=prices[symbol], ts=now)
            await asyncio.sleep(self._tick_interval_s)
