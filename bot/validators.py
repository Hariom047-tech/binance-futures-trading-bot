"""Input validation for CLI and UI."""

from decimal import Decimal, InvalidOperation

VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "TWAP"}


class ValidationError(ValueError):
    pass


def validate_symbol(symbol: str) -> str:
    if not symbol or not symbol.strip():
        raise ValidationError("Symbol is required (e.g. BTCUSDT).")
    cleaned = symbol.strip().upper()
    if not cleaned.isalnum() or len(cleaned) < 5:
        raise ValidationError(f"Invalid symbol: '{symbol}'.")
    return cleaned


def validate_side(side: str) -> str:
    if not side:
        raise ValidationError("Side is required (BUY or SELL).")
    cleaned = side.strip().upper()
    if cleaned not in VALID_SIDES:
        raise ValidationError(f"Side must be BUY or SELL, got '{side}'.")
    return cleaned


def validate_order_type(order_type: str) -> str:
    if not order_type:
        raise ValidationError("Order type is required.")
    cleaned = order_type.strip().upper().replace("-", "_")
    if cleaned not in VALID_ORDER_TYPES:
        raise ValidationError(f"Order type must be one of {sorted(VALID_ORDER_TYPES)}.")
    return cleaned


def _positive_decimal(value, field_name: str) -> Decimal:
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, TypeError):
        raise ValidationError(f"{field_name} must be a number, got '{value}'.")
    if dec <= 0:
        raise ValidationError(f"{field_name} must be greater than 0.")
    return dec


def validate_quantity(quantity) -> Decimal:
    if quantity is None:
        raise ValidationError("Quantity is required.")
    return _positive_decimal(quantity, "Quantity")


def validate_price(price, required: bool = True):
    if price is None or (isinstance(price, str) and not price.strip()):
        if required:
            raise ValidationError("Price is required for LIMIT orders.")
        return None
    return _positive_decimal(price, "Price")


def validate_slices(slices) -> int:
    try:
        n = int(slices)
    except (TypeError, ValueError):
        raise ValidationError(f"Slices must be a whole number, got '{slices}'.")
    if n < 2:
        raise ValidationError("Slices must be at least 2 for TWAP.")
    if n > 100:
        raise ValidationError("Slices capped at 100.")
    return n


def validate_interval(interval) -> float:
    try:
        secs = float(interval)
    except (TypeError, ValueError):
        raise ValidationError(f"Interval must be seconds, got '{interval}'.")
    if secs < 0:
        raise ValidationError("Interval cannot be negative.")
    return secs
