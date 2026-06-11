"""Binance Futures Testnet (USDT-M) REST client with HMAC signing."""

import hashlib
import hmac
import time
from urllib.parse import urlencode

import requests

from .logging_config import get_logger

logger = get_logger("bot.client")

TESTNET_BASE_URL = "https://testnet.binancefuture.com"
RECV_WINDOW = 5000
DEFAULT_TIMEOUT = 10


class BinanceAPIError(Exception):
    def __init__(self, status_code, code, message):
        self.status_code = status_code
        self.code = code
        self.message = message
        super().__init__(f"[HTTP {status_code}] Binance error {code}: {message}")


class BinanceNetworkError(Exception):
    pass


class BinanceFuturesClient:
    def __init__(self, api_key: str, api_secret: str, base_url: str = TESTNET_BASE_URL):
        if not api_key or not api_secret:
            raise ValueError("API key and secret are required.")
        self.api_key = api_key
        self.api_secret = api_secret.encode("utf-8")
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self.session.headers.update({"X-MBX-APIKEY": api_key})

    def _sign(self, params: dict) -> str:
        query = urlencode(params)
        return hmac.new(self.api_secret, query.encode("utf-8"), hashlib.sha256).hexdigest()

    def _request(self, method: str, path: str, params: dict = None, signed: bool = False):
        params = dict(params or {})
        url = f"{self.base_url}{path}"

        if signed:
            params["timestamp"] = int(time.time() * 1000)
            params["recvWindow"] = RECV_WINDOW
            params["signature"] = self._sign(params)

        safe_params = {k: ("***" if k == "signature" else v) for k, v in params.items()}
        logger.info("REQUEST  %s %s params=%s", method, path, safe_params)

        try:
            response = self.session.request(method, url, params=params, timeout=DEFAULT_TIMEOUT)
        except requests.exceptions.RequestException as exc:
            logger.error("NETWORK ERROR on %s %s: %s", method, path, exc)
            raise BinanceNetworkError(str(exc)) from exc

        try:
            payload = response.json()
        except ValueError:
            payload = {"raw": response.text}

        if response.status_code >= 400:
            code = payload.get("code", "?") if isinstance(payload, dict) else "?"
            message = payload.get("msg", response.text) if isinstance(payload, dict) else response.text
            logger.error("RESPONSE %s %s -> HTTP %s body=%s", method, path, response.status_code, payload)
            raise BinanceAPIError(response.status_code, code, message)

        logger.info("RESPONSE %s %s -> HTTP %s body=%s", method, path, response.status_code, payload)
        return payload

    def get_account_balance(self):
        return self._request("GET", "/fapi/v2/balance", signed=True)

    def place_order(self, **params):
        return self._request("POST", "/fapi/v1/order", params=params, signed=True)

    def get_all_open_orders(self):
        return self._request("GET", "/fapi/v1/openOrders", signed=True)

    def get_all_orders(self, symbol: str, limit: int = 100):
        return self._request(
            "GET",
            "/fapi/v1/allOrders",
            params={"symbol": symbol, "limit": limit},
            signed=True,
        )

    def cancel_order(self, symbol: str, order_id):
        return self._request(
            "DELETE",
            "/fapi/v1/order",
            params={"symbol": symbol, "orderId": order_id},
            signed=True,
        )
