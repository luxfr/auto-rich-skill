"""Currency precision and explicitly synthetic, local display-only FX."""

from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
import json
from pathlib import Path
import re


CURRENCIES = {
    "USD": ("$", 2), "CNY": ("¥", 2), "EUR": ("€", 2),
    "JPY": ("¥", 0), "GBP": ("£", 2),
}
MAX_INTEGER_DIGITS = 24
PLAIN_DECIMAL = re.compile(r"[0-9]+(?:\.[0-9]+)?\Z", re.ASCII)


class ValidationError(ValueError):
    """A user value or persisted record is not safe to use."""


def currency_code(value):
    if not isinstance(value, str) or value not in CURRENCIES:
        raise ValidationError("Unsupported currency; choose USD, CNY, EUR, JPY or GBP.")
    return value


def quantum(code):
    return Decimal(1).scaleb(-CURRENCIES[currency_code(code)][1])


def money(value, code, *, positive=False):
    """Parse plain decimal strings, never floats or exponential notation."""
    currency_code(code)
    if not isinstance(value, str) or len(value) > 64 or not PLAIN_DECIMAL.fullmatch(value):
        raise ValidationError("Amount must be a finite plain decimal string, e.g. 12.50.")
    integer = value.split(".", 1)[0].lstrip("0") or "0"
    if len(integer) > MAX_INTEGER_DIGITS:
        raise ValidationError("Amount exceeds the 24-integer-digit limit.")
    with localcontext() as ctx:
        ctx.prec = 64
        number = Decimal(value)
        rounded = number.quantize(quantum(code))
        if number != rounded:
            raise ValidationError(f"{code} allows {CURRENCIES[code][1]} decimal places; amount was not changed.")
        if positive and rounded <= 0:
            raise ValidationError("Amount must be greater than zero.")
        return rounded


def stored(number, code):
    with localcontext() as ctx:
        ctx.prec = 64
        result = format(number.quantize(quantum(code)), "f")
    # Apply the same range check to computed totals as incoming amounts.
    money(result, code)
    return result


def add(left, right, code):
    with localcontext() as ctx:
        ctx.prec = 64
        return money(stored(left + right, code), code)


def format_money(number, code):
    symbol, places = CURRENCIES[currency_code(code)]
    return f"{symbol}{number:,.{places}f} {code}"


def default_opening(code):
    return format(Decimal("12.50").quantize(quantum(code), rounding=ROUND_HALF_UP), "f")


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValidationError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def strict_json(text):
    def reject_number(value):
        raise ValidationError(f"Non-finite JSON constant is not allowed: {value}")
    return json.loads(text, object_pairs_hook=unique_object, parse_constant=reject_number)


def load_fx(path):
    """MVP permits DEMO snapshots only. Failure leaves the base balance usable."""
    try:
        if Path(path).stat().st_size > 65536:
            raise ValidationError("FX snapshot exceeds 64 KiB.")
        snapshot = strict_json(Path(path).read_text(encoding="utf-8"))
        if not isinstance(snapshot, dict) or snapshot.get("kind") != "DEMO":
            raise ValidationError("FX snapshot must be explicitly labeled DEMO.")
        source = snapshot.get("source")
        if not isinstance(source, str) or not source.strip() or len(source) > 200 or any(ord(c) < 32 for c in source):
            raise ValidationError("FX snapshot requires a printable source.")
        as_of = snapshot.get("as_of")
        if not isinstance(as_of, str) or date.fromisoformat(as_of).isoformat() != as_of:
            raise ValidationError("FX snapshot requires an ISO YYYY-MM-DD date.")
        base = currency_code(snapshot.get("base"))
        rates = snapshot.get("rates")
        if not isinstance(rates, dict) or not rates:
            raise ValidationError("FX snapshot requires decimal-string rates.")
        checked = {}
        for code, value in rates.items():
            currency_code(code)
            if not isinstance(value, str) or len(value) > 40 or not PLAIN_DECIMAL.fullmatch(value):
                raise ValidationError("FX rates must be finite positive plain decimal strings.")
            rate = Decimal(value)
            if rate <= 0 or rate < Decimal("0.000000001") or rate > Decimal("1000000000"):
                raise ValidationError("FX rate is outside supported DEMO bounds.")
            checked[code] = rate
        if checked.get(base) != Decimal("1"):
            raise ValidationError("FX snapshot base rate must equal 1.")
        return {**snapshot, "rates": checked}, None
    except (OSError, UnicodeError, ValueError, TypeError, InvalidOperation, RecursionError) as exc:
        return None, f"Display conversion unavailable: {exc}; showing base currency only."


def display_lines(balance, base, display, fx_path):
    lines = [f"Base balance: {format_money(balance, base)}"]
    if display == base:
        return lines
    if fx_path is None:
        return lines + ["Display conversion unavailable: FX disabled; showing base currency only."]
    snapshot, warning = load_fx(fx_path)
    if warning:
        return lines + [warning]
    if base not in snapshot["rates"] or display not in snapshot["rates"]:
        return lines + [f"Display conversion unavailable: missing {base}/{display} rate; showing base currency only."]
    with localcontext() as ctx:
        ctx.prec = 80
        converted = (balance * snapshot["rates"][display] / snapshot["rates"][base]).quantize(
            quantum(display), rounding=ROUND_HALF_UP)
    lines.append(f"Display estimate: {format_money(converted, display)}")
    lines.append(f"DEMO FX | source: {snapshot['source']} | as of: {snapshot['as_of']} | not a live market quote")
    return lines
