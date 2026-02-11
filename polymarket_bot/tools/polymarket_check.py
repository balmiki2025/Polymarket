from __future__ import annotations

import argparse
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

from polymarket_bot.polymarket_feed.discovery import FifteenMinuteDiscovery


@dataclass(frozen=True)
class CheckResult:
    name: str
    ok: bool
    detail: str
    latency_ms: float


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="polymarket-check",
        description="Authenticated Polymarket CLOB connectivity check (read-only)",
    )
    parser.add_argument(
        "--env-file",
        type=Path,
        default=Path(".env"),
        help="Path to .env file (default: .env)",
    )
    parser.add_argument(
        "--skip-market-check",
        action="store_true",
        help="Skip market discovery/orderbook checks",
    )
    return parser


def _require_py_clob_client():
    try:
        from py_clob_client.client import ClobClient
        from py_clob_client.clob_types import ApiCreds
    except ImportError:
        print(
            "py-clob-client is not installed. Install with: pip install -e '.[dev]'",
            file=sys.stderr,
        )
        raise SystemExit(2)
    return ClobClient, ApiCreds


def _read_env(*names: str) -> str | None:
    for name in names:
        val = os.getenv(name)
        if val is not None and val.strip() != "":
            return val.strip()
    return None


def _normalize_private_key(private_key: str) -> str:
    pk = private_key.strip()
    return pk if pk.startswith("0x") else f"0x{pk}"


def _timed_check(name: str, fn):
    start = time.perf_counter()
    try:
        detail = fn()
        latency = (time.perf_counter() - start) * 1000.0
        return CheckResult(name=name, ok=True, detail=str(detail), latency_ms=latency)
    except Exception as exc:  # pragma: no cover
        latency = (time.perf_counter() - start) * 1000.0
        return CheckResult(name=name, ok=False, detail=str(exc), latency_ms=latency)


def _shorten(text: str, max_len: int = 140) -> str:
    if len(text) <= max_len:
        return text
    return text[: max_len - 3] + "..."


def _require_var(name: str) -> str:
    value = _read_env(name)
    if value is None:
        raise ValueError(f"Missing required env var: {name}")
    return value


def _require_any(names: tuple[str, ...]) -> str:
    value = _read_env(*names)
    if value is None:
        raise ValueError(f"Missing required env var (any of): {', '.join(names)}")
    return value


def _format_result(r: CheckResult) -> str:
    status = "PASS" if r.ok else "FAIL"
    return f"[{status}] {r.name:<26} {r.latency_ms:8.2f} ms  {_shorten(r.detail)}"


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    load_dotenv(args.env_file)

    ClobClient, ApiCreds = _require_py_clob_client()

    try:
        host = _read_env("POLY_CLOB_HOST") or "https://clob.polymarket.com"
        chain_id = int(_read_env("POLY_CHAIN_ID") or "137")
        private_key = _normalize_private_key(_require_any(("POLY_PRIVATE_KEY", "PRIVATE_KEY")))
        signature_type = int(_read_env("POLY_SIGNATURE_TYPE") or "0")
        funder = _read_env("POLY_FUNDER_ADDRESS", "FUNDER_ADDRESS")

        api_key = _require_any(("POLY_API_KEY",))
        api_secret = _require_any(("POLY_API_SECRET",))
        api_passphrase = _require_any(("POLY_API_PASSPHRASE",))
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    creds = ApiCreds(
        api_key=api_key,
        api_secret=api_secret,
        api_passphrase=api_passphrase,
    )

    client = ClobClient(
        host=host,
        chain_id=chain_id,
        key=private_key,
        signature_type=signature_type,
        funder=funder,
        creds=creds,
    )

    results: list[CheckResult] = []
    results.append(_timed_check("clob.get_ok", lambda: client.get_ok()))
    results.append(_timed_check("clob.get_server_time", lambda: client.get_server_time()))

    def _check_api_keys():
        keys = client.get_api_keys()
        count = len(keys) if isinstance(keys, list) else 1
        return f"authenticated keys visible: {count}"

    results.append(_timed_check("auth.get_api_keys", _check_api_keys))

    def _check_orders():
        orders = client.get_orders()
        data = orders.get("data") if isinstance(orders, dict) else orders
        if isinstance(data, list):
            return f"open orders fetched: {len(data)}"
        if isinstance(orders, list):
            return f"open orders fetched: {len(orders)}"
        return "open orders fetched"

    results.append(_timed_check("auth.get_orders", _check_orders))

    if not args.skip_market_check:
        discovery = FifteenMinuteDiscovery(_read_env("BOT_PM_MARKETS_PAGE_URL") or "https://polymarket.com/crypto/15M")

        def _market_check():
            import asyncio

            async def _discover():
                markets = await discovery.fetch(symbols=("BTCUSDT",))
                return markets

            markets = asyncio.run(_discover())
            if not markets:
                raise RuntimeError("no live 15m BTC market discovered")
            market = markets[0]
            book = client.get_order_book(market.token_up)
            bid = getattr(book.bids[0], "price", None) if getattr(book, "bids", None) else None
            ask = getattr(book.asks[0], "price", None) if getattr(book, "asks", None) else None
            return f"market={market.slug} token_up_bid={bid} token_up_ask={ask}"

        results.append(_timed_check("market.discovery+book", _market_check))

    print("Polymarket connectivity check results")
    print("-" * 78)
    for r in results:
        print(_format_result(r))

    ok = all(r.ok for r in results)
    print("-" * 78)
    if ok:
        print("All checks passed.")
        return 0

    failed = [r.name for r in results if not r.ok]
    print("Failed checks: " + ", ".join(failed), file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
