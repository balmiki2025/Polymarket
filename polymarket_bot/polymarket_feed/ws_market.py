from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass

import aiohttp

from polymarket_bot.models import MarketMapping, OrderBookTop
from polymarket_bot.polymarket_feed.base import BasePolymarketFeed
from polymarket_bot.polymarket_feed.discovery import FifteenMinuteDiscovery


logger = logging.getLogger(__name__)


@dataclass
class _SideTop:
    bid: float | None = None
    ask: float | None = None


@dataclass
class _MarketTopState:
    up: _SideTop
    down: _SideTop
    ts: float


class PolymarketMarketWsFeed(BasePolymarketFeed):
    def __init__(self, page_url: str, market_ws_url: str) -> None:
        self._discovery = FifteenMinuteDiscovery(page_url)
        self._market_ws_url = market_ws_url

    async def discover_live_markets(
        self, symbols: Sequence[str] | None = None
    ) -> list[MarketMapping]:
        return await self._discovery.fetch(tuple(symbols) if symbols else None)

    async def stream_books(
        self, markets: Sequence[MarketMapping]
    ) -> AsyncIterator[OrderBookTop]:
        if not markets:
            raise ValueError("At least one market is required to stream books")

        token_to_market: dict[str, tuple[MarketMapping, str]] = {}
        for market in markets:
            token_to_market[market.token_up] = (market, "up")
            token_to_market[market.token_down] = (market, "down")

        state: dict[str, _MarketTopState] = {
            m.market_id: _MarketTopState(up=_SideTop(), down=_SideTop(), ts=time.time()) for m in markets
        }
        last_emitted: dict[str, tuple[float, float, float, float]] = {}

        while True:
            ping_task: asyncio.Task | None = None
            try:
                timeout = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=90)
                async with aiohttp.ClientSession(timeout=timeout) as session:
                    async with session.ws_connect(self._market_ws_url, heartbeat=20) as ws:
                        subscribe_payload = {
                            "assets_ids": list(token_to_market.keys()),
                            "type": "market",
                        }
                        await ws.send_json(subscribe_payload)
                        logger.info(
                            "Connected Polymarket market WS and subscribed to %d assets",
                            len(token_to_market),
                        )

                        ping_task = asyncio.create_task(self._ping_loop(ws))

                        async for msg in ws:
                            if msg.type == aiohttp.WSMsgType.TEXT:
                                for event in _iter_events(msg.data):
                                    for token_id, bid, ask, event_ts in _extract_tops(event):
                                        market_meta = token_to_market.get(token_id)
                                        if market_meta is None:
                                            continue

                                        market, side = market_meta
                                        st = state[market.market_id]
                                        st.ts = event_ts
                                        if side == "up":
                                            st.up.bid = bid
                                            st.up.ask = ask
                                        else:
                                            st.down.bid = bid
                                            st.down.ask = ask

                                        if (
                                            st.up.bid is None
                                            or st.up.ask is None
                                            or st.down.bid is None
                                            or st.down.ask is None
                                        ):
                                            continue

                                        quote_tuple = (st.up.bid, st.up.ask, st.down.bid, st.down.ask)
                                        if last_emitted.get(market.market_id) == quote_tuple:
                                            continue
                                        last_emitted[market.market_id] = quote_tuple

                                        yield OrderBookTop(
                                            market_id=market.market_id,
                                            slug=market.slug,
                                            token_up=market.token_up,
                                            token_down=market.token_down,
                                            up_bid=st.up.bid,
                                            up_ask=st.up.ask,
                                            down_bid=st.down.bid,
                                            down_ask=st.down.ask,
                                            ts=st.ts,
                                        )
                            elif msg.type in (
                                aiohttp.WSMsgType.CLOSE,
                                aiohttp.WSMsgType.CLOSED,
                                aiohttp.WSMsgType.ERROR,
                            ):
                                break
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # pragma: no cover - network instability path
                logger.warning("Polymarket WS error, reconnecting in 1s: %s", exc)
                await asyncio.sleep(1)
            finally:
                if ping_task:
                    ping_task.cancel()
                    await asyncio.gather(ping_task, return_exceptions=True)

    async def _ping_loop(self, ws: aiohttp.ClientWebSocketResponse) -> None:
        while True:
            await asyncio.sleep(10)
            await ws.send_str("PING")


def _iter_events(raw: str) -> list[dict]:
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return []

    if isinstance(payload, list):
        return [msg for msg in payload if isinstance(msg, dict)]
    if isinstance(payload, dict):
        return [payload]
    return []


def _extract_tops(event: dict) -> list[tuple[str, float, float, float]]:
    event_type = str(event.get("event_type", "")).lower()

    if event_type == "book":
        token_id = str(event.get("asset_id", ""))
        bids = event.get("bids") or event.get("buys") or []
        asks = event.get("asks") or event.get("sells") or []
        best_bid = _best_bid(bids)
        best_ask = _best_ask(asks)
        if token_id and best_bid is not None and best_ask is not None:
            ts = _to_ts(event.get("timestamp"))
            return [(token_id, best_bid, best_ask, ts)]
        return []

    if event_type == "best_bid_ask":
        token_id = str(event.get("asset_id", ""))
        best_bid = _safe_float(event.get("best_bid"))
        best_ask = _safe_float(event.get("best_ask"))
        if token_id and best_bid is not None and best_ask is not None:
            ts = _to_ts(event.get("timestamp"))
            return [(token_id, best_bid, best_ask, ts)]
        return []

    if event_type == "price_change":
        updates = event.get("price_changes")
        if not isinstance(updates, list):
            return []
        tops: list[tuple[str, float, float, float]] = []
        for update in updates:
            token_id = str(update.get("asset_id", ""))
            best_bid = _safe_float(update.get("best_bid"))
            best_ask = _safe_float(update.get("best_ask"))
            if token_id and best_bid is not None and best_ask is not None:
                ts = _to_ts(event.get("timestamp"))
                tops.append((token_id, best_bid, best_ask, ts))
        return tops
    return []


def _best_bid(levels: list[dict]) -> float | None:
    prices = [_safe_float(level.get("price")) for level in levels if isinstance(level, dict)]
    valid = [p for p in prices if p is not None]
    return max(valid) if valid else None


def _best_ask(levels: list[dict]) -> float | None:
    prices = [_safe_float(level.get("price")) for level in levels if isinstance(level, dict)]
    valid = [p for p in prices if p is not None]
    return min(valid) if valid else None


def _safe_float(value: object) -> float | None:
    try:
        if value is None:
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _to_ts(raw: object) -> float:
    value = _safe_float(raw)
    if value is None:
        return time.time()
    if value > 10_000_000_000:
        return value / 1000.0
    return value
