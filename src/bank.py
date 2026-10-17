#!/usr/bin/env python3
"""Auto Rich Skill local CLI. All balances and actions are SIMULATED."""

import argparse
from pathlib import Path
import sys

from currencies import ValidationError, display_lines, format_money, money
from ledger import Ledger, LedgerError
from report import daily_report


ROOT = Path(__file__).resolve().parent.parent
BANNER = "[SIMULATED / 虚拟资产] No real funds. No real banking services."


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(2, f"[SIMULATED / 虚拟资产] Error: {message}\n")


def positive_limit(value):
    try:
        limit = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("limit must be an integer from 1 to 10000") from None
    if not 1 <= limit <= 10000:
        raise argparse.ArgumentTypeError("limit must be an integer from 1 to 10000")
    return limit


def parser():
    result = Parser(description="Auto Rich Skill: simulated local wealth, never real money.")
    result.add_argument("--data-dir", default=str(ROOT / "data"), help="Private local ledger directory (default: repository data/).")
    fx = result.add_mutually_exclusive_group()
    fx.add_argument("--fx-file", default=str(ROOT / "config" / "demo_fx.json"), help="Local DEMO-only FX JSON snapshot.")
    fx.add_argument("--no-fx", action="store_true", help="Disable display conversion.")
    sub = result.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init", help="Create an account; never overwrite one.")
    init.add_argument("--currency", default="USD")
    init.add_argument("--opening-balance", default=None)
    init.add_argument("--name", default="AI Private Account")
    init.add_argument("--timezone", default="UTC")
    sub.add_parser("balance", help="Show simulated base balance and optional display estimate.")
    topup = sub.add_parser("topup", help="Credit a user-requested simulated amount.")
    topup.add_argument("amount")
    payday = sub.add_parser("payday", help="Credit simulated salary (default 500 base units).")
    payday.add_argument("amount", nargs="?", default="500")
    currency = sub.add_parser("currency", help="Change display currency only.")
    currency_sub = currency.add_subparsers(dest="currency_command", required=True)
    currency_sub.add_parser("show").add_argument("code")
    history = sub.add_parser("history", help="Show newest transactions first.")
    history.add_argument("--limit", type=positive_limit, default=10)
    report = sub.add_parser("report", help="Generate a manual report.")
    reports = report.add_subparsers(dest="report_kind", required=True)
    reports.add_parser("daily").add_argument("--date", help="Account-local YYYY-MM-DD (default: today).")
    reset = sub.add_parser("reset", help="Archive and remove the active simulated account.")
    reset.add_argument("--confirm", action="store_true", help="Explicit second confirmation of reset.")
    schedule = sub.add_parser("schedule", help="Read P1 status/guidance; no scheduler is installed.")
    schedule.add_argument("action", choices=("status", "guidance"))
    return result


def show_balance(data, fx_path):
    account = data["account"]
    code = account["base_currency"]
    print(f"Account: {account['name']} ({account['id']})")
    print(f"Base currency: {code} | display currency: {account['display_currency']} | timezone: {account['timezone']}")
    print("\n".join(display_lines(money(data["balance"], code), code, account["display_currency"], fx_path)))


def main(argv=None):
    print(BANNER, flush=True)
    args = parser().parse_args(argv)
    fx_path = None if args.no_fx else args.fx_file
    try:
        ledger = Ledger(args.data_dir)
        if args.command == "init":
            data = ledger.initialize(args.currency, args.opening_balance, args.name, args.timezone)
            print("Simulated account created. Automatic credits and reminders are disabled.")
            if args.currency == "JPY" and args.opening_balance is None:
                print("JPY default opening: 12.50 rounded HALF_UP to ¥13 (zero-decimal currency).")
            show_balance(data, fx_path)
        elif args.command == "balance":
            show_balance(ledger.read(), fx_path)
        elif args.command in {"topup", "payday"}:
            data, tx = ledger.credit(args.command, args.amount)
            print("The Imaginary Treasury Committee has approved this simulated credit.")
            print(f"Recorded {tx['kind']} | ID: {tx['id']} | UTC: {tx['timestamp']} | source: {tx['source']}")
            print(f"Amount: {format_money(money(tx['amount'], tx['currency']), tx['currency'])}")
            print(f"Balance before: {tx['balance_before']} {tx['currency']} | after: {tx['balance_after']} {tx['currency']}")
            show_balance(data, fx_path)
        elif args.command == "currency":
            data = ledger.set_display(args.code)
            print("Display currency saved. Base accounting and transaction amounts are unchanged.")
            show_balance(data, fx_path)
        elif args.command == "history":
            data = ledger.read()
            print("SIMULATED transaction history (newest first; all amounts in base currency)")
            for tx in reversed(data["transactions"][-args.limit:]):
                print(f"{tx['timestamp']} | {tx['id']} | {tx['kind']} | {tx['currency']} +{tx['amount']} | before {tx['balance_before']} -> after {tx['balance_after']} | source {tx['source']}")
        elif args.command == "report":
            print(daily_report(ledger.read(), day=args.date, fx_path=fx_path))
        elif args.command == "reset":
            archive = ledger.reset(confirmed=args.confirm)
            print(f"Simulated account reset. Previous ledger preserved at: {archive}")
            print("Run init to create a new account. Existing archive remains private local data.")
        elif args.command == "schedule":
            print("Automatic credits: disabled. Automatic reports/reminders: disabled.")
            print("P1 scheduling is not implemented. No background service or OS schedule was installed.")
            print("Generate a report manually with: python3 src/bank.py report daily")
            if args.action == "guidance":
                print("See docs/P1_PLAN.md for explicit opt-in, timezone dates, and idempotency design.")
        return 0
    except (ValidationError, LedgerError, OSError, ValueError) as exc:
        print(f"[SIMULATED / 虚拟资产] Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
