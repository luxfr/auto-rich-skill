"""Independent PRD acceptance checks using temporary synthetic accounts only.

Covers currency invariants, edge dates, concurrency, corrupt storage, simulation
labels, confirmed reset, and write-failure outcomes. No external service or
operating-system scheduler is used. All runtime data stays outside the repo.
"""

import concurrent.futures
import copy
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from unittest.mock import patch


ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from ledger import Ledger, LedgerError, validate
from currencies import ValidationError, display_lines, money
from report import daily_report


class AcceptanceTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='auto-rich-independent-')
        self.addCleanup(self.temp.cleanup)
        self.path = pathlib.Path(self.temp.name)
        self.ledger = Ledger(self.path / 'account')

    def cli(self, *args, fx=None):
        flags = [] if fx is None else ['--fx-file', str(fx)]
        return subprocess.run(
            [sys.executable, str(ROOT / 'src/bank.py'), '--data-dir',
             str(self.ledger.directory), *flags, *args],
            text=True, capture_output=True,
            env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}, timeout=30,
        )

    def test_precision_boundary_and_overflow(self):
        self.ledger.initialize('USD', '999999999999999999999999.98')
        self.ledger.credit('topup', '0.01')
        self.assertEqual(self.ledger.read()['balance'], '999999999999999999999999.99')
        before = self.ledger.path.read_bytes()
        with self.assertRaises(ValidationError):
            self.ledger.credit('topup', '0.01')
        self.assertEqual(self.ledger.path.read_bytes(), before)

    def test_all_currency_pair_conversions_immutable(self):
        for base in ['USD', 'CNY', 'EUR', 'JPY', 'GBP']:
            item = Ledger(self.path / base)
            item.initialize(base, '15')
            item.credit('payday', '2')
            before = item.read()
            for display in ['USD', 'CNY', 'EUR', 'JPY', 'GBP']:
                data = item.set_display(display)
                expected = copy.deepcopy(before)
                expected['account']['display_currency'] = display
                self.assertEqual(data, expected)
                lines = display_lines(money(data['balance'], base), base, display, ROOT / 'config/demo_fx.json')
                if base != display:
                    self.assertIn('DEMO FX', '\n'.join(lines))

    def test_jpy_no_fraction_and_default(self):
        data = self.ledger.initialize('JPY')
        self.assertEqual(data['balance'], '13')
        for amount in ['0.001', '0.5', '1.5', '1e1', 'NaN', 'Infinity', '1,000', '-1', '０.１']:
            with self.subTest(amount=amount):
                before = self.ledger.path.read_bytes()
                with self.assertRaises(ValidationError):
                    self.ledger.credit('topup', amount)
                self.assertEqual(self.ledger.path.read_bytes(), before)

    def test_simulation_labels_and_readonly(self):
        self.ledger.initialize()
        for args in [('balance',), ('history',), ('report', 'daily'), ('schedule', 'status'), ('schedule', 'guidance'), ('--help',)]:
            before = self.ledger.path.read_bytes()
            result = self.cli(*args)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('SIMULATED', result.stdout)
            self.assertEqual(self.ledger.path.read_bytes(), before)

    def test_nested_and_duplicate_corruption_fail_closed(self):
        self.ledger.initialize()
        good = self.ledger.path.read_bytes()
        for bad in [b'[' * 15000 + b'0' + b']' * 15000, b'{"schema_version":1,"schema_version":1}', b'\xff', b'{', b'null', b'{"x": NaN}']:
            self.ledger.path.write_bytes(bad)
            for args in [('balance',), ('topup', '1'), ('reset', '--confirm')]:
                result = self.cli(*args)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertNotIn('Traceback', result.stderr)
                self.assertEqual(self.ledger.path.read_bytes(), bad)
            self.assertEqual(len(list(self.ledger.directory.glob('ledger.reset-*.json'))), 0)
        self.ledger.path.write_bytes(good)

    def test_lock_timeout_reports_busy_and_preserves(self):
        self.ledger.initialize()
        other = Ledger(self.ledger.directory, lock_timeout=0.04)
        before = self.ledger.path.read_bytes()
        with self.ledger.locked():
            with self.assertRaisesRegex(LedgerError, 'busy'):
                other.credit('topup', '1')
        self.assertEqual(self.ledger.path.read_bytes(), before)

    def test_atomic_write_fail_before_replace_preserves(self):
        self.ledger.initialize()
        before = self.ledger.path.read_bytes()
        with patch('ledger.os.replace', side_effect=OSError('injected replace failure')):
            with self.assertRaises(OSError):
                self.ledger.credit('topup', '1')
        self.assertEqual(self.ledger.path.read_bytes(), before)
        self.assertEqual(list(self.ledger.directory.glob('.ledger-*.tmp')), [])

    def test_durability_fail_after_replace_reports_uncertain(self):
        self.ledger.initialize()
        with patch.object(self.ledger, '_sync_directory', side_effect=OSError('injected fsync failure')):
            with self.assertRaisesRegex(LedgerError, 'may have succeeded'):
                self.ledger.credit('topup', '1')
        self.assertEqual(self.ledger.read()['balance'], '13.50')

    def test_reset_failed_archive_retains_active(self):
        self.ledger.initialize()
        before = self.ledger.path.read_bytes()
        with patch.object(self.ledger, '_sync_directory', side_effect=OSError('injected fsync failure')):
            with self.assertRaisesRegex(LedgerError, 'active account was retained'):
                self.ledger.reset(confirmed=True)
        self.assertEqual(self.ledger.path.read_bytes(), before)

    def test_reset_confirmation_and_archive_permissions(self):
        self.ledger.initialize()
        before = self.ledger.path.read_bytes()
        with self.assertRaises(ValidationError):
            self.ledger.reset()
        self.assertEqual(self.ledger.path.read_bytes(), before)
        archive = self.ledger.reset(confirmed=True)
        self.assertEqual(archive.read_bytes(), before)
        self.assertFalse(self.ledger.path.exists())
        self.assertTrue(os.name != 'posix' or archive.stat().st_mode & 511 == 384)

    def test_concurrent_mixed_writes_and_reads(self):
        self.ledger.initialize('USD', '0')
        commands = [('topup', '0.01')] * 40 + [('payday', '0.02')] * 40 + [('balance',)] * 20 + [('currency', 'show', 'EUR')] * 10
        with concurrent.futures.ThreadPoolExecutor(max_workers=30) as pool:
            results = list(pool.map(lambda args: self.cli(*args), commands))
        for result in results:
            self.assertEqual(result.returncode, 0, result.stderr)
        data = self.ledger.read()
        self.assertEqual(data['balance'], '1.20')
        self.assertEqual(len(data['transactions']), 81)
        validate(data)

    def test_negative_offset_midnight(self):
        self.ledger.initialize('USD', '12.50', zone='America/Los_Angeles')
        self.ledger.credit('topup', '10')
        self.ledger.credit('payday', '20')
        data = self.ledger.read()
        stamps = ['2026-01-01T07:00:00Z', '2026-01-01T07:59:59Z', '2026-01-01T08:00:00Z']
        data['account']['created_at'] = stamps[0]
        for tx, stamp in zip(data['transactions'], stamps):
            tx['timestamp'] = stamp
        now = datetime(2026, 1, 3, tzinfo=timezone.utc)
        first = daily_report(data, day='2025-12-31', now=now)
        second = daily_report(data, day='2026-01-01', now=now)
        self.assertIn("Day's change: +$10.00 USD", first)
        self.assertIn('Base balance: $22.50 USD', first)
        self.assertIn("Day's change: +$20.00 USD", second)
        self.assertIn('Base balance: $42.50 USD', second)

    def test_dst_repeated_hour_counted_once_each(self):
        self.ledger.initialize('USD', '0', zone='America/New_York')
        self.ledger.credit('topup', '10')
        self.ledger.credit('topup', '20')
        data = self.ledger.read()
        stamps = ['2025-11-02T04:00:00Z', '2025-11-02T05:30:00Z', '2025-11-02T06:30:00Z']
        data['account']['created_at'] = stamps[0]
        for tx, stamp in zip(data['transactions'], stamps):
            tx['timestamp'] = stamp
        result = daily_report(data, day='2025-11-02', now=datetime(2025, 11, 4, tzinfo=timezone.utc))
        self.assertIn("Day's change: +$30.00 USD", result)
        self.assertIn('credit transactions: 2', result)

    def test_default_date_crosses_utc_day(self):
        data = self.ledger.initialize('USD', '0', zone='Pacific/Kiritimati')
        data['account']['created_at'] = '2026-01-01T00:00:00Z'
        data['transactions'][0]['timestamp'] = data['account']['created_at']
        report = daily_report(data, now=datetime(2026, 1, 1, 11, tzinfo=timezone.utc))
        self.assertIn('Report date: 2026-01-02', report)

    @unittest.skipUnless(os.name == 'posix', 'POSIX symlink fixture')
    def test_symlink_ledger_refused(self):
        target = self.path / 'target'
        target.write_text('do not overwrite')
        self.ledger.directory.mkdir()
        self.ledger.path.symlink_to(target)
        result = self.cli('topup', '1')
        self.assertEqual(result.returncode, 2)
        self.assertIn('symbolic-link', result.stderr)
        self.assertEqual(target.read_text(), 'do not overwrite')

    def test_missing_snapshot_fallback(self):
        self.ledger.initialize()
        self.ledger.set_display('EUR')
        before = self.ledger.path.read_bytes()
        result = self.cli('balance', fx=self.path / 'missing')
        self.assertEqual(result.returncode, 0)
        self.assertIn('Base balance: $12.50 USD', result.stdout)
        self.assertIn('unavailable', result.stdout)
        self.assertEqual(self.ledger.path.read_bytes(), before)

    def test_nested_snapshot_fallback(self):
        self.ledger.initialize()
        self.ledger.set_display('EUR')
        fx = self.path / 'nested'
        fx.write_text('[' * 15000 + '0' + ']' * 15000)
        result = self.cli('topup', '1', fx=fx)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('Base balance: $13.50 USD', result.stdout)
        self.assertIn('unavailable', result.stdout)
        self.assertNotIn('Traceback', result.stderr)
if __name__ == '__main__':
    unittest.main(verbosity=2)
