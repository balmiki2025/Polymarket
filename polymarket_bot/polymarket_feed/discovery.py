from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone

import aiohttp

from polymarket_bot.models import MarketMapping


logger = logging.getLogger(__name__)

_NEXT_DATA_REGEX = re.compile(
    r'<script id="__NEXT_DATA__" type="application/json" crossorigin="anonymous">(.*?)</script>',
    re.S,
)


class FifteenMinuteDiscovery:
    SYMBOL_MAP = {
        "BTC": "BTCUSDT",
        "ETH": "ETHUSDT",
        "SOL": "SOLUSDT",
        "XRP": "XRPUSDT",
    }

    def __init__(self, page_url: str) -> None:
        self._page_url = page_url

    async def fetch(self, symbols: tuple[str, ...] | None = None) -> list[MarketMapping]:
        timeout = aiohttp.ClientTimeout(total=20)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(self._page_url) as resp:
                resp.raise_for_status()
                html = await resp.text()

        match = _NEXT_DATA_REGEX.search(html)
        if not match:
            raise RuntimeError("Could not extract __NEXT_DATA__ from Polymarket page")

        payload = json.loads(match.group(1))
        events = self._extract_events(payload)

        wanted_symbols = set(symbols) if symbols else None
        markets: list[MarketMapping] = []

        for event in events:
            slug = str(event.get("slug", "")).lower()
            if "-updown-15m-" not in slug:
                continue

            symbol_prefix = slug.split("-", 1)[0].upper()
            symbol = self.SYMBOL_MAP.get(symbol_prefix)
            if symbol is None:
                continue
            if wanted_symbols and symbol not in wanted_symbols:
                continue

            raw_markets = event.get("markets") or []
            if not raw_markets:
                continue
            market = raw_markets[0]

            if not bool(market.get("active", False)):
                continue
            if bool(market.get("closed", True)):
                continue
            if not bool(market.get("acceptingOrders", False)):
                continue

            token_ids = _decode_json_list(market.get("clobTokenIds"))
            outcomes = _decode_json_list(market.get("outcomes"))
            if len(token_ids) < 2 or len(outcomes) < 2:
                continue

            token_up, token_down = self._map_tokens(token_ids, outcomes)
            start_ts = _to_ts(market.get("startDate") or event.get("startTime") or event.get("startDate"))
            end_ts = _to_ts(market.get("endDate") or event.get("endDate"))

            if start_ts is None or end_ts is None:
                continue

            market_id = str(market.get("conditionId") or market.get("condition_id") or market.get("id"))
            if not market_id:
                continue

            markets.append(
                MarketMapping(
                    market_id=market_id,
                    slug=slug,
                    symbol=symbol,
                    token_up=token_up,
                    token_down=token_down,
                    start_ts=start_ts,
                    end_ts=end_ts,
                    resolution_source=str(
                        market.get("resolutionSource")
                        or market.get("resolution_source")
                        or event.get("resolutionSource")
                        or "unknown"
                    ),
                )
            )

        logger.info("Discovered %d live 15m markets", len(markets))
        return markets

    def _extract_events(self, payload: dict) -> list[dict]:
        queries = (
            payload.get("props", {})
            .get("pageProps", {})
            .get("dehydratedState", {})
            .get("queries", [])
        )

        events: list[dict] = []
        for query in queries:
            data = query.get("state", {}).get("data")
            events.extend(self._find_events(data))
        return events

    def _find_events(self, node: object) -> list[dict]:
        found: list[dict] = []
        if isinstance(node, dict):
            if isinstance(node.get("events"), list):
                for event in node["events"]:
                    if isinstance(event, dict):
                        found.append(event)
            for value in node.values():
                found.extend(self._find_events(value))
        elif isinstance(node, list):
            for value in node:
                found.extend(self._find_events(value))
        return found

    @staticmethod
    def _map_tokens(token_ids: list[str], outcomes: list[str]) -> tuple[str, str]:
        outcome_pairs = list(zip(outcomes, token_ids))
        up_token = None
        down_token = None
        for outcome, token_id in outcome_pairs:
            normalized = str(outcome).strip().lower()
            if normalized == "up":
                up_token = str(token_id)
            elif normalized == "down":
                down_token = str(token_id)

        if up_token and down_token:
            return up_token, down_token
        return str(token_ids[0]), str(token_ids[1])


def _decode_json_list(raw: object) -> list[str]:
    if isinstance(raw, list):
        return [str(v) for v in raw]
    if isinstance(raw, str):
        try:
            decoded = json.loads(raw)
            if isinstance(decoded, list):
                return [str(v) for v in decoded]
        except json.JSONDecodeError:
            return []
    return []


def _to_ts(raw: object) -> float | None:
    if raw is None:
        return None
    if isinstance(raw, (float, int)):
        return float(raw)
    text = str(raw).strip()
    if not text:
        return None

    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()
