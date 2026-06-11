# Binance Futures Testnet Trading Bot

Python app to place **MARKET** and **LIMIT** orders on [Binance Futures Testnet](https://testnet.binancefuture.com) (USDT-M). Built with a separate API client layer, CLI, logging, and input validation.

**Author:** Hariom Patidar  
**Bonus features:** TWAP orders, interactive CLI menu, Streamlit UI

## Project structure

```
internship/
  bot/
    client.py          # REST client + HMAC signing
    orders.py          # order logic
    validators.py      # input validation
    logging_config.py
  cli.py               # CLI entry point
  app.py               # Streamlit UI (bonus)
  sample_logs/         # testnet order logs (deliverable)
  requirements.txt
  .env.example
```

## Setup

1. Create account at https://testnet.binancefuture.com (login with GitHub/Google)
2. Scroll to bottom → **API Key** tab → generate key + secret  
   *(Use Futures testnet keys only — keys from binance.com will not work)*
3. Install dependencies:

```bash
pip install -r requirements.txt
```

4. Copy `.env.example` to `.env` and add your keys:

```
BINANCE_API_KEY=your_key
BINANCE_API_SECRET=your_secret
```

## Run (CLI)

Check balance:
```bash
python cli.py --balance
```

Market order:
```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
```

Limit order:
```bash
python cli.py --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.01 --price 50000
```

Interactive menu:
```bash
python cli.py
```

## Run (Streamlit UI — bonus)

```bash
streamlit run app.py
```

## Example output

```
----- Order Request Summary -----
  Symbol     : BTCUSDT
  Side       : BUY
  Type       : MARKET
  Quantity   : 0.01
---------------------------------

----- Order Response -----
  Order ID    : 14779788088
  Status      : NEW
  Executed    : 0.0100
  Avg Price   : n/a
--------------------------

SUCCESS: order placed.
```

## Logging

All API requests/responses/errors go to `logs/trading_bot.log`.  
Sample logs from real testnet runs are in `sample_logs/`:

- `market_order.log`
- `limit_order.log`

## Assumptions

- Base URL: `https://testnet.binancefuture.com`
- Limit orders use `timeInForce=GTC`
- TWAP splits total quantity into timed MARKET slices (bonus)
- Credentials loaded from `.env` via `python-dotenv`
- Direct REST calls with `requests` (no python-binance library)

## Error handling

- Invalid input → validation error before API call
- Binance API errors → error code + message printed
- Network failures → caught and logged
