# Copyable simulated scenarios

All accounts and values below are **SIMULATED / 虚拟资产**. Run from the repository root in a POSIX shell with Python 3.11+. Each scenario creates a fresh temporary directory so it will not overwrite a personal account. Keep or remove those temporary directories yourself after review; they may contain simulated account records and reset archives.

These examples show expected base amounts, not fixed timestamps or transaction IDs. FX quotes are dated demonstration data. Do not use examples as evidence of real funds or real banking services.

The scenarios were executed on Linux with Python 3.12.14. Python 3.11 is the intended minimum, not a separately verified runtime in this pass. Windows locking is implemented but has not been executed on Windows. See [daily-report.txt](daily-report.txt) for actual CLI output from a synthetic USD account.

## 1. USD: account, top-up, payday, display currency, history, report

```bash
USD_DATA="$(mktemp -d)"
python3 src/bank.py --data-dir "$USD_DATA" init \
  --name "Synthetic USD Demo" --currency USD \
  --opening-balance 12.50 --timezone UTC
python3 src/bank.py --data-dir "$USD_DATA" topup 1000
python3 src/bank.py --data-dir "$USD_DATA" payday
python3 src/bank.py --data-dir "$USD_DATA" currency show EUR
python3 src/bank.py --data-dir "$USD_DATA" balance
python3 src/bank.py --data-dir "$USD_DATA" history --limit 10
python3 src/bank.py --data-dir "$USD_DATA" report daily
printf 'Synthetic USD ledger directory: %s\n' "$USD_DATA"
```

Expected base balance: **USD 1,512.50**. If all commands run on the same account-local day, that day's credited change is **USD +1,500.00**, with the **USD 12.50** opening amount shown separately. EUR display does not change the USD ledger. EUR conversion must include the demo source and snapshot date.

Repeat `balance` in a new Python process using the same `USD_DATA` path to check persistence. A repeated `init` using that path should report that the account already exists and leave it intact.

## 2. JPY: zero-decimal currency and strict explicit amounts

```bash
JPY_DATA="$(mktemp -d)"
# Omit --opening-balance: the default 12.50 rounds HALF_UP to JPY 13.
python3 src/bank.py --data-dir "$JPY_DATA" init \
  --name "Synthetic JPY Demo" --currency JPY --timezone UTC
python3 src/bank.py --data-dir "$JPY_DATA" topup 1000
python3 src/bank.py --data-dir "$JPY_DATA" payday 500
python3 src/bank.py --data-dir "$JPY_DATA" balance

# Expected validation failure: JPY does not allow fractional yen.
python3 src/bank.py --data-dir "$JPY_DATA" topup 1.50

# The rejected operation must not have changed the balance.
python3 src/bank.py --data-dir "$JPY_DATA" balance
printf 'Synthetic JPY ledger directory: %s\n' "$JPY_DATA"
```

Expected base balance before and after the rejected command: **JPY 1,513**, with no decimal places. The failed `topup` must not produce a successful credit record. An explicit `init --currency JPY --opening-balance 12.50` must also fail rather than silently rounding; only the omitted default opening amount is normalized.

## 3. Missing FX: base-currency fallback without invented quotes

```bash
NO_FX_DATA="$(mktemp -d)"
python3 src/bank.py --data-dir "$NO_FX_DATA" init \
  --name "Synthetic Missing FX Demo" --currency USD \
  --opening-balance 12.50 --timezone UTC
python3 src/bank.py --data-dir "$NO_FX_DATA" currency show EUR

# This private path does not exist, so there is no supplied FX snapshot.
python3 src/bank.py --data-dir "$NO_FX_DATA" \
  --fx-file "$NO_FX_DATA/unavailable-snapshot.json" balance

# An intentional no-FX display must also retain the original base balance.
python3 src/bank.py --data-dir "$NO_FX_DATA" --no-fx balance
python3 src/bank.py --data-dir "$NO_FX_DATA" history --limit 10
printf 'Synthetic missing-FX ledger directory: %s\n' "$NO_FX_DATA"
```

Expected base balance: **USD 12.50**. The unavailable snapshot should be explained clearly; no fabricated EUR quote should appear. `--no-fx` explicitly disables conversion. Neither command adds a transaction or changes the base amount.

## Reset requires a deliberate choice

Do not run reset as routine cleanup against a personal directory. Once you have explicitly decided to reset a synthetic account, pass its data directory and the confirmation flag:

```bash
python3 src/bank.py --data-dir "$USD_DATA" reset --confirm
```

The previous ledger is archived in that same directory. Reset is not a promise that all past account information has been erased.
