from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator, Sequence

from polymarket_bot.models import CexTick


class BaseCexFeed(ABC):
    @abstractmethod
    async def stream_ticks(self, symbols: Sequence[str]) -> AsyncIterator[CexTick]:
        raise NotImplementedError
