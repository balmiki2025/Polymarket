from __future__ import annotations

import argparse
import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen
from pathlib import Path

from dotenv import load_dotenv


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="polymarket-creds",
        description="Generate/derive Polymarket CLOB API credentials from wallet signer",
    )
    parser.add_argument(
        "--env-file",
        type=Path,
        default=Path(".env"),
        help="Path to .env file (default: .env)",
    )
    parser.add_argument(
        "--create-new",
        action="store_true",
        help="Create a brand new API key instead of create_or_derive",
    )
    parser.add_argument(
        "--write-env",
        action="store_true",
        help="Write generated POLY_API_* values back to the env file",
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Verify generated creds by calling authenticated get_api_keys",
    )
    parser.add_argument(
        "--show-secrets",
        action="store_true",
        help="Print full POLY_API_* values to stdout (disabled by default)",
    )
    return parser


def _require_py_clob_client():
    try:
        from py_clob_client.client import ClobClient
    except ImportError:
        print(
            "py-clob-client is not installed. Install with: pip install py-clob-client",
            file=sys.stderr,
        )
        raise SystemExit(2)
    return ClobClient


def _require_eth_account():
    try:
        from eth_account import Account
    except ImportError:
        print(
            "eth-account is required for funder auto-discovery. "
            "Install dependencies with: pip install -e '.[dev]'",
            file=sys.stderr,
        )
        raise SystemExit(2)
    return Account


def _read_env_var(*names: str) -> str | None:
    for name in names:
        value = os.getenv(name)
        if value:
            return value.strip()
    return None


def _mask(value: str, head: int = 6, tail: int = 4) -> str:
    if len(value) <= head + tail:
        return "*" * len(value)
    return f"{value[:head]}...{value[-tail:]}"


def upsert_env_vars(env_path: Path, values: dict[str, str]) -> None:
    lines: list[str] = []
    if env_path.exists():
        lines = env_path.read_text(encoding="utf-8").splitlines()

    remaining = dict(values)
    updated: list[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            updated.append(line)
            continue

        key = stripped.split("=", 1)[0].strip()
        if key in remaining:
            updated.append(f"{key}={remaining.pop(key)}")
        else:
            updated.append(line)

    if remaining:
        if updated and updated[-1].strip() != "":
            updated.append("")
        for key, value in remaining.items():
            updated.append(f"{key}={value}")

    env_path.write_text("\n".join(updated) + "\n", encoding="utf-8")


def _normalize_private_key(private_key: str) -> str:
    pk = private_key.strip()
    if pk.startswith("0x"):
        return pk
    return f"0x{pk}"


def _derive_signer_address(private_key: str) -> str:
    Account = _require_eth_account()
    return Account.from_key(_normalize_private_key(private_key)).address


def _lookup_proxy_wallet_for_signer(signer_address: str) -> str | None:
    params = urlencode({"address": signer_address})
    url = f"https://gamma-api.polymarket.com/public-profile?{params}"
    try:
        with urlopen(url, timeout=15) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except HTTPError as exc:
        if exc.code == 404:
            return None
        raise
    except URLError as exc:
        raise RuntimeError(f"Network error while fetching public profile: {exc}") from exc

    proxy_wallet = payload.get("proxyWallet")
    if proxy_wallet:
        return str(proxy_wallet)
    return None


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    load_dotenv(args.env_file)
    ClobClient = _require_py_clob_client()

    host = _read_env_var("POLY_CLOB_HOST") or "https://clob.polymarket.com"
    chain_id_raw = _read_env_var("POLY_CHAIN_ID") or "137"
    signature_type_raw = _read_env_var("POLY_SIGNATURE_TYPE") or "0"

    try:
        chain_id = int(chain_id_raw)
    except ValueError:
        print(f"Invalid POLY_CHAIN_ID: {chain_id_raw}", file=sys.stderr)
        return 2

    try:
        signature_type = int(signature_type_raw)
    except ValueError:
        print(f"Invalid POLY_SIGNATURE_TYPE: {signature_type_raw}", file=sys.stderr)
        return 2

    private_key = _read_env_var("POLY_PRIVATE_KEY", "PRIVATE_KEY")
    if not private_key:
        print(
            "Missing private key. Set POLY_PRIVATE_KEY in your .env. "
            "If you use Polymarket email login, export via https://reveal.magic.link/polymarket",
            file=sys.stderr,
        )
        return 2

    funder = _read_env_var("POLY_FUNDER_ADDRESS", "FUNDER_ADDRESS")
    if signature_type in (1, 2) and not funder:
        signer_address = _derive_signer_address(private_key)
        funder = _lookup_proxy_wallet_for_signer(signer_address)
        if not funder:
            print(
                "Could not auto-discover POLY_FUNDER_ADDRESS from public profile.\n"
                "Make sure you have logged into Polymarket with this account at least once,\n"
                "then set POLY_FUNDER_ADDRESS in .env and retry.",
                file=sys.stderr,
            )
            return 2
        print(
            f"Auto-discovered POLY_FUNDER_ADDRESS={funder} "
            f"(from signer {signer_address})."
        )

    client = ClobClient(
        host=host,
        chain_id=chain_id,
        key=private_key,
        signature_type=signature_type,
        funder=funder,
    )

    if args.create_new:
        creds = client.create_api_key()
    else:
        creds = client.create_or_derive_api_creds()

    values = {
        "POLY_API_KEY": creds.api_key,
        "POLY_API_SECRET": creds.api_secret,
        "POLY_API_PASSPHRASE": creds.api_passphrase,
    }
    if signature_type in (1, 2) and funder:
        values["POLY_FUNDER_ADDRESS"] = funder

    print("Generated Polymarket API credentials:")
    print(f"  POLY_API_KEY={_mask(creds.api_key)}")
    print(f"  POLY_API_SECRET={_mask(creds.api_secret)}")
    print(f"  POLY_API_PASSPHRASE={_mask(creds.api_passphrase)}")

    if args.verify:
        client.set_api_creds(creds)
        try:
            api_keys = client.get_api_keys()
            count = len(api_keys) if isinstance(api_keys, list) else 1
            print(f"Verified via get_api_keys (count={count}).")
        except Exception as exc:
            print(f"Credential verification failed: {exc}", file=sys.stderr)
            return 1

    if args.write_env:
        upsert_env_vars(args.env_file, values)
        print(f"Updated {args.env_file} with POLY_API_* values.")
    else:
        if args.show_secrets:
            print("\nAdd these to your .env:")
            for key, value in values.items():
                print(f"{key}={value}")
        else:
            print(
                "\nFull POLY_API_* values are hidden. "
                "Use --write-env to save them automatically, or --show-secrets to print."
            )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
