from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator, Sequence

import aiohttp

from polymarket_bot.cex_feed.base import BaseCexFeed
from polymarket_bot.models import CexTick


logger = logging.getLogger(__name__)


class BinanceTradeFeed(BaseCexFeed):
    def __init__(self, ws_url: str) -> None:
        self._ws_url = ws_url.rstrip("/")

    async def stream_ticks(self, symbols: Sequence[str]) -> AsyncIterator[CexTick]:
        if not symbols:
            raise ValueError("At least one symbol is required for Binance stream")

        streams = "/".join(f"{symbol.lower()}@trade" for symbol in symbols)
        url = f"{self._ws_url}?streams={streams}"

        while True:
            try:
                timeout = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=60)
                async with aiohttp.ClientSession(timeout=timeout) as session:
                    async with session.ws_connect(url, heartbeat=20) as ws:
                        logger.info("Connected to Binance WS: %s", url)
                        async for msg in ws:
                            if msg.type == aiohttp.WSMsgType.TEXT:
                                payload = json.loads(msg.data)
                                data = payload.get("data", payload)
                                price_raw = data.get("p")
                                symbol = data.get("s")
                                if price_raw is None or symbol is None:
                                    continue
                                ts_ms = data.get("E") or data.get("T") or int(time.time() * 1000)
                                yield CexTick(
                                    symbol=str(symbol).upper(),
                                    price=float(price_raw),
                                    ts=float(ts_ms) / 1000.0,
                                )
                            elif msg.type in (
                                aiohttp.WSMsgType.ERROR,
                                aiohttp.WSMsgType.CLOSED,
                                aiohttp.WSMsgType.CLOSE,
                            ):
                                break
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # pragma: no cover - network instability path
                logger.warning("Binance stream error, reconnecting in 1s: %s", exc)
                await asyncio.sleep(1)
