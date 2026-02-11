from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator, Sequence
from datetime import datetime, timezone

import aiohttp

from polymarket_bot.cex_feed.base import BaseCexFeed
from polymarket_bot.models import CexTick


logger = logging.getLogger(__name__)


class CoinbaseTradeFeed(BaseCexFeed):
    def __init__(self, ws_url: str = "wss://ws-feed.exchange.coinbase.com") -> None:
        self._ws_url = ws_url

    async def stream_ticks(self, symbols: Sequence[str]) -> AsyncIterator[CexTick]:
        product_to_symbol = _build_product_map(symbols)
        if not product_to_symbol:
            raise ValueError("At least one symbol is required for Coinbase stream")

        subscribe_payload = {
            "type": "subscribe",
            "channels": [{"name": "ticker", "product_ids": list(product_to_symbol.keys())}],
        }

        while True:
            try:
                timeout = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=90)
                async with aiohttp.ClientSession(timeout=timeout) as session:
                    async with session.ws_connect(self._ws_url, heartbeat=20) as ws:
                        await ws.send_json(subscribe_payload)
                        logger.info(
                            "Connected to Coinbase WS (%d products)",
                            len(product_to_symbol),
                        )
                        async for msg in ws:
                            if msg.type == aiohttp.WSMsgType.TEXT:
                                payload = json.loads(msg.data)
                                if payload.get("type") != "ticker":
                                    continue
                                product_id = str(payload.get("product_id", ""))
                                symbol = product_to_symbol.get(product_id)
                                if symbol is None:
                                    continue
                                price_raw = payload.get("price")
                                if price_raw is None:
                                    continue
                                ts = _parse_ts(payload.get("time"))
                                yield CexTick(symbol=symbol, price=float(price_raw), ts=ts)
                            elif msg.type in (
                                aiohttp.WSMsgType.ERROR,
                                aiohttp.WSMsgType.CLOSED,
                                aiohttp.WSMsgType.CLOSE,
                            ):
                                break
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # pragma: no cover - network instability path
                logger.warning("Coinbase stream error, reconnecting in 1s: %s", exc)
                await asyncio.sleep(1)


def _build_product_map(symbols: Sequence[str]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for symbol in symbols:
        normalized = symbol.upper().strip()
        if normalized.endswith("USDT"):
            base = normalized[:-4]
        elif normalized.endswith("USD"):
            base = normalized[:-3]
        else:
            continue
        mapping[f"{base}-USD"] = normalized
    return mapping


def _parse_ts(raw: object) -> float:
    if raw is None:
        return time.time()
    text = str(raw)
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except Exception:
        return time.time()
