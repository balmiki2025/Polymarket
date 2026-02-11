from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator, Sequence

from polymarket_bot.models import MarketMapping, OrderBookTop


class BasePolymarketFeed(ABC):
    @abstractmethod
    async def discover_live_markets(
        self, symbols: Sequence[str] | None = None
    ) -> list[MarketMapping]:
        raise NotImplementedError

    @abstractmethod
    async def stream_books(
        self, markets: Sequence[MarketMapping]
    ) -> AsyncIterator[OrderBookTop]:
        raise NotImplementedError
