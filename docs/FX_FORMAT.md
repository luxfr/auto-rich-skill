# Local DEMO FX snapshots

All displayed conversion values are **SIMULATED / 虚拟资产**. P0 accepts **synthetic DEMO snapshots only**. Neither the bundled sample nor a user-supplied file is a live market feed, an executed exchange, or a redeemable quote.

The bundled snapshot is `config/demo_fx.json`. The reference settings file `config/example.json` is a different document and is not loaded by the CLI.

## Schema

```json
{
  "kind": "DEMO",
  "source": "Synthetic demo snapshot; not market data",
  "as_of": "2026-10-17",
  "base": "USD",
  "rates": {
    "USD": "1",
    "CNY": "7.20",
    "EUR": "0.92",
    "JPY": "150",
    "GBP": "0.78"
  }
}
```

- `kind`: exactly `DEMO`. This MVP does not accept a real-market mode.
- `source`: a nonempty printable label, at most 200 characters, explaining that the numbers are synthetic. It is displayed alongside the converted amount.
- `as_of`: a valid ISO calendar date (`YYYY-MM-DD`) for this snapshot. A date does not make synthetic numbers a historical market quote.
- `base`: snapshot denominator currency, which is separate from the account's immutable base currency. Use a supported code: USD, CNY, EUR, JPY or GBP.
- `rates`: positive, finite plain decimal strings, at most 40 characters each, between `0.000000001` and `1000000000` inclusive. Only supported currency codes are accepted. Each value states how many units of that currency equal one unit of the snapshot's base; the snapshot base has rate `1`.

Files must be UTF-8 JSON no larger than 64 KiB, without duplicate keys or non-finite constants. Use strings for rates, not JSON numbers or scientific notation.

For this example, one synthetic USD corresponds to 0.92 synthetic EUR. A cross-rate is the destination rate divided by the source rate. The displayed amount is rounded to the destination currency's supported precision; persisted base balance and transaction amounts remain unchanged. Missing currencies do not imply a zero or 1:1 exchange rate.

Keep the snapshot outside the repository if it includes any private labeling or non-public context. The publicly committed bundled snapshot is synthetic only and must contain no account information, credentials or tokens.

## Use

Place global options before the subcommand:

```bash
python3 src/bank.py --data-dir "$HOME/.local/share/auto-rich" \
  --fx-file /path/to/synthetic-fx.json balance

python3 src/bank.py --data-dir "$HOME/.local/share/auto-rich" \
  --fx-file /path/to/synthetic-fx.json report daily

python3 src/bank.py --data-dir "$HOME/.local/share/auto-rich" \
  --no-fx balance
```

`--fx-file` applies to that invocation. It does not install an external provider, fetch a URL, or authenticate an account. `--no-fx` turns conversion off for that invocation.

## Missing or invalid data

If the selected file is absent, malformed, invalid, or lacks a needed rate, the program falls back to the original base-currency balance and gives a clear warning. It must not silently invent a rate or present the bundled demonstration rate as if it came from the requested file. Invalid FX must not change the ledger.

A display in the account's own base currency does not require FX. No FX availability condition authorizes a real-money connection or a change to the account's base currency.
