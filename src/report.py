"""Timezone-aware reports built only from verified simulated transactions."""

from datetime import date, datetime, timezone
from decimal import Decimal

from currencies import ValidationError, add, display_lines, format_money, money
from ledger import account_zone, parse_utc, validate


def daily_report(data, *, day=None, now=None, fx_path=None):
    validate(data)
    account = data["account"]
    zone = account_zone(account["timezone"])
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None or current.utcoffset() is None:
        raise ValidationError("Report clock must be timezone-aware.")
    today = current.astimezone(zone).date()
    target = today if day is None else date.fromisoformat(day)
    if day is not None and target.isoformat() != day:
        raise ValidationError("Report date must be YYYY-MM-DD.")
    if target > today:
        raise ValidationError("Cannot report a future date.")
    code = account["base_currency"]
    change = money("0", code)
    opening = money("0", code)
    balance = money("0", code)
    count = 0
    for tx in data["transactions"]:
        local_day = parse_utc(tx["timestamp"]).astimezone(zone).date()
        amount = money(tx["amount"], code)
        if local_day <= target:
            balance = add(balance, amount, code)
        if local_day == target:
            if tx["kind"] == "opening":
                opening = add(opening, amount, code)
            else:
                change = add(change, amount, code)
                count += 1
    label = "Today's change" if target == today else "Day's change"
    return "\n".join([
        "AUTO RICH PRIVATE BANK [SIMULATED / 虚拟资产]",
        "Fictional account report; not a bank-issued document.",
        f"Account: {account['name']} ({account['id']})",
        f"Report date: {target.isoformat()} | timezone: {account['timezone']}",
        f"Balance basis: {'current recorded balance' if target == today else 'end of selected local day'}",
        *display_lines(balance, code, account["display_currency"], fx_path),
        f"{label}: +{format_money(change, code)} | credit transactions: {count}",
        f"Initial funding on this day: {format_money(opening, code)} (excluded from daily change)",
        "Wealth status: Financially Unstoppable (in this simulation).",
        "Advice: Consider buying the Moon. The imaginary paperwork is surprisingly light.",
        "No real funds. No real banking services. Not financial advice.",
    ])
