"""Streamlit UI for the trading bot."""

import os
from datetime import datetime

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from bot.client import BinanceAPIError, BinanceFuturesClient, BinanceNetworkError
from bot.logging_config import setup_logging
from bot.orders import build_order_request, place_order
from bot.validators import ValidationError

setup_logging()

st.set_page_config(page_title="Trading Bot", page_icon="📈", layout="wide")

CLIENT_VERSION = 1


def get_client():
    load_dotenv()
    stale = (
        "client" not in st.session_state
        or st.session_state.get("client_version") != CLIENT_VERSION
        or not hasattr(st.session_state.get("client"), "get_all_open_orders")
    )
    if stale:
        key, secret = os.getenv("BINANCE_API_KEY"), os.getenv("BINANCE_API_SECRET")
        st.session_state.client = BinanceFuturesClient(key, secret) if key and secret else None
        st.session_state.client_version = CLIENT_VERSION
    return st.session_state.client


def fmt_time(ms):
    if not ms:
        return "-"
    return datetime.fromtimestamp(int(ms) / 1000).strftime("%Y-%m-%d %H:%M:%S")


def orders_table(orders):
    rows = []
    for o in orders:
        price = o.get("price")
        if price in (None, "0", "0.00"):
            price = "-"
        rows.append({
            "Order ID": o.get("orderId"),
            "Symbol": o.get("symbol"),
            "Side": o.get("side"),
            "Type": o.get("type"),
            "Status": o.get("status"),
            "Price": price,
            "Qty": o.get("origQty"),
            "Executed": o.get("executedQty"),
            "Time": fmt_time(o.get("time")),
        })
    return pd.DataFrame(rows)


def main():
    st.title("Binance Futures Testnet Bot")
    st.caption("USDT-M · testnet.binancefuture.com")

    client = get_client()
    if not client:
        st.error("Add BINANCE_API_KEY and BINANCE_API_SECRET to .env")
        return

    tab1, tab2, tab3 = st.tabs(["Place Order", "Orders", "Balance"])

    with tab1:
        c1, c2 = st.columns(2)
        with c1:
            symbol = st.text_input("Symbol", "BTCUSDT")
            side = st.radio("Side", ["BUY", "SELL"], horizontal=True)
            order_type = st.selectbox("Type", ["MARKET", "LIMIT", "TWAP"])
            qty = st.number_input("Quantity", min_value=0.0001, value=0.01, step=0.001)
            price = st.number_input("Price (LIMIT only)", value=50000.0) if order_type == "LIMIT" else None
            slices = st.number_input("Slices (TWAP)", 2, 100, 3) if order_type == "TWAP" else None
            interval = st.number_input("Interval sec (TWAP)", 0.0, 60.0, 1.0) if order_type == "TWAP" else None
            submit = st.button("Place Order", type="primary", use_container_width=True)

        with c2:
            if not submit:
                st.info("Submit an order to see the result here.")
            else:
                try:
                    req = build_order_request(symbol, side, order_type, qty, price, slices=slices, interval=interval)
                    progress = st.empty()
                    def on_progress(i, total, msg):
                        if isinstance(msg, dict):
                            progress.success(f"Slice {i}/{total} — orderId {msg.get('orderId')}")
                        else:
                            progress.info(str(msg))
                    with st.spinner("Placing order..."):
                        resp = place_order(client, req, on_progress=on_progress if order_type == "TWAP" else None)
                    progress.empty()
                    st.success("Order placed")
                    st.json(resp)
                except ValidationError as e:
                    st.error(str(e))
                except (BinanceAPIError, BinanceNetworkError) as e:
                    st.error(str(e))

    with tab2:
        sym = st.text_input("Symbol", "BTCUSDT", key="hist_sym")
        limit = st.number_input("Limit", 10, 500, 50)
        if st.button("Refresh", key="refresh_orders"):
            st.session_state.pop("open_orders", None)
            for k in list(st.session_state.keys()):
                if str(k).startswith("hist_"):
                    st.session_state.pop(k, None)

        otab, htab = st.tabs(["Open", "History"])
        with otab:
            try:
                open_orders = st.session_state.get("open_orders") or client.get_all_open_orders()
                st.session_state.open_orders = open_orders
                st.dataframe(orders_table(open_orders), use_container_width=True, hide_index=True)
                if open_orders:
                    pick = st.selectbox("Cancel order", [f"{o['orderId']} — {o['symbol']} {o['side']}" for o in open_orders])
                    if st.button("Cancel"):
                        oid = int(pick.split(" — ")[0])
                        sym_cancel = pick.split(" — ")[1].split()[0]
                        client.cancel_order(sym_cancel, oid)
                        st.success("Cancelled")
                        st.session_state.pop("open_orders", None)
                        st.rerun()
            except (BinanceAPIError, BinanceNetworkError) as e:
                st.error(str(e))

        with htab:
            try:
                key = f"hist_{sym}_{limit}"
                history = st.session_state.get(key) or client.get_all_orders(sym.upper(), int(limit))
                st.session_state[key] = history
                st.dataframe(orders_table(history), use_container_width=True, hide_index=True)
            except (BinanceAPIError, BinanceNetworkError) as e:
                st.error(str(e))

    with tab3:
        if st.button("Refresh balance"):
            st.session_state.pop("balances", None)
        try:
            balances = st.session_state.get("balances") or [
                b for b in client.get_account_balance() if float(b.get("balance", 0)) != 0
            ]
            st.session_state.balances = balances
            for b in balances:
                st.metric(b["asset"], f"{float(b['balance']):,.4f}")
        except (BinanceAPIError, BinanceNetworkError) as e:
            st.error(str(e))


if __name__ == "__main__":
    main()
