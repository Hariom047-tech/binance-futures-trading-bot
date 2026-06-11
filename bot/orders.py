"""Order building and placement."""

import time
from dataclasses import dataclass
from decimal import Decimal

from .client import BinanceAPIError, BinanceFuturesClient, BinanceNetworkError
from .logging_config import get_logger
from .validators import (
    validate_interval,
    validate_order_type,
    validate_price,
    validate_quantity,
    validate_side,
    validate_slices,
    validate_symbol,
)

logger = get_logger("bot.orders")


@dataclass
class OrderRequest:
    symbol: str
    side: str
    order_type: str
    quantity: Decimal
    price: Decimal = None
    slices: int = None
    interval: float = None

    def summary(self) -> str:
        lines = [
            "----- Order Request Summary -----",
            f"  Symbol     : {self.symbol}",
            f"  Side       : {self.side}",
            f"  Type       : {self.order_type}",
            f"  Quantity   : {self.quantity}",
        ]
        if self.price is not None:
            lines.append(f"  Price      : {self.price}")
        if self.order_type == "TWAP":
            lines.append(f"  Slices     : {self.slices}")
            lines.append(f"  Interval   : {self.interval}s")
        lines.append("---------------------------------")
        return "\n".join(lines)


def build_order_request(
    symbol, side, order_type, quantity, price=None, slices=None, interval=None
) -> OrderRequest:
    sym = validate_symbol(symbol)
    sd = validate_side(side)
    ot = validate_order_type(order_type)
    qty = validate_quantity(quantity)
    prc = validate_price(price, required=(ot == "LIMIT"))

    n_slices = None
    secs = None
    if ot == "TWAP":
        n_slices = validate_slices(slices if slices is not None else 5)
        secs = validate_interval(interval if interval is not None else 1.0)

    return OrderRequest(
        symbol=sym, side=sd, order_type=ot, quantity=qty, price=prc, slices=n_slices, interval=secs
    )


def _to_params(req: OrderRequest) -> dict:
    params = {
        "symbol": req.symbol,
        "side": req.side,
        "quantity": format(req.quantity.normalize(), "f"),
    }
    if req.order_type == "MARKET":
        params["type"] = "MARKET"
    elif req.order_type == "LIMIT":
        params["type"] = "LIMIT"
        params["timeInForce"] = "GTC"
        params["price"] = format(req.price.normalize(), "f")
    return params


def place_order(client: BinanceFuturesClient, req: OrderRequest, on_progress=None) -> dict:
    if req.order_type == "TWAP":
        return place_twap_order(client, req, on_progress=on_progress)

    params = _to_params(req)
    logger.info("Placing %s %s order for %s qty=%s", req.side, req.order_type, req.symbol, req.quantity)
    response = client.place_order(**params)
    logger.info("Order accepted: orderId=%s status=%s", response.get("orderId"), response.get("status"))
    return response


def _split_quantity(total: Decimal, slices: int):
    exponent = total.as_tuple().exponent
    quantum = Decimal(1).scaleb(exponent) if isinstance(exponent, int) else Decimal("0.00000001")
    per = (total / slices).quantize(quantum)
    parts = [per] * (slices - 1)
    parts.append(total - sum(parts))
    return parts


def place_twap_order(client: BinanceFuturesClient, req: OrderRequest, on_progress=None) -> dict:
    parts = _split_quantity(req.quantity, req.slices)
    logger.info("Starting TWAP: %s %s total=%s slices=%d", req.side, req.symbol, req.quantity, req.slices)

    children = []
    for idx, part in enumerate(parts, start=1):
        if part <= 0:
            continue
        if on_progress:
            on_progress(idx, req.slices, f"Slice {idx}/{req.slices}")
        try:
            resp = client.place_order(
                symbol=req.symbol,
                side=req.side,
                type="MARKET",
                quantity=format(part.normalize(), "f"),
            )
        except (BinanceAPIError, BinanceNetworkError) as exc:
            logger.error("TWAP slice %d failed: %s", idx, exc)
            children.append({"slice": idx, "error": str(exc)})
            continue

        children.append(resp)
        logger.info("TWAP slice %d/%d: orderId=%s", idx, req.slices, resp.get("orderId"))
        if on_progress:
            on_progress(idx, req.slices, resp)
        if idx < len(parts) and req.interval:
            time.sleep(req.interval)

    ok = [c for c in children if "error" not in c]
    return {
        "twap": True,
        "symbol": req.symbol,
        "side": req.side,
        "requestedQty": str(req.quantity),
        "slices": req.slices,
        "succeeded": len(ok),
        "failed": req.slices - len(ok),
        "children": children,
    }


def _is_zero(value) -> bool:
    if value is None:
        return True
    try:
        return float(value) == 0
    except (TypeError, ValueError):
        return False


def format_response(response: dict) -> str:
    if response.get("twap"):
        lines = [
            "----- TWAP Result -----",
            f"  Symbol    : {response.get('symbol')}",
            f"  Succeeded : {response.get('succeeded')}/{response.get('slices')}",
        ]
        for child in response.get("children", []):
            if "error" in child:
                lines.append(f"  - slice {child['slice']}: FAILED")
            else:
                lines.append(f"  - orderId {child.get('orderId')}: {child.get('status')}")
        lines.append("--------------------------")
        return "\n".join(lines)

    lines = [
        "----- Order Response -----",
        f"  Order ID    : {response.get('orderId')}",
        f"  Symbol      : {response.get('symbol')}",
        f"  Status      : {response.get('status')}",
        f"  Type        : {response.get('type')}",
        f"  Side        : {response.get('side')}",
        f"  Orig Qty    : {response.get('origQty')}",
        f"  Executed    : {response.get('executedQty')}",
        f"  Avg Price   : {'n/a' if _is_zero(response.get('avgPrice')) else response.get('avgPrice')}",
    ]
    if not _is_zero(response.get("price")):
        lines.append(f"  Price       : {response.get('price')}")
    lines.append("--------------------------")
    return "\n".join(lines)
