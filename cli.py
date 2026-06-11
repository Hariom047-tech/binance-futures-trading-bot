"""CLI entry point for the Binance Futures Testnet trading bot."""

import argparse
import os
import sys

from dotenv import load_dotenv

from bot.client import BinanceAPIError, BinanceFuturesClient, BinanceNetworkError
from bot.logging_config import get_logger
from bot.orders import build_order_request, format_response, place_order
from bot.validators import ValidationError

logger = get_logger("bot.cli")


def load_credentials():
    load_dotenv()
    api_key = os.getenv("BINANCE_API_KEY")
    api_secret = os.getenv("BINANCE_API_SECRET")
    if not api_key or not api_secret:
        print("ERROR: Set BINANCE_API_KEY and BINANCE_API_SECRET in .env", file=sys.stderr)
        sys.exit(2)
    return api_key, api_secret


def run_order(client, symbol, side, order_type, quantity, price=None, slices=None, interval=None):
    try:
        req = build_order_request(symbol, side, order_type, quantity, price, slices=slices, interval=interval)
    except ValidationError as exc:
        print(f"\nValidation failed: {exc}\n")
        logger.warning("Validation failed: %s", exc)
        return 1

    print("\n" + req.summary())

    try:
        response = place_order(client, req)
    except BinanceAPIError as exc:
        print(f"\nFAILURE: {exc}\n")
        return 1
    except BinanceNetworkError as exc:
        print(f"\nFAILURE: network error -> {exc}\n")
        return 1

    print("\n" + format_response(response))
    if response.get("twap"):
        print("\nSUCCESS: TWAP completed.\n" if not response.get("failed") else "\nPARTIAL: some slices failed.\n")
        return 0 if not response.get("failed") else 1
    print("\nSUCCESS: order placed.\n")
    return 0


def build_parser():
    parser = argparse.ArgumentParser(description="Binance Futures Testnet trading bot (USDT-M)")
    parser.add_argument("--symbol", help="Trading pair, e.g. BTCUSDT")
    parser.add_argument("--side", choices=["BUY", "SELL"])
    parser.add_argument("--type", dest="order_type", choices=["MARKET", "LIMIT", "TWAP"])
    parser.add_argument("--quantity", help="Order quantity")
    parser.add_argument("--price", help="Limit price (required for LIMIT)")
    parser.add_argument("--slices", type=int, help="TWAP slices (default 5)")
    parser.add_argument("--interval", type=float, help="TWAP interval in seconds (default 1)")
    parser.add_argument("-i", "--interactive", action="store_true", help="Interactive menu")
    parser.add_argument("--balance", action="store_true", help="Show account balance")
    return parser


def _prompt(label, choices=None, default=None):
    suffix = f" {choices}" if choices else ""
    hint = f" [{default}]" if default else ""
    while True:
        raw = input(f"  {label}{suffix}{hint}: ").strip()
        if not raw and default is not None:
            return default
        if not raw:
            print("    required")
            continue
        if choices and raw.upper() not in [c.upper() for c in choices]:
            print(f"    choose from {choices}")
            continue
        return raw


def interactive_menu(client):
    print("\n=== Binance Futures Testnet ===\n")
    try:
        symbol = _prompt("Symbol", default="BTCUSDT")
        side = _prompt("Side", choices=["BUY", "SELL"])
        order_type = _prompt("Type", choices=["MARKET", "LIMIT", "TWAP"])
        quantity = _prompt("Quantity")
        price = None
        slices = None
        interval = None
        if order_type.upper() == "LIMIT":
            price = _prompt("Limit price")
        if order_type.upper() == "TWAP":
            slices = _prompt("Slices", default="5")
            interval = _prompt("Interval (sec)", default="1")
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled.\n")
        return 0
    return run_order(client, symbol, side, order_type, quantity, price, slices, interval)


def main(argv=None):
    args = build_parser().parse_args(argv)
    api_key, api_secret = load_credentials()
    client = BinanceFuturesClient(api_key, api_secret)

    if args.balance:
        try:
            balances = client.get_account_balance()
        except (BinanceAPIError, BinanceNetworkError) as exc:
            print(f"FAILURE: {exc}")
            return 1
        print("\n----- Balance -----")
        for b in balances:
            if float(b.get("balance", 0)) != 0:
                print(f"  {b['asset']}: {b['balance']}")
        print("-------------------\n")
        return 0

    if args.interactive or not any([args.symbol, args.side, args.order_type, args.quantity]):
        return interactive_menu(client)

    return run_order(
        client, args.symbol, args.side, args.order_type, args.quantity,
        args.price, args.slices, args.interval,
    )


if __name__ == "__main__":
    sys.exit(main())
