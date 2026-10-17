---
name: auto-rich
description: Manage a local simulated wealth account with fictional top-ups, payday, balance, transaction history, display-currency conversion, and daily reports. Use for Auto Rich, virtual money, simulated salary, or 虚拟财富 requests. Never connect real financial accounts or move real funds.
---

# Auto Rich

Use this skill only for **SIMULATED / 虚拟资产**. Currency names and symbols are real-world units; all account balances, credits, reports, and receipts are fictional and cannot be redeemed.

## Runtime and scope

- Python 3.11+ and standard library only. Run commands from this skill's root, or use an absolute path to `src/bank.py`.
- Select one private local data directory for each account. Prefer a directory outside the repository. Pass `--data-dir PATH` consistently before the subcommand.
- Read `README.md` for usage. `config/example.json` is an illustrative reference, not a loaded settings file.
- This P0 release has no active scheduler, automatic top-up rules, notifications, real banking, payments, investment, wallets, or external exchange-rate integration.
- Do not claim that copying this directory installs a host integration. Follow the actual host's supported Skill installation method.

## First use

When the user explicitly requests a new simulated account, establish its display name, base currency, opening balance, time zone, and local data directory. Clearly state any defaults before using them. Default name is `AI Private Account`, default opening amount is `12.50`, and UTC is a safe explicit time-zone choice when no other zone has been established.

Supported base currencies: USD, CNY, EUR, JPY, GBP. The base currency becomes immutable after opening. The default JPY opening balance is 13 because JPY has no minor unit; an explicitly supplied fractional JPY amount must be rejected rather than silently rounded.

```bash
python3 src/bank.py --data-dir "PRIVATE_DIRECTORY" init \
  --name "AI Private Account" --currency USD \
  --opening-balance 12.50 --timezone UTC
```

Never reset, overwrite, or replace an existing ledger to make `init` succeed. If initialization reports an existing account, inspect that account or ask the user whether they want a separate data directory.

## User intent and command mapping

| Explicit user intent | Command |
| --- | --- |
| View my simulated balance | `balance` |
| Add 1,000 simulated base-currency units | `topup 1000` |
| Claim my simulated payday | `payday` (default 500) |
| Claim a custom simulated salary | `payday AMOUNT` |
| Show amounts in EUR | `currency show EUR` |
| View recent transactions | `history --limit 10` |
| Generate today's wealth report | `report daily` |
| Generate a selected local day's report | `report daily --date YYYY-MM-DD` |
| Check scheduling | `schedule status` |
| Inspect future scheduling requirements | `schedule guidance` |
| Reset this simulated account after confirmation | `reset --confirm` |

Prefix each command with `python3 src/bank.py --data-dir "PRIVATE_DIRECTORY"`.

Read-only balance, history and report requests must not trigger `init`, `topup`, `payday`, or reset as a side effect. Do not treat a vague wish to become rich as permission to choose an arbitrary credit amount. Each manual credit creates a new transaction; inspect history before retrying an operation whose outcome is uncertain.

## Reset confirmation

Before invoking `reset --confirm` on behalf of a user, obtain an explicit confirmation covering the selected account and data directory. Explain that the current ledger will be archived in the same directory, the current account removed, and a new account may then be initialized. The archive remains private data. Never add `--confirm` merely to bypass a warning or solve another command's error.

## Currency and report safeguards

- Use CLI output as the source of truth; never calculate persisted balances with binary floating point or edit the JSON ledger manually.
- All credits use the immutable base currency. A change in display currency does not exchange the account's assets or change its base amount.
- Built-in FX is a dated **DEMO** snapshot. Preserve its source/date and simulation label when summarizing. Do not call it live, market-verified, redeemable, or an executed exchange.
- `--fx-file PATH` selects a user-supplied local DEMO snapshot; real-market snapshots are not supported in this MVP. The JSON schema and synthetic-only boundary are in `docs/FX_FORMAT.md`. `--no-fx` disables conversion. If a needed rate is missing or unavailable, present the base balance and the CLI warning; never invent a rate.
- The account time zone determines daily report dates. UTC audit timestamps are not necessarily the same calendar day. Opening balance is separate from daily top-up/payday change.
- Show clear validation and storage errors before any humorous text. Do not report success when a command failed or the outcome is uncertain.

## Output style

Keep amounts, precision, transaction IDs, source, dates, and balances faithful to actual CLI output. Financially formal layouts and silly wealth advice are welcome, but retain **SIMULATED / 虚拟资产** prominently. Never describe an output as a real bank receipt or imply a real service has approved a payment.

## Automation boundary

`schedule status` and `schedule guidance` are informational only and do not require an initialized account. P1 automation is deferred. Do not invent `schedule enable`, install cron/launchd/Task Scheduler tasks, create reminders, or repeatedly call payday/topup based only on this skill. Any future automation requires an explicit user-enabled rule, limits, account time zone, idempotency, pause/disable behavior, and a verified host capability. See `docs/P1_PLAN.md`.

## Privacy and publication

Keep real account information, local ledgers, archives, configs and credentials out of Git and public artifacts. Use synthetic data for examples. Never ask for payment details, bank credentials, wallet keys, or investment account access. Public repository creation, remote pushes, publication, and license selection require the owner's authorization; this skill does not grant it.
