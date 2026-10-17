# P1: scheduling and optional simulated top-ups

**Status: design only; not implemented or enabled.** All amounts remain **SIMULATED / 虚拟资产**. This document does not authorize scheduling or ledger mutations.

## Current P0 contract

- `report daily` is manually invoked and read-only.
- `schedule status` reports deferred/disabled scheduling; `schedule guidance` explains the requirements. Both work without an initialized ledger.
- No scheduler, daemon, cron job, host reminder, background credit, or notification is installed.
- `config/example.json` is illustrative and is not consumed by the CLI.
- A report request never authorizes a top-up. Manual `topup`/`payday` commands create new transactions each time.

## Decisions needed before implementation

1. Select a target host with a verified scheduling and notification capability, or select an operating-system scheduler supported by the deployment environment.
2. Confirm the private persistent data directory, account time zone, local execution time, and destination for any report.
3. Decide between report-only and a separately enabled simulated-credit rule.
4. For credits, obtain explicit consent covering amount, base currency, frequency, per-run/daily limits, start/end conditions, and pause/disable control.
5. Define missed-run policy, time-zone changes, daylight-saving gaps/overlaps, and catch-up behavior. Default to no unapproved catch-up credits.

## Proposed safe architecture

The CLI stays a short-lived process. A verified host or OS scheduler invokes it; the Skill itself does not become a background service.

- Persist separate disabled-by-default report and simulated-credit settings.
- Give each enabled rule a stable identifier and version. Changing a schedule must not create an unintended second credit for a date already credited.
- Compute the run's local date using the account's IANA time zone; store audit timestamps in UTC.
- Use a durable execution key containing the account identity, rule identity and account-local date. Resolve rule-version changes explicitly without opening a duplicate-credit path.
- Claim the execution key and write the ledger transaction together under the same cross-process lock and atomic state update.
- On a retry, return the previously recorded result rather than crediting again.
- Distinguish credit completion, report generation and notification delivery. A failed notification must never cause a second credit.
- Enforce positive amounts, currency precision and approved limits before mutation. Do not accept a rule that changes base currency.
- `pause`/`disable` must stop future mutations reliably. Workers must re-read enabled state under lock before committing.
- Keep audit records for rule creation, updates, consent scope, execution, skip, error and disable. Do not log credentials or unrelated user information.

## Host adapters

An adapter may be added only after the actual target is verified. Candidate adapters are a supported Agent scheduler, cron, launchd or Windows Task Scheduler. Each requires explicit setup instructions, teardown instructions, and tested time-zone behavior.

Future scheduler examples must be clearly marked as examples until tested on the named platform. They should invoke a stable interpreter and absolute CLI/data paths. Do not use a host notification promise as a substitute for an actual adapter.

GitHub Actions is suitable for tests and synthetic report artifacts. It is not the default home for a personal account ledger. No private balance, account name, schedule credential or personal archive may enter a public repository, log or artifact.

## Acceptance gates

- Fresh installs have no enabled rule and cause no automatic mutation.
- Report-only jobs never create a financial transaction.
- Enabling a credit requires a complete explicitly approved rule; partial configuration stays disabled.
- Multiple simultaneous runs and repeated retries yield at most one permitted credit per execution key.
- The same key remains protected across restarts and failures between persistence and notification.
- Date selection works across UTC midnight, account-local midnight, daylight-saving transitions, and missed scheduler ticks.
- Out-of-order historical runs and rule/time-zone edits cannot silently produce extra credits.
- Limits are enforced before every credit; unsupported precision and broken snapshots fail safely.
- Disabling or pausing prevents subsequent automatic credits, including already-started workers that have not committed.
- Damaged storage fails with a clear error rather than silently recreating an account.
- External notification retries cannot duplicate a ledger mutation and respect the approved destination.
- All output and notifications retain SIMULATED labels and dated FX provenance.

## Suggested implementation order

1. Persisted consent/rule schema, rule status, disable controls, and migration design.
2. Idempotent execution engine with race, failure-injection, time-zone and restart tests.
3. One verified host adapter with report-only behavior first.
4. Optional simulated credits, bounded by explicit rules and tests.
5. Notification adapter, troubleshooting, installation and teardown documentation.

Stop before deployment if the selected host cannot meet the contract. A clear unsupported/disabled status is preferable to promising unverified automation.
