from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Sequence

from polymarket_bot.cex_feed.base import BaseCexFeed
from polymarket_bot.cex_feed.state import CexStateTracker
from polymarket_bot.config import Settings
from polymarket_bot.execution.order_manager import DryRunOrderManager
from polymarket_bot.models import CexTick, MarketMapping, OrderBookTop, SignalSnapshot
from polymarket_bot.ops.csv_sink import CsvSink
from polymarket_bot.polymarket_feed.base import BasePolymarketFeed
from polymarket_bot.risk.manager import RiskConfig, RiskManager
from polymarket_bot.signal.edge import EdgeDetector


logger = logging.getLogger(__name__)


class ObserverEngine:
    def __init__(
        self,
        settings: Settings,
        cex_feed: BaseCexFeed,
        polymarket_feed: BasePolymarketFeed,
        edge_detector: EdgeDetector,
    ) -> None:
        self._settings = settings
        self._cex_feed = cex_feed
        self._polymarket_feed = polymarket_feed
        self._edge_detector = edge_detector
        self._risk = RiskManager(
            RiskConfig(
                min_time_remaining_s=settings.min_time_remaining_s,
                max_signal_latency_ms=settings.max_signal_latency_ms,
                max_simultaneous_markets=settings.max_simultaneous_markets,
            )
        )
        self._order_manager = DryRunOrderManager()

    async def run(self, runtime_seconds: int | None = None) -> None:
        markets = await self._polymarket_feed.discover_live_markets(self._settings.cex_symbols)
        if not markets:
            raise RuntimeError("No live 15m markets discovered for configured symbols")

        market_by_id = {m.market_id: m for m in markets}
        logger.info("Tracking markets: %s", ", ".join(m.slug for m in markets))

        queue: asyncio.Queue[tuple[str, object]] = asyncio.Queue(maxsize=20_000)
        cex_tracker = CexStateTracker()
        cex_state: dict[str, object] = {}

        sink = CsvSink(self._settings.observe_csv_path)
        started = time.time()
        runtime = runtime_seconds or self._settings.runtime_seconds

        stats_total = 0
        stats_actionable = 0
        last_stats_ts = started

        producer_tasks = [
            asyncio.create_task(self._pump_cex(queue), name="cex-pump"),
            asyncio.create_task(self._pump_polymarket(queue, markets), name="pm-pump"),
        ]

        try:
            while time.time() - started < runtime:
                try:
                    kind, payload = await asyncio.wait_for(queue.get(), timeout=1.0)
                except asyncio.TimeoutError:
                    continue

                if kind == "cex":
                    tick = payload
                    if not isinstance(tick, CexTick):
                        continue
                    cex_state[tick.symbol] = cex_tracker.update(tick)
                    continue

                if kind == "book":
                    book = payload
                    if not isinstance(book, OrderBookTop):
                        continue
                    market = market_by_id.get(book.market_id)
                    if market is None:
                        continue

                    candle = cex_state.get(market.symbol)
                    if candle is None:
                        continue

                    snapshot = self._edge_detector.evaluate(market, candle, book, now_ts=time.time())
                    allowed, reason = self._risk.assess(snapshot)
                    snapshot.risk_allowed = allowed
                    snapshot.risk_reason = reason

                    sink.write(snapshot)
                    stats_total += 1
                    if allowed:
                        stats_actionable += 1
                        self._order_manager.submit(snapshot)

                    now = time.time()
                    if now - last_stats_ts >= 5:
                        logger.info(
                            "rows=%d actionable=%d queue=%d",
                            stats_total,
                            stats_actionable,
                            queue.qsize(),
                        )
                        last_stats_ts = now
        finally:
            for task in producer_tasks:
                task.cancel()
            await asyncio.gather(*producer_tasks, return_exceptions=True)
            sink.close()
            logger.info(
                "Observer finished. rows=%d actionable=%d output=%s",
                stats_total,
                stats_actionable,
                self._settings.observe_csv_path,
            )

    async def _pump_cex(self, queue: asyncio.Queue[tuple[str, object]]) -> None:
        async for tick in self._cex_feed.stream_ticks(self._settings.cex_symbols):
            await self._safe_put(queue, ("cex", tick))

    async def _pump_polymarket(
        self,
        queue: asyncio.Queue[tuple[str, object]],
        markets: Sequence[MarketMapping],
    ) -> None:
        async for book in self._polymarket_feed.stream_books(markets):
            await self._safe_put(queue, ("book", book))

    async def _safe_put(
        self,
        queue: asyncio.Queue[tuple[str, object]],
        item: tuple[str, object],
    ) -> None:
        try:
            queue.put_nowait(item)
        except asyncio.QueueFull:
            # Drop oldest to avoid stale backlog amplification under burst.
            _ = queue.get_nowait()
            queue.put_nowait(item)
