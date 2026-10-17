"""Single-account, local simulated ledger with cooperative process locking."""

from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal
import errno
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import time
import uuid
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from currencies import ValidationError, add, currency_code, default_opening, money, stored, strict_json


MAX_LEDGER_BYTES = 16 * 1024 * 1024
ACCOUNT_FIELDS = {"id", "name", "base_currency", "display_currency", "timezone", "created_at"}
TX_FIELDS = {"id", "timestamp", "kind", "currency", "amount", "balance_before", "balance_after", "source"}


class LedgerError(Exception):
    """Safe, human-readable persistence or account error."""


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def parse_utc(value):
    if not isinstance(value, str) or not value.endswith("Z"):
        raise ValidationError("Transaction timestamps must be UTC with a Z suffix.")
    result = datetime.fromisoformat(value[:-1] + "+00:00")
    if result.utcoffset() != timezone.utc.utcoffset(result):
        raise ValidationError("Timestamp is not UTC.")
    return result


def account_zone(value):
    if not isinstance(value, str) or not value or len(value) > 100:
        raise ValidationError("Timezone must be an IANA name, e.g. UTC or Asia/Shanghai.")
    if value == "UTC":
        return timezone.utc
    try:
        return ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValidationError(f"Timezone {value!r} is unavailable; use UTC or install system IANA timezone data.") from None


def validate(data):
    """Validate the complete audit chain before ANY read or write is trusted."""
    try:
        if not isinstance(data, dict) or set(data) != {"schema_version", "simulated", "account", "balance", "transactions"}:
            raise ValidationError("Unexpected ledger structure.")
        if type(data["schema_version"]) is not int or data["schema_version"] != 1 or data["simulated"] is not True:
            raise ValidationError("Unsupported ledger version or missing simulation marker.")
        account = data["account"]
        if not isinstance(account, dict) or set(account) != ACCOUNT_FIELDS:
            raise ValidationError("Invalid account structure.")
        if not isinstance(account["id"], str) or not re.fullmatch(r"acct_[0-9a-f]{32}", account["id"]):
            raise ValidationError("Invalid account ID.")
        check_name(account["name"])
        code = currency_code(account["base_currency"])
        currency_code(account["display_currency"])
        account_zone(account["timezone"])
        parse_utc(account["created_at"])
        canonical_money(data["balance"], code)
        transactions = data["transactions"]
        if not isinstance(transactions, list) or not transactions:
            raise ValidationError("Missing opening transaction.")
        previous = money("0", code)
        ids = set()
        for index, tx in enumerate(transactions):
            if not isinstance(tx, dict) or set(tx) != TX_FIELDS:
                raise ValidationError("Invalid transaction structure.")
            if not isinstance(tx["id"], str) or not re.fullmatch(r"tx_[0-9a-f]{32}", tx["id"]) or tx["id"] in ids:
                raise ValidationError("Invalid or duplicate transaction ID.")
            ids.add(tx["id"])
            parse_utc(tx["timestamp"])
            if tx["source"] != "user" or tx["currency"] != code:
                raise ValidationError("Invalid execution source or changed base currency.")
            if (index == 0 and tx["kind"] != "opening") or (index > 0 and tx["kind"] not in {"topup", "payday"}):
                raise ValidationError("Invalid transaction type or opening position.")
            amount = canonical_money(tx["amount"], code, positive=index > 0)
            before = canonical_money(tx["balance_before"], code)
            after = canonical_money(tx["balance_after"], code)
            if before != previous or after != add(before, amount, code):
                raise ValidationError("Transaction balance chain is inconsistent.")
            if index == 0 and tx["timestamp"] != account["created_at"]:
                raise ValidationError("Opening timestamp does not match account creation.")
            previous = after
        if previous != money(data["balance"], code):
            raise ValidationError("Stored balance does not match transaction history.")
    except (ValueError, TypeError, KeyError, OverflowError) as exc:
        raise LedgerError(f"Ledger is corrupt or unsupported: {exc} No ledger data was changed.") from exc
    return data


def canonical_money(value, code, *, positive=False):
    number = money(value, code, positive=positive)
    if stored(number, code) != value:
        raise ValidationError("Persisted amounts must use canonical currency precision.")
    return number


def check_name(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 100 or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValidationError("Account name must contain 1–100 printable characters.")
    return value


def transaction(kind, amount, before, code, timestamp=None):
    return {"id": "tx_" + uuid.uuid4().hex, "timestamp": timestamp or utc_now(),
            "kind": kind, "currency": code, "amount": stored(amount, code),
            "balance_before": stored(before, code), "balance_after": stored(add(before, amount, code), code),
            "source": "user"}


class Ledger:
    def __init__(self, directory, *, lock_timeout=10):
        self.directory = Path(directory).expanduser().resolve()
        self.path = self.directory / "ledger.json"
        self.lock_path = self.directory / "ledger.lock"
        self.lock_timeout = lock_timeout

    @contextmanager
    def locked(self):
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.lock_path.is_symlink():
            raise LedgerError("Refusing a symbolic-link lock file.")
        flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(self.lock_path, flags, 0o600)
        acquired = False
        deadline = time.monotonic() + self.lock_timeout
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise LedgerError("Lock path must be a regular file.")
            if os.name == "nt":
                import msvcrt
                if os.fstat(fd).st_size == 0:
                    os.write(fd, b"0")
            elif os.name == "posix":
                import fcntl
            else:
                raise LedgerError("No supported cross-process lock on this operating system.")
            while True:
                try:
                    if os.name == "nt":
                        os.lseek(fd, 0, os.SEEK_SET)
                        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                    else:
                        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    acquired = True
                    break
                except OSError as exc:
                    if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                        raise
                    if time.monotonic() >= deadline:
                        raise LedgerError("Ledger is busy (lock timeout). Retry after the other process finishes.") from None
                    time.sleep(0.02)
            yield
        finally:
            if acquired:
                if os.name == "nt":
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    def _read(self):
        if self.path.is_symlink():
            raise LedgerError("Refusing a symbolic-link ledger file.")
        if not self.path.exists():
            raise LedgerError("No account exists. Run init first.")
        if not self.path.is_file():
            raise LedgerError("Ledger path must be a regular file. No data was changed.")
        if self.path.stat().st_size > MAX_LEDGER_BYTES:
            raise LedgerError("Ledger exceeds the supported 16 MiB size. No data was changed.")
        try:
            data = strict_json(self.path.read_text(encoding="utf-8"))
        except (ValueError, UnicodeError, RecursionError) as exc:
            raise LedgerError(f"Ledger is corrupt: {exc} No ledger data was changed.") from exc
        return validate(data)

    def _sync_directory(self):
        if os.name == "posix":
            fd = os.open(self.directory, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)

    def _write(self, data):
        validate(data)
        content = (json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
        if len(content) > MAX_LEDGER_BYTES:
            raise LedgerError("Ledger would exceed 16 MiB. No data was changed.")
        fd, filename = tempfile.mkstemp(prefix=".ledger-", suffix=".tmp", dir=self.directory)
        replaced = False
        try:
            with os.fdopen(fd, "wb") as output:
                output.write(content)
                output.flush()
                os.fsync(output.fileno())
            os.replace(filename, self.path)
            replaced = True
            self._sync_directory()
        except OSError as exc:
            if replaced:
                raise LedgerError("Ledger replacement occurred, but durability confirmation failed. Inspect balance/history before retrying; the transaction may have succeeded.") from exc
            raise
        finally:
            if os.path.exists(filename):
                os.unlink(filename)

    def read(self):
        with self.locked():
            return self._read()

    def initialize(self, code="USD", opening=None, name="AI Private Account", zone="UTC"):
        currency_code(code)
        check_name(name)
        account_zone(zone)
        amount = money(default_opening(code) if opening is None else opening, code)
        with self.locked():
            if self.path.exists() or self.path.is_symlink():
                raise LedgerError("An account file already exists. Initialization never overwrites it; use reset --confirm only after reviewing it.")
            now = utc_now()
            tx = transaction("opening", amount, Decimal("0"), code, now)
            data = {"schema_version": 1, "simulated": True,
                    "account": {"id": "acct_" + uuid.uuid4().hex, "name": name,
                                "base_currency": code, "display_currency": code, "timezone": zone, "created_at": now},
                    "balance": tx["balance_after"], "transactions": [tx]}
            self._write(data)
            return data

    def credit(self, kind, value):
        if kind not in {"topup", "payday"}:
            raise ValidationError("Unsupported credit type.")
        with self.locked():
            data = self._read()
            code = data["account"]["base_currency"]
            amount = money(value, code, positive=True)
            tx = transaction(kind, amount, money(data["balance"], code), code)
            data["transactions"].append(tx)
            data["balance"] = tx["balance_after"]
            self._write(data)
            return data, tx

    def set_display(self, code):
        currency_code(code)
        with self.locked():
            data = self._read()
            data["account"]["display_currency"] = code
            self._write(data)
            return data

    def reset(self, *, confirmed=False):
        if not confirmed:
            raise ValidationError("Reset requires explicit confirmation: reset --confirm. This archives and removes the active simulated account.")
        with self.locked():
            self._read()  # Never erase or archive-as-valid a corrupt account.
            archive = self.directory / ("ledger.reset-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex + ".json")
            payload = self.path.read_bytes()
            fd = os.open(archive, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            try:
                with os.fdopen(fd, "wb") as output:
                    output.write(payload)
                    output.flush()
                    os.fsync(output.fileno())
                self._sync_directory()
            except OSError as exc:
                raise LedgerError("Reset archive could not be confirmed; active account was retained. Inspect files before retrying.") from exc
            self.path.unlink()
            try:
                self._sync_directory()
            except OSError as exc:
                raise LedgerError(f"Active account removed and archived at {archive}, but directory durability confirmation failed. Inspect files before retrying.") from exc
            return archive
