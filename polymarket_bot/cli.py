from __future__ import annotations

import argparse
import asyncio
import logging

from polymarket_bot.cex_feed.binance_ws import BinanceTradeFeed
from polymarket_bot.cex_feed.coinbase_ws import CoinbaseTradeFeed
from polymarket_bot.cex_feed.mock import MockCexFeed
from polymarket_bot.config import Settings, from_env
from polymarket_bot.engine.observer import ObserverEngine
from polymarket_bot.ops.logging import setup_logging
from polymarket_bot.polymarket_feed.mock import MockPolymarketFeed
from polymarket_bot.polymarket_feed.ws_market import PolymarketMarketWsFeed
from polymarket_bot.signal.edge import EdgeDetector
from polymarket_bot.signal.probability import UpProbabilityModel


logger = logging.getLogger(__name__)



def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="polymarket-bot",
        description="Polymarket 15m observer bot (no live execution)",
    )
    parser.add_argument("observe", nargs="?", default="observe")
    parser.add_argument("--seconds", type=int, default=None, help="Runtime duration in seconds")
    parser.add_argument(
        "--symbols",
        type=str,
        default=None,
        help="Comma-separated CEX symbols (example: BTCUSDT,ETHUSDT)",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Use live Binance + Polymarket market-data feeds",
    )
    parser.add_argument(
        "--cex-provider",
        type=str,
        choices=["coinbase", "binance"],
        default=None,
        help="Live CEX feed provider (default from BOT_CEX_PROVIDER)",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="CSV output path",
    )
    return parser



def _apply_cli_overrides(settings: Settings, args: argparse.Namespace) -> Settings:
    symbols = settings.cex_symbols
    if args.symbols:
        symbols = tuple(x.strip().upper() for x in args.symbols.split(",") if x.strip())

    return Settings(
        mode=settings.mode,
        use_mock_feeds=not args.live,
        runtime_seconds=args.seconds if args.seconds is not None else settings.runtime_seconds,
        cex_provider=args.cex_provider if args.cex_provider else settings.cex_provider,
        cex_symbols=symbols,
        cex_ws_url=settings.cex_ws_url,
        coinbase_ws_url=settings.coinbase_ws_url,
        cex_mock_tick_interval_s=settings.cex_mock_tick_interval_s,
        pm_markets_page_url=settings.pm_markets_page_url,
        pm_market_ws_url=settings.pm_market_ws_url,
        pm_mock_tick_interval_s=settings.pm_mock_tick_interval_s,
        observe_csv_path=args.output if args.output else settings.observe_csv_path,
        taker_fee_bps=settings.taker_fee_bps,
        slippage_bps=settings.slippage_bps,
        safety_buffer_bps=settings.safety_buffer_bps,
        min_edge_bps=settings.min_edge_bps,
        min_time_remaining_s=settings.min_time_remaining_s,
        max_signal_latency_ms=settings.max_signal_latency_ms,
        max_simultaneous_markets=settings.max_simultaneous_markets,
        log_level=settings.log_level,
    )


async def _run(settings: Settings) -> None:
    model = UpProbabilityModel()
    edge_detector = EdgeDetector(
        model=model,
        taker_fee_bps=settings.taker_fee_bps,
        slippage_bps=settings.slippage_bps,
        safety_buffer_bps=settings.safety_buffer_bps,
        min_edge_bps=settings.min_edge_bps,
    )

    if settings.use_mock_feeds:
        cex_feed = MockCexFeed(settings.cex_mock_tick_interval_s)
        pm_feed = MockPolymarketFeed(settings.pm_mock_tick_interval_s)
        logger.info("Using mock feeds")
    else:
        if settings.cex_provider == "binance":
            cex_feed = BinanceTradeFeed(settings.cex_ws_url)
        else:
            cex_feed = CoinbaseTradeFeed(settings.coinbase_ws_url)
        pm_feed = PolymarketMarketWsFeed(settings.pm_markets_page_url, settings.pm_market_ws_url)
        logger.info("Using live feeds cex_provider=%s", settings.cex_provider)

    engine = ObserverEngine(settings, cex_feed, pm_feed, edge_detector)
    await engine.run(settings.runtime_seconds)



def main() -> None:
    parser = _build_parser()
    args = parser.parse_args()

    settings = _apply_cli_overrides(from_env(), args)
    setup_logging(settings.log_level)

    try:
        asyncio.run(_run(settings))
    except KeyboardInterrupt:
        logger.info("Interrupted by user")


if __name__ == "__main__":
    main()
