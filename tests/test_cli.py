"""Black-box regression tests for the explicitly simulated bank CLI.

Run from the project root with:
    python3 -m unittest discover -s tests -v

The tests invoke the public command-line interface and inspect only its persisted
ledger contract. They intentionally do not import implementation modules.
"""

from __future__ import annotations

import concurrent.futures
import copy
from datetime import datetime
from decimal import Decimal
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from zoneinfo import ZoneInfo


ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "src" / "bank.py"
PLAIN_DECIMAL = re.compile(r"^-?\d+(?:\.\d+)?$")


class BankCliTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="auto-rich-test-")
        self.addCleanup(self.temporary.cleanup)
        self.data = Path(self.temporary.name) / "account"

    @property
    def ledger_path(self):
        return self.data / "ledger.json"

    def invoke(self, *arguments, expected=0, data=None, global_flags=()):
        result = self.raw(*arguments, data=data, global_flags=global_flags)
        output = result.stdout + result.stderr
        if expected == 0:
            self.assertEqual(result.returncode, 0, output)
        elif expected == "failure":
            self.assertNotEqual(result.returncode, 0, output)
        else:
            self.assertEqual(result.returncode, expected, output)
        self.assertIn("SIMULATED", output, output)
        return result

    def raw(self, *arguments, data=None, global_flags=()):
        return subprocess.run(
            [sys.executable, str(CLI), "--data-dir", str(data or self.data),
             *global_flags, *map(str, arguments)],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )

    def initialize(self, currency="USD", amount="12.50", name="Test Account",
                   timezone="UTC", data=None):
        arguments = ["init", "--currency", currency, "--name", name,
                     "--timezone", timezone]
        if amount is not None:
            arguments += ["--opening-balance", amount]
        return self.invoke(*arguments, data=data)

    def ledger(self):
        return json.loads(self.ledger_path.read_text(encoding="utf-8"))

    def assert_balance(self, expected):
        ledger = self.ledger()
        self.assertIsInstance(ledger["balance"], str)
        self.assertEqual(Decimal(ledger["balance"]), Decimal(expected))

    def assert_failed_unchanged(self, *arguments, global_flags=()):
        original = self.ledger_path.read_bytes()
        result = self.invoke(*arguments, expected="failure", global_flags=global_flags)
        self.assertEqual(self.ledger_path.read_bytes(), original)
        return result

    def assert_valid_ledger(self, ledger):
        self.assertEqual(ledger["schema_version"], 1)
        self.assertIs(ledger["simulated"], True)
        account = ledger["account"]
        for key in ("id", "name", "base_currency", "display_currency", "timezone", "created_at"):
            self.assertIsInstance(account[key], str)
            self.assertTrue(account[key])
        ZoneInfo(account["timezone"])
        self.assertIsNotNone(datetime.fromisoformat(account["created_at"].replace("Z", "+00:00")).tzinfo)
        self.assertIsInstance(ledger["balance"], str)
        self.assertRegex(ledger["balance"], PLAIN_DECIMAL)
        self.assertGreater(len(ledger["transactions"]), 0)
        previous = Decimal("0")
        ids = set()
        for position, transaction in enumerate(ledger["transactions"]):
            self.assertIsInstance(transaction["id"], str)
            self.assertTrue(transaction["id"])
            self.assertNotIn(transaction["id"], ids)
            ids.add(transaction["id"])
            self.assertIsInstance(transaction["source"], str)
            self.assertTrue(transaction["source"])
            self.assertEqual(transaction["currency"], account["base_currency"])
            timestamp = datetime.fromisoformat(transaction["timestamp"].replace("Z", "+00:00"))
            self.assertIsNotNone(timestamp.tzinfo)
            for key in ("amount", "balance_before", "balance_after"):
                self.assertIsInstance(transaction[key], str)
                self.assertRegex(transaction[key], PLAIN_DECIMAL)
                self.assertTrue(Decimal(transaction[key]).is_finite())
            before = Decimal(transaction["balance_before"])
            amount = Decimal(transaction["amount"])
            after = Decimal(transaction["balance_after"])
            self.assertEqual(before, previous)
            self.assertEqual(after, before + amount)
            previous = after
            if position == 0:
                self.assertEqual(transaction["kind"], "opening")
                self.assertEqual(transaction["source"], "user")
        self.assertEqual(Decimal(ledger["balance"]), previous)

    def test_help_and_errors_are_explicitly_simulated(self):
        self.invoke("--help")
        self.invoke("init", "--help")
        self.invoke("unknown-command", expected="failure")
        self.invoke("topup", expected="failure")

    def test_init_schema_and_default_opening_balance(self):
        self.initialize(amount=None, name="Personal practice bank")
        ledger = self.ledger()
        self.assert_valid_ledger(ledger)
        self.assertEqual(ledger["account"]["name"], "Personal practice bank")
        self.assertEqual(ledger["account"]["base_currency"], "USD")
        self.assertEqual(ledger["account"]["display_currency"], "USD")
        self.assert_balance("12.50")

    def test_restart_retains_account_and_exact_balance(self):
        self.initialize()
        account_id = self.ledger()["account"]["id"]
        self.invoke("topup", "0.10")
        self.invoke("topup", "0.20")
        balance = self.invoke("balance").stdout
        self.assertIn("12.80", balance)
        self.assert_balance("12.80")
        self.assertEqual(self.ledger()["account"]["id"], account_id)
        self.assert_valid_ledger(self.ledger())

    def test_repeated_decimal_additions_are_exact(self):
        self.initialize(amount="0.10")
        for _ in range(10):
            self.invoke("topup", "0.10")
        self.assert_balance("1.10")
        self.assertEqual(len(self.ledger()["transactions"]), 11)
        self.assert_valid_ledger(self.ledger())

    def test_default_and_explicit_payday(self):
        self.initialize()
        self.invoke("payday")
        self.invoke("payday", "37.25")
        self.assert_balance("549.75")
        transactions = self.ledger()["transactions"]
        self.assertEqual([item["kind"] for item in transactions], ["opening", "payday", "payday"])
        self.assert_valid_ledger(self.ledger())

    def test_existing_init_never_overwrites(self):
        self.initialize()
        self.invoke("topup", "5")
        self.assert_failed_unchanged("init", "--currency", "EUR", "--opening-balance", "999", "--name", "Replacement", "--timezone", "UTC")

    def test_missing_account_fails_without_creating_ledger(self):
        for command in (("balance",), ("topup", "10"), ("payday",), ("history",), ("report", "daily")):
            with self.subTest(command=command):
                self.invoke(*command, expected="failure")
                self.assertFalse(self.ledger_path.exists())

    def test_invalid_credit_amounts_fail_without_mutation(self):
        self.initialize()
        invalid_amounts = ("0", "0.00", "-1", "NaN", "nan", "Inf", "Infinity", "-Infinity", "1e3", "1E3", "1,000", "abc", "1234567890123456789012345")
        for command in ("topup", "payday"):
            for amount in invalid_amounts:
                with self.subTest(command=command, amount=amount):
                    self.assert_failed_unchanged(command, amount)

    def test_large_decimal_amount_remains_exact(self):
        self.initialize(amount="0.01")
        self.invoke("topup", "123456789012345678901234.56")
        self.assert_balance("123456789012345678901234.57")
        self.assert_valid_ledger(self.ledger())

    def test_total_balance_overflow_fails_without_mutation(self):
        self.initialize(amount="999999999999999999999999.99")
        self.assert_failed_unchanged("topup", "0.01")
        self.assert_failed_unchanged("payday", "1")
        self.assert_balance("999999999999999999999999.99")

    def test_currency_minor_units_are_not_silently_rounded(self):
        self.invoke("init", "--currency", "USD", "--opening-balance", "1.001", expected="failure")
        self.assertFalse(self.ledger_path.exists())
        self.initialize()
        self.assert_failed_unchanged("topup", "1.001")
        self.assert_failed_unchanged("payday", "1.001")

    def test_invalid_currency_and_timezone_do_not_initialize(self):
        for flags in (("--currency", "XXX"), ("--timezone", "Mars/Olympus")):
            with self.subTest(flags=flags):
                self.invoke("init", *flags, expected="failure")
                self.assertFalse(self.ledger_path.exists())

    def test_jpy_default_is_rounded_but_explicit_fraction_is_rejected(self):
        self.invoke("init", "--currency", "JPY", "--opening-balance", "12.50", expected="failure")
        self.assertFalse(self.ledger_path.exists())
        self.initialize(currency="JPY", amount=None)
        self.assert_balance("13")
        self.assert_failed_unchanged("topup", "1.50")
        self.assert_failed_unchanged("payday", "0.01")
        self.invoke("topup", "2")
        self.assert_balance("15")
        self.assert_valid_ledger(self.ledger())

    def test_all_five_currencies_work_as_account_bases(self):
        for currency in ("USD", "CNY", "EUR", "JPY", "GBP"):
            with self.subTest(currency=currency):
                data = Path(self.temporary.name) / currency
                self.initialize(currency=currency, amount="12", data=data)
                self.invoke("topup", "3", data=data)
                self.invoke("payday", "4", data=data)
                ledger = json.loads((data / "ledger.json").read_text(encoding="utf-8"))
                self.assertEqual(ledger["account"]["base_currency"], currency)
                self.assertEqual(Decimal(ledger["balance"]), Decimal("19"))
                self.assert_valid_ledger(ledger)

    def write_fx_snapshot(self, **changes):
        snapshot = {
            "kind": "DEMO",
            "source": "Synthetic test snapshot; not market data",
            "as_of": "2026-10-17",
            "base": "USD",
            "rates": {"USD": "1", "CNY": "7.20", "EUR": "0.92", "JPY": "150", "GBP": "0.78"},
        }
        snapshot.update(changes)
        path = Path(self.temporary.name) / "test-fx.json"
        path.write_text(json.dumps(snapshot), encoding="utf-8")
        return path

    def test_custom_demo_fx_converts_display_without_touching_base_money(self):
        self.initialize()
        flags = ("--fx-file", str(self.write_fx_snapshot()))
        self.invoke("currency", "show", "EUR", global_flags=flags)
        before = self.ledger_path.read_bytes()
        result = self.invoke("balance", global_flags=flags)
        output = result.stdout + result.stderr
        self.assertIn("EUR", output)
        self.assertIn("11.50", output)
        self.assertIn("DEMO", output)
        self.assertIn("2026-10-17", output)
        self.assertEqual(self.ledger_path.read_bytes(), before)
        self.assert_balance("12.50")

    def test_custom_demo_fx_supports_cross_currency_conversion(self):
        self.initialize(currency="EUR", amount="9.20")
        flags = ("--fx-file", str(self.write_fx_snapshot()))
        self.invoke("currency", "show", "GBP", global_flags=flags)
        result = self.invoke("balance", global_flags=flags)
        self.assertIn("GBP", result.stdout)
        self.assertIn("7.80", result.stdout)
        self.assert_balance("9.20")

    def test_missing_target_fx_rate_falls_back_to_base(self):
        self.initialize()
        flags = ("--fx-file", str(self.write_fx_snapshot(rates={"USD": "1"})))
        self.invoke("currency", "show", "EUR", global_flags=flags)
        result = self.invoke("balance", global_flags=flags)
        output = result.stdout + result.stderr
        self.assertIn("USD", output)
        self.assertIn("12.50", output)
        self.assert_balance("12.50")

    def test_invalid_demo_fx_snapshot_falls_back_without_changing_ledger(self):
        self.initialize()
        self.invoke("currency", "show", "EUR")
        before = self.ledger_path.read_bytes()
        for changes in (
            {"kind": "LIVE"},
            {"source": ""},
            {"as_of": "not-a-date"},
            {"rates": {"USD": "1", "EUR": "NaN"}},
            {"rates": {"USD": "1", "EUR": "0"}},
        ):
            with self.subTest(changes=changes):
                flags = ("--fx-file", str(self.write_fx_snapshot(**changes)))
                result = self.invoke("balance", global_flags=flags)
                output = result.stdout + result.stderr
                self.assertIn("USD", output)
                self.assertIn("12.50", output)
                self.assertEqual(self.ledger_path.read_bytes(), before)

    def test_currency_changes_display_only(self):
        self.initialize()
        self.invoke("topup", "10.25")
        before = self.ledger()
        self.invoke("currency", "show", "EUR")
        after = self.ledger()
        expected = copy.deepcopy(before)
        expected["account"]["display_currency"] = "EUR"
        self.assertEqual(after, expected)
        self.assert_failed_unchanged("currency", "show", "XXX")

    def test_no_fx_still_displays_authoritative_base_balance(self):
        self.initialize()
        self.invoke("currency", "show", "EUR", global_flags=("--no-fx",))
        result = self.invoke("balance", global_flags=("--no-fx",))
        output = result.stdout + result.stderr
        self.assertIn("USD", output)
        self.assertIn("12.50", output)
        self.assert_balance("12.50")
        self.assertEqual(self.ledger()["account"]["base_currency"], "USD")

    def test_missing_fx_file_preserves_base_balance(self):
        self.initialize()
        flags = ("--fx-file", str(Path(self.temporary.name) / "missing-rates.json"))
        self.invoke("currency", "show", "EUR", global_flags=flags)
        result = self.invoke("balance", global_flags=flags)
        output = result.stdout + result.stderr
        self.assertIn("USD", output)
        self.assertIn("12.50", output)
        self.assert_balance("12.50")

    def test_history_is_read_only_and_honors_limit(self):
        self.initialize()
        for amount in ("1.11", "2.22", "3.33"):
            self.invoke("topup", amount)
        before = self.ledger_path.read_bytes()
        result = self.invoke("history", "--limit", "2")
        self.assertIn("3.33", result.stdout)
        self.assertIn("2.22", result.stdout)
        self.assertNotIn("1.11", result.stdout)
        self.assertEqual(self.ledger_path.read_bytes(), before)
        self.invoke("history", "--limit", "10")

    def test_invalid_history_limits_fail_without_mutation(self):
        self.initialize()
        for limit in ("0", "-1", "10001", "1.5", "abc", "NaN"):
            with self.subTest(limit=limit):
                self.assert_failed_unchanged("history", "--limit", limit)

    def test_daily_report_separates_initial_funding_from_daily_change(self):
        self.initialize(amount="12.50")
        self.invoke("topup", "10")
        self.invoke("payday", "20")
        before = self.ledger_path.read_bytes()
        result = self.invoke("report", "daily")
        output = result.stdout
        self.assertIn("12.50", output)
        self.assertIn("30.00", output)
        self.assertIn("42.50", output)
        self.assertRegex(output, r"Today's change:[^\n]*30\.00")
        self.assertEqual(self.ledger_path.read_bytes(), before)

    def test_daily_report_default_date_uses_account_timezone(self):
        timezone = "Pacific/Kiritimati"
        self.initialize(timezone=timezone)
        before = datetime.now(ZoneInfo(timezone)).date().isoformat()
        result = self.invoke("report", "daily")
        after = datetime.now(ZoneInfo(timezone)).date().isoformat()
        self.assertTrue(before in result.stdout or after in result.stdout, result.stdout)

    def test_daily_report_explicit_date_and_invalid_date(self):
        self.initialize()
        result = self.invoke("report", "daily", "--date", "2000-01-01")
        self.assertIn("2000-01-01", result.stdout)
        self.assertIn("0.00", result.stdout)
        self.assertRegex(result.stdout, r"Day's change:[^\n]*0\.00")
        self.assert_failed_unchanged("report", "daily", "--date", "2026-02-30")

    def test_daily_report_filters_transactions_at_account_midnight(self):
        self.initialize(timezone="Asia/Tokyo")
        self.invoke("topup", "10")
        self.invoke("topup", "20")
        ledger = self.ledger()
        ledger["account"]["created_at"] = "2026-01-01T00:00:00Z"
        for transaction, timestamp in zip(ledger["transactions"], (
            "2026-01-01T00:00:00Z",
            "2026-01-01T14:59:59Z",
            "2026-01-01T15:00:00Z",
        )):
            transaction["timestamp"] = timestamp
        self.ledger_path.write_text(json.dumps(ledger), encoding="utf-8")
        original = self.ledger_path.read_bytes()
        first_day = self.invoke("report", "daily", "--date", "2026-01-01").stdout
        second_day = self.invoke("report", "daily", "--date", "2026-01-02").stdout
        self.assertRegex(first_day, r"Day's change:[^\n]*10\.00")
        self.assertRegex(second_day, r"Day's change:[^\n]*20\.00")
        self.assertEqual(self.ledger_path.read_bytes(), original)

    def test_reset_requires_confirmation_and_archives_original(self):
        self.initialize()
        self.invoke("topup", "3.21")
        original = self.ledger_path.read_bytes()
        self.assert_failed_unchanged("reset")
        self.invoke("reset", "--confirm")
        self.assertFalse(self.ledger_path.exists())
        archives = list(self.data.glob("ledger.reset-*.json"))
        self.assertEqual(len(archives), 1)
        self.assertEqual(archives[0].read_bytes(), original)
        self.initialize(amount="9.99")
        self.assert_balance("9.99")
        self.assertEqual(archives[0].read_bytes(), original)

    def test_schedule_status_is_informational_and_read_only(self):
        self.initialize()
        original = self.ledger_path.read_bytes()
        result = self.invoke("schedule", "status")
        self.assertTrue(result.stdout.strip())
        self.assertEqual(self.ledger_path.read_bytes(), original)

    def test_malformed_json_fails_closed(self):
        self.data.mkdir(parents=True)
        self.ledger_path.write_text('{"schema_version": 1, broken', encoding="utf-8")
        for command in (("balance",), ("topup", "1"), ("payday",), ("history",), ("report", "daily"), ("init",)):
            with self.subTest(command=command):
                self.assert_failed_unchanged(*command)

    def test_duplicate_json_keys_fail_closed_at_any_level(self):
        self.initialize()
        original = self.ledger_path.read_text(encoding="utf-8")
        variants = (
            original.replace('"schema_version": 1', '"schema_version": 999, "schema_version": 1', 1),
            original.replace('"name": "Test Account"', '"name": "Hidden Account", "name": "Test Account"', 1),
            original.replace('"amount": "12.50"', '"amount": "900.00", "amount": "12.50"', 1),
        )
        for index, damaged in enumerate(variants):
            with self.subTest(duplicate_location=index):
                self.assertNotEqual(damaged, original)
                self.ledger_path.write_text(damaged, encoding="utf-8")
                self.assert_failed_unchanged("balance")
                self.assert_failed_unchanged("topup", "1")

    def test_boolean_schema_version_is_not_integer_one(self):
        self.initialize()
        ledger = self.ledger()
        ledger["schema_version"] = True
        self.ledger_path.write_text(json.dumps(ledger), encoding="utf-8")
        self.assert_failed_unchanged("balance")
        self.assert_failed_unchanged("topup", "1")

    def test_corrupt_reset_neither_archives_nor_deletes_ledger(self):
        self.initialize()
        valid = self.ledger()
        valid["balance"] = "999.99"
        for damaged in ('{"broken":', json.dumps(valid)):
            with self.subTest(damaged=damaged[:30]):
                self.ledger_path.write_text(damaged, encoding="utf-8")
                self.assert_failed_unchanged("reset", "--confirm")
                self.assertEqual(list(self.data.glob("ledger.reset-*.json")), [])

    def test_mutated_transaction_chain_fails_closed(self):
        self.initialize()
        self.invoke("topup", "1")
        valid = self.ledger()
        mutations = [
            ("wrong running balance", lambda ledger: ledger["transactions"][-1].update(balance_before="999.00")),
            ("wrong final balance", lambda ledger: ledger.update(balance="900.00")),
            ("numeric monetary amount", lambda ledger: ledger["transactions"][-1].update(amount=1.0)),
            ("duplicate transaction id", lambda ledger: ledger["transactions"][-1].update(id=ledger["transactions"][0]["id"])),
            ("empty transaction id", lambda ledger: ledger["transactions"][-1].update(id="")),
            ("empty source", lambda ledger: ledger["transactions"][-1].update(source="")),
            ("invalid timestamp", lambda ledger: ledger["transactions"][-1].update(timestamp="not-a-time")),
            ("naive timestamp", lambda ledger: ledger["transactions"][-1].update(timestamp="2026-01-01T12:00:00")),
            ("wrong transaction currency", lambda ledger: ledger["transactions"][-1].update(currency="EUR")),
            ("real ledger marker", lambda ledger: ledger.update(simulated=False)),
            ("unknown schema", lambda ledger: ledger.update(schema_version=999)),
        ]
        for label, mutate in mutations:
            with self.subTest(corruption=label):
                damaged = copy.deepcopy(valid)
                mutate(damaged)
                self.ledger_path.write_text(json.dumps(damaged), encoding="utf-8")
                self.assert_failed_unchanged("balance")
                self.assert_failed_unchanged("topup", "1")

    def test_concurrent_init_has_exactly_one_winner(self):
        def initialize(index):
            return self.raw("init", "--currency", "USD", "--opening-balance", "12.50", "--name", f"Account {index}", "--timezone", "UTC")

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
            results = list(executor.map(initialize, range(8)))
        self.assertEqual(sum(result.returncode == 0 for result in results), 1,
                         "\n".join(result.stdout + result.stderr for result in results))
        for result in results:
            self.assertIn("SIMULATED", result.stdout + result.stderr)
        self.assert_balance("12.50")
        self.assertEqual(len(self.ledger()["transactions"]), 1)
        self.assert_valid_ledger(self.ledger())

    def test_concurrent_topups_have_no_lost_updates(self):
        self.initialize()
        with concurrent.futures.ThreadPoolExecutor(max_workers=20) as executor:
            results = list(executor.map(lambda _: self.raw("topup", "0.01"), range(20)))
        for result in results:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("SIMULATED", result.stdout + result.stderr)
        self.assert_balance("12.70")
        self.assertEqual(len(self.ledger()["transactions"]), 21)
        self.assert_valid_ledger(self.ledger())


if __name__ == "__main__":
    unittest.main()
