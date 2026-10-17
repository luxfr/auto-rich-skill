"""Failure-injection tests use only temporary, synthetic local accounts."""

from datetime import datetime, timezone
from pathlib import Path
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from currencies import ValidationError, load_fx, money
from ledger import Ledger, LedgerError
from report import daily_report


class StorageTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="auto-rich-storage-")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.ledger = Ledger(self.directory)
        self.ledger.initialize()

    def test_atomic_replace_failure_preserves_previous_bytes(self):
        before = self.ledger.path.read_bytes()
        with mock.patch("ledger.os.replace", side_effect=OSError("synthetic disk failure")):
            with self.assertRaises(OSError):
                self.ledger.credit("topup", "10")
        self.assertEqual(self.ledger.path.read_bytes(), before)
        self.assertEqual(list(self.directory.glob(".ledger-*.tmp")), [])
        self.assertEqual(self.ledger.read()["balance"], "12.50")

    def test_file_fsync_failure_preserves_previous_bytes(self):
        before = self.ledger.path.read_bytes()
        with mock.patch("ledger.os.fsync", side_effect=OSError("synthetic sync failure")):
            with self.assertRaises(OSError):
                self.ledger.credit("topup", "10")
        self.assertEqual(self.ledger.path.read_bytes(), before)
        self.assertEqual(list(self.directory.glob(".ledger-*.tmp")), [])

    def test_post_replace_sync_error_warns_of_uncertain_durability(self):
        with mock.patch.object(self.ledger, "_sync_directory", side_effect=OSError("synthetic directory sync failure")):
            with self.assertRaisesRegex(LedgerError, "may have succeeded"):
                self.ledger.credit("topup", "10")
        self.assertEqual(self.ledger.read()["balance"], "22.50")

    def test_reset_archive_sync_failure_retains_active_ledger(self):
        before = self.ledger.path.read_bytes()
        with mock.patch.object(self.ledger, "_sync_directory", side_effect=OSError("synthetic directory sync failure")):
            with self.assertRaisesRegex(LedgerError, "active account was retained"):
                self.ledger.reset(confirmed=True)
        self.assertEqual(self.ledger.path.read_bytes(), before)

    @unittest.skipUnless(os.name == "posix", "POSIX lock contention test")
    def test_lock_timeout_does_not_change_ledger(self):
        import fcntl
        before = self.ledger.path.read_bytes()
        with self.ledger.lock_path.open("r+b") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            other = Ledger(self.directory, lock_timeout=0)
            with self.assertRaisesRegex(LedgerError, "lock timeout"):
                other.credit("topup", "1")
        self.assertEqual(self.ledger.path.read_bytes(), before)

    @unittest.skipUnless(os.name == "posix", "POSIX permission test")
    def test_ledger_and_lock_permissions_are_private(self):
        self.assertEqual(self.ledger.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.ledger.lock_path.stat().st_mode & 0o777, 0o600)
        archive = self.ledger.reset(confirmed=True)
        self.assertEqual(archive.stat().st_mode & 0o777, 0o600)

    @unittest.skipUnless(os.name == "posix", "POSIX symbolic link test")
    def test_symbolic_ledger_refused_without_touching_target(self):
        target = self.directory / "target.json"
        self.ledger.path.rename(target)
        self.ledger.path.symlink_to(target)
        before = target.read_bytes()
        for action in (self.ledger.read, lambda: self.ledger.credit("topup", "1"), lambda: self.ledger.reset(confirmed=True)):
            with self.assertRaisesRegex(LedgerError, "symbolic-link"):
                action()
        self.assertEqual(target.read_bytes(), before)

    @unittest.skipUnless(os.name == "posix", "POSIX symbolic link test")
    def test_symbolic_lock_refused(self):
        self.ledger.lock_path.unlink()
        target = self.directory / "target.lock"
        target.write_text("safe", encoding="utf-8")
        self.ledger.lock_path.symlink_to(target)
        with self.assertRaisesRegex(LedgerError, "symbolic-link lock"):
            self.ledger.read()
        self.assertEqual(target.read_text(encoding="utf-8"), "safe")

    def test_direct_money_rejects_float_and_nonfinite_objects(self):
        from decimal import Decimal
        for value in (1.2, float("nan"), float("inf"), Decimal("NaN"), True, None):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    money(value, "USD")

    def test_report_clock_requires_timezone(self):
        with self.assertRaisesRegex(ValidationError, "timezone-aware"):
            daily_report(self.ledger.read(), now=datetime(2026, 1, 1))

    def test_deeply_nested_fx_falls_back_without_exception(self):
        snapshot = self.directory / "malformed-fx.json"
        snapshot.write_text("[" * 15000 + "0" + "]" * 15000, encoding="utf-8")
        data, warning = load_fx(snapshot)
        self.assertIsNone(data)
        self.assertIn("showing base currency only", warning)

    def test_report_rejects_future_date(self):
        with self.assertRaisesRegex(ValidationError, "future date"):
            daily_report(self.ledger.read(), day="2026-10-18", now=datetime(2026, 10, 17, tzinfo=timezone.utc))


if __name__ == "__main__":
    unittest.main()
