from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    mode: str = "observe"
    use_mock_feeds: bool = True
    runtime_seconds: int = 180

    cex_provider: str = "coinbase"
    cex_symbols: tuple[str, ...] = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT")
    cex_ws_url: str = "wss://stream.binance.com:9443/stream"
    coinbase_ws_url: str = "wss://ws-feed.exchange.coinbase.com"
    cex_mock_tick_interval_s: float = 0.2

    pm_markets_page_url: str = "https://polymarket.com/crypto/15M"
    pm_market_ws_url: str = "wss://ws-subscriptions-clob.polymarket.com/ws/market"
    pm_mock_tick_interval_s: float = 0.35

    observe_csv_path: str = "data/edge_observations.csv"

    taker_fee_bps: float = 12.0
    slippage_bps: float = 4.0
    safety_buffer_bps: float = 3.0
    min_edge_bps: float = 8.0

    min_time_remaining_s: float = 20.0
    max_signal_latency_ms: float = 900.0
    max_simultaneous_markets: int = 2

    log_level: str = "INFO"



def _get_bool(key: str, default: bool) -> bool:
    raw = os.getenv(key)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}



def _get_int(key: str, default: int) -> int:
    raw = os.getenv(key)
    if raw is None:
        return default
    return int(raw)



def _get_float(key: str, default: float) -> float:
    raw = os.getenv(key)
    if raw is None:
        return default
    return float(raw)



def _get_str_tuple(key: str, default: tuple[str, ...]) -> tuple[str, ...]:
    raw = os.getenv(key)
    if raw is None:
        return default
    values = tuple(part.strip().upper() for part in raw.split(",") if part.strip())
    return values or default



def from_env() -> Settings:
    load_dotenv()
    return Settings(
        mode=os.getenv("BOT_MODE", "observe"),
        use_mock_feeds=_get_bool("BOT_USE_MOCK_FEEDS", True),
        runtime_seconds=_get_int("BOT_RUNTIME_SECONDS", 180),
        cex_provider=os.getenv("BOT_CEX_PROVIDER", "coinbase").strip().lower(),
        cex_symbols=_get_str_tuple(
            "BOT_CEX_SYMBOLS", ("BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT")
        ),
        cex_ws_url=os.getenv("BOT_CEX_WS_URL", "wss://stream.binance.com:9443/stream"),
        coinbase_ws_url=os.getenv(
            "BOT_COINBASE_WS_URL", "wss://ws-feed.exchange.coinbase.com"
        ),
        cex_mock_tick_interval_s=_get_float("BOT_CEX_MOCK_TICK_INTERVAL_S", 0.2),
        pm_markets_page_url=os.getenv(
            "BOT_PM_MARKETS_PAGE_URL", "https://polymarket.com/crypto/15M"
        ),
        pm_market_ws_url=os.getenv(
            "BOT_PM_MARKET_WS_URL", "wss://ws-subscriptions-clob.polymarket.com/ws/market"
        ),
        pm_mock_tick_interval_s=_get_float("BOT_PM_MOCK_TICK_INTERVAL_S", 0.35),
        observe_csv_path=os.getenv("BOT_OBSERVE_CSV_PATH", "data/edge_observations.csv"),
        taker_fee_bps=_get_float("BOT_TAKER_FEE_BPS", 12.0),
        slippage_bps=_get_float("BOT_SLIPPAGE_BPS", 4.0),
        safety_buffer_bps=_get_float("BOT_SAFETY_BUFFER_BPS", 3.0),
        min_edge_bps=_get_float("BOT_MIN_EDGE_BPS", 8.0),
        min_time_remaining_s=_get_float("BOT_MIN_TIME_REMAINING_S", 20.0),
        max_signal_latency_ms=_get_float("BOT_MAX_SIGNAL_LATENCY_MS", 900.0),
        max_simultaneous_markets=_get_int("BOT_MAX_SIMULTANEOUS_MARKETS", 2),
        log_level=os.getenv("BOT_LOG_LEVEL", "INFO").upper(),
    )
